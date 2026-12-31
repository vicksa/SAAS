from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, EmailStr, Field

from .auth import Name, Tenant, fail, one, rows, run, session, user

router = APIRouter()


class Invitation(BaseModel):
    email: EmailStr
    role: Literal["admin", "analyst", "accountant", "viewer"]


@router.post("/invitations")
def invite(data: Invitation, t: Tenant = Depends()):
    t.write("owner", "admin")
    if t.role == "admin" and data.role == "admin":
        fail()
    if one(
        t.db,
        "select m.user_id from organization_members m join users u on m.user_id=u.id where m.org=:o and u.email=:e",
        o=t.org,
        e=data.email.lower(),
    ):
        fail("Já faz parte da equipe", 409)
    invitation = one(
        t.db,
        "insert into invitations(org,email,role) values(:o,:e,:r) on conflict(org,email) do update set role=excluded.role,expires=excluded.expires returning id",
        o=t.org,
        e=data.email.lower(),
        r=data.role,
    )
    t.audit("convite", invitation.id)
    return invitation


@router.post("/members/{uid}/remove")
def remove(uid: UUID, t: Tenant = Depends()):
    t.write("owner")
    if uid == t.uid:
        fail()
    run(t.db, "update discrepancies set assignee=null where org=:o and assignee=:u", o=t.org, u=uid)
    run(t.db, "update tasks set assignee=null where org=:o and assignee=:u", o=t.org, u=uid)
    run(t.db, "delete from notifications where org=:o and user_id=:u", o=t.org, u=uid)
    run(
        t.db, "delete from organization_members where org=:o and user_id=:u and role!='owner'", o=t.org, u=uid
    )
    t.audit("remoção", uid)
    return {"ok": True}


@router.post("/office")
def office(data: Name, t: Tenant = Depends()):
    t.write("owner", "admin")
    run(t.db, "update organizations set office=:n where id=:o", n=data.name, o=t.org)
    t.audit("escritório", t.org)
    return {"ok": True}


public = APIRouter()


@public.get("/invites")
def invites(u=Depends(user), db=Depends(session)):
    return rows(
        db,
        "select i.id,i.role,o.name from invitations i join organizations o on o.id=i.org where i.email=:e and expires>now()",
        e=u.email,
    )


@public.post("/invites/{iid}")
def accept(iid: UUID, u=Depends(user), db=Depends(session)):
    invitation = one(
        db,
        "delete from invitations where id=:id and email=:e and expires>now() returning org,role",
        id=iid,
        e=u.email,
    )
    if not invitation:
        fail()
    run(
        db,
        "insert into organization_members values(:o,:u,:r) on conflict do nothing",
        o=invitation.org,
        u=u.id,
        r=invitation.role,
    )
    return {"id": invitation.org}


@public.post("/profile")
def profile(data: Name, u=Depends(user), db=Depends(session)):
    run(db, "update users set name=:name where id=:u", u=u.id, name=data.name)
    return {"ok": True}


@public.post("/sessions/revoke")
def revoke(u=Depends(user), db=Depends(session)):
    run(db, "delete from sessions where user_id=:u", u=u.id)
    return {"ok": True}


class UpdatePassword(BaseModel):
    current: str = Field(max_length=128)
    password: str = Field(min_length=8, max_length=128)


@public.post("/password")
def password(data: UpdatePassword, u=Depends(user), db=Depends(session)):
    from .auth import passwords, provider

    if provider != "local":
        fail("Gerencie sua senha pelo Supabase")
    old = one(db, "select password from users where id=:u", u=u.id)
    if not passwords.verify(data.current, old.password):
        fail("Senha inválida")
    run(db, "update users set password=:p where id=:u", p=passwords.hash(data.password), u=u.id)
    return revoke(u, db)
