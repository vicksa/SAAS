import hashlib
import os
import secrets
import time
from collections import defaultdict, deque
from threading import Lock
from typing import Never
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pwdlib import PasswordHash
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from .db import scope, session

router = APIRouter()
passwords = PasswordHash.recommended()
provider = os.getenv("AUTH_PROVIDER", "local")
production = os.getenv("APP_ENV", "development") == "production"
if provider == "supabase" and not (os.getenv("SUPABASE_KEY") and os.getenv("SUPABASE_URL")):
    raise RuntimeError("Configure as chaves do Supabase")
if provider not in ("local", "supabase") or (production and provider != "supabase"):
    raise RuntimeError("Configure Supabase Auth")
attempts: dict[str, deque[float]] = defaultdict(deque)
lock = Lock()


def limit(request: Request):
    key = request.client.host if request.client else "local"
    now = time.monotonic()
    with lock:
        queue = attempts[key]
        while queue and queue[0] < now - 60:
            queue.popleft()
        if len(queue) >= 25:
            raise HTTPException(429, "Aguarde um minuto")
        queue.append(now)


def digest(raw):
    return hashlib.sha256(raw.encode()).hexdigest()


def fail(message="Acesso negado", code=403) -> Never:
    raise HTTPException(code, message)


def run(db, sql, **args):
    return db.execute(text(sql), args)


def one(db, sql, **args):
    return run(db, sql, **args).mappings().first()


def rows(db, sql, **args):
    return list(run(db, sql, **args).mappings())


def user(request: Request, db: Session = Depends(session)):
    record = one(
        db,
        "select u.id,email,name,platform_admin from users u join sessions s on s.user_id=u.id where token=:t and expires>now()",
        t=digest(request.cookies.get("rf", "")),
    )
    if not record:
        fail("Entre novamente", 401)
    scope(db, str(record.id))
    return record


class Credentials(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    name: str = Field(default="", max_length=100)


def supabase(path, body, token=None):
    base = os.environ["SUPABASE_URL"].rstrip("/")
    if not base.startswith("https://") and not base.startswith("http://localhost:"):
        fail("URL inválida")
    try:
        r = httpx.request(
            "PUT" if token else "POST",
            base + "/auth/v1/" + path,
            headers={
                "apikey": os.environ["SUPABASE_KEY"],
                **({"Authorization": "Bearer " + token} if token else {}),
            },
            json=body,
            timeout=10,
        )
    except httpx.HTTPError:
        fail("Autenticação indisponível", 503)
    if r.status_code >= 300:
        fail("Confira suas credenciais ou a confirmação do e-mail", 401)
    return r.json()


@router.get("/plans")
def plans(db: Session = Depends(session)):
    return rows(db, "select * from plans order by price")


@router.get("/auth/options")
def options():
    return {"demo": os.getenv("DEMO") == "1", "provider": provider}


@router.post("/auth/{action}", dependencies=[Depends(limit)])
def auth(action: str, form: Credentials, response: Response, db: Session = Depends(session)):
    email = form.email.lower()
    name = form.name.strip() or email.split("@")[0]
    if action not in ("login", "register"):
        fail()
    if provider == "supabase":
        info = supabase(
            "signup" if action == "register" else "token?grant_type=password",
            {"email": email, "password": form.password},
        )
        if not info.get("access_token"):
            return {"message": "Confirme o e-mail e entre novamente"}
        identity = info["user"]
        if not identity.get("email_confirmed_at"):
            fail("Confirme seu e-mail")
        row = one(
            db,
            "insert into users(email,name,external_id) values(:e,:n,:id) on conflict(external_id) do update set email=excluded.email returning id",
            e=identity["email"].lower(),
            n=name,
            id=identity["id"],
        )
    elif action == "register":
        row = one(
            db,
            "insert into users(email,name,password) values(:e,:n,:p) on conflict do nothing returning id",
            e=email,
            n=name,
            p=passwords.hash(form.password),
        )
        if not row:
            fail("E-mail já cadastrado", 409)
    else:
        row = one(db, "select id,password from users where email=:e", e=email)
        if not row or not row.password or not passwords.verify(form.password, row.password):
            fail("Credenciais inválidas", 401)
    raw = secrets.token_urlsafe(32)
    run(db, "insert into sessions values(:t,:u,now()+interval '8 hours')", t=digest(raw), u=row.id)
    response.set_cookie("rf", raw, httponly=True, secure=production, samesite="lax", max_age=28800)
    return {"ok": True}


@router.post("/logout")
def logout(request: Request, response: Response, db: Session = Depends(session)):
    run(db, "delete from sessions where token=:t", t=digest(request.cookies.get("rf", "")))
    response.delete_cookie("rf")
    return {"ok": True}


@router.get("/me")
def me(u=Depends(user), db: Session = Depends(session)):
    return {
        "user": u,
        "organizations": rows(
            db,
            "select o.id,o.name,m.role,o.tolerance from organizations o join organization_members m on m.org=o.id where m.user_id=:u order by o.created",
            u=u.id,
        ),
        "demo": os.getenv("DEMO") == "1",
        "provider": provider,
    }


class Name(BaseModel):
    name: str = Field(min_length=1, max_length=100, pattern=r"\S")


@router.post("/organizations")
def create_org(form: Name, u=Depends(user), db: Session = Depends(session)):
    org = one(db, "insert into organizations(name) values(:n) returning id", n=form.name.strip()).id
    run(db, "insert into organization_members values(:o,:u,'owner')", o=org, u=u.id)
    scope(db, str(u.id), str(org))
    run(db, "insert into subscriptions(org) values(:o)", o=org)
    return {"id": org}


class Tenant:
    def __init__(self, org: UUID, db: Session = Depends(session), u=Depends(user)):
        self.db = db
        self.org = org
        self.uid = u.id
        self.email = u.email
        member = one(db, "select role from organization_members where org=:o and user_id=:u", o=org, u=u.id)
        if not member:
            fail()
        self.role = member.role
        scope(db, str(u.id), str(org))

    def write(self, *roles):
        if self.role not in (roles or ("owner", "admin", "analyst", "accountant")):
            fail()
        run(self.db, "select id from organizations where id=:o for update", o=self.org)
        member = one(
            self.db,
            "select role from organization_members where org=:o and user_id=:u",
            o=self.org,
            u=self.uid,
        )
        if not member or member.role != self.role:
            fail()

    def audit(self, action, target):
        run(
            self.db,
            "insert into audit_logs(org,actor,action,target) values(:o,:u,:a,:t)",
            o=self.org,
            u=self.uid,
            a=action,
            t=str(target),
        )

    def plan(self):
        return one(
            self.db,
            "select p.*,s.state,s.trial_end,s.trial_end>now() as testing from plans p join subscriptions s on p.code=s.plan where s.org=:o",
            o=self.org,
        )

    def quota(self, kind, count):
        plan = self.plan()
        if plan.state != "active" and not (plan.state == "trial" and plan.testing):
            fail("Assinatura inativa")
        limit = plan[kind]
        if limit is not None and count > limit:
            fail("Limite de " + ("lojas" if kind == "stores" else "pedidos no mês") + " atingido", 409)


class Recovery(BaseModel):
    email: EmailStr
    token: str = Field(default="", max_length=100)
    password: str = Field(default="", max_length=128)


@router.post("/recovery", dependencies=[Depends(limit)])
def recover(data: Recovery, db: Session = Depends(session)):
    if provider != "supabase":
        fail("Recuperação local disponível pelo administrador do ambiente")
    if not data.token:
        supabase("recover", {"email": data.email})
        return {"message": "Se a conta existir, consulte seu e-mail"}
    if len(data.password) < 8:
        fail("Use ao menos oito caracteres", 422)
    info = supabase("verify", {"type": "recovery", "email": data.email, "token": data.token})
    supabase("user", {"password": data.password}, info["access_token"])
    run(
        db,
        "delete from sessions where user_id in (select id from users where external_id=:id)",
        id=info["user"]["id"],
    )
    return {"message": "Senha alterada. Entre novamente"}
