import os
import secrets
from datetime import timedelta
from decimal import Decimal
from uuid import uuid4

import httpx
from fastapi import APIRouter, Depends, Header
from pydantic import BaseModel, Field

from .auth import Tenant, fail, one, production, rows, run, session
from .db import scope
from .imports import today

router = APIRouter()
webhooks = APIRouter()
mode = os.getenv("BILLING_PROVIDER", "local")
if mode not in ("local", "asaas_sandbox") or (production and mode == "local"):
    raise RuntimeError("Provedor de pagamento inválido")


def asaas(method, path, payload=None):
    try:
        response = httpx.request(
            method,
            "https://api-sandbox.asaas.com/v3/" + path,
            headers={"access_token": os.environ["ASAAS_API_KEY"], "User-Agent": "RepasseFlow/0.1"},
            json=payload,
            timeout=12,
        )
        response.raise_for_status()
        return response.json()
    except (KeyError, httpx.HTTPError, ValueError):
        fail("Asaas sandbox indisponível. Confira os dados de cobrança", 502)


class Plan(BaseModel):
    code: str = Field(max_length=50)
    document: str = Field(default="", pattern=r"^(\d{11}|\d{14})?$")


@router.get("/billing")
def billing(t: Tenant = Depends()):
    return dict(
        provider=mode,
        invoices=rows(
            t.db, "select amount,state,created from invoices where org=:o order by created desc", o=t.org
        ),
    )


@router.post("/billing")
def change(data: Plan, t: Tenant = Depends()):
    t.write("owner")
    old = one(t.db, "select * from subscriptions where org=:o", o=t.org)
    if data.code == "cancel":
        if mode == "asaas_sandbox" and old.provider_id:
            asaas("DELETE", "subscriptions/" + old.provider_id)
        run(t.db, "update subscriptions set state='cancelled',cancelled=now() where org=:o", o=t.org)
        t.audit("cancelamento", t.org)
        return {"state": "cancelled"}
    plan = one(t.db, "select * from plans where code=:c", c=data.code)
    if not plan or plan.price is None:
        fail("Plano sob consulta", 422)
    stores = one(t.db, "select count(*) n from stores where org=:o", o=t.org).n
    orders = one(
        t.db,
        "select count(*) n from orders where org=:o and date_trunc('month',sold)=date_trunc('month',current_date)",
        o=t.org,
    ).n
    if (plan.stores and stores > plan.stores) or (plan.orders and orders > plan.orders):
        fail("O uso atual excede o limite do plano", 409)
    if old.plan == plan.code and old.state in ("active", "pending"):
        return {"state": old.state}
    provider = old.provider_id
    if mode == "local":
        provider = provider or "local-" + str(uuid4())
        state = "active"
        run(
            t.db,
            "insert into invoices(org,id,amount,state) values(:o,:id,:p,'simulada')",
            o=t.org,
            id=str(uuid4()),
            p=plan.price,
        )
    else:
        payload = {"value": str(plan.price), "description": "RepasseFlow " + plan.code}
        if provider and old.state != "cancelled":
            asaas("PUT", "subscriptions/" + provider, payload)
            state = old.state
        else:
            if not data.document:
                fail("Informe CPF ou CNPJ de teste do sandbox", 422)
            customer = asaas(
                "POST",
                "customers",
                {
                    "name": one(t.db, "select name from organizations where id=:o", o=t.org).name,
                    "cpfCnpj": data.document,
                    "email": t.email,
                },
            )
            payload.update(
                customer=customer["id"],
                billingType="BOLETO",
                cycle="MONTHLY",
                nextDueDate=str(today() + timedelta(days=2)),
                externalReference=str(t.org),
            )
            provider = asaas("POST", "subscriptions", payload)["id"]
            state = "pending"
    run(
        t.db,
        "update subscriptions set state=:s,plan=:c,provider_id=:p,cancelled=null,activated=case when :s='active' then coalesce(activated,now()) else activated end where org=:o",
        o=t.org,
        s=state,
        c=plan.code,
        p=provider,
    )
    t.audit("assinatura", plan.code)
    return {"state": state}


class Payment(BaseModel):
    id: str = Field(max_length=100)
    subscription: str = Field(max_length=100)
    externalReference: str = Field(max_length=100)
    value: Decimal = Field(ge=0, decimal_places=2, max_digits=14)


class Event(BaseModel):
    id: str = Field(max_length=100)
    event: str = Field(max_length=80)
    payment: Payment | None = None


@webhooks.post("/webhooks/asaas")
def webhook(data: Event, asaas_access_token: str = Header(""), db=Depends(session)):
    secret = os.getenv("ASAAS_WEBHOOK_TOKEN")
    if not secret or not secrets.compare_digest(asaas_access_token.encode(), secret.encode()):
        fail()
    if not one(
        db,
        "insert into webhook_events(id,event) values(:id,:e) on conflict do nothing returning id",
        id=data.id,
        e=data.event,
    ):
        return {"duplicate": True}
    p = data.payment
    states = {
        "PAYMENT_RECEIVED": "active",
        "PAYMENT_CONFIRMED": "active",
        "PAYMENT_OVERDUE": "overdue",
        "PAYMENT_REFUNDED": "overdue",
    }
    if not p or data.event not in states:
        return {"ignored": True}
    owner = one(
        db,
        "select org,user_id from organization_members where org::text=:o and role='owner'",
        o=p.externalReference,
    )
    if not owner:
        fail()
    scope(db, str(owner.user_id), str(owner.org))
    sub = one(
        db,
        "select state from subscriptions where org=:o and provider_id=:p for update",
        o=owner.org,
        p=p.subscription,
    )
    if not sub or sub.state == "cancelled":
        return {"ignored": True}
    prior = one(db, "select state from invoices where id=:id and org=:o", id=p.id, o=owner.org)
    if prior and prior.state == "active" and data.event == "PAYMENT_OVERDUE":
        return {"ignored": True}
    state = states[data.event]
    run(
        db,
        "insert into invoices(org,id,amount,state) values(:o,:id,:v,:s) on conflict(id) do update set state=excluded.state where invoices.org=excluded.org",
        o=owner.org,
        id=p.id,
        v=p.value,
        s=state,
    )
    run(
        db,
        "update subscriptions set state=:s,activated=case when :s='active' then coalesce(activated,now()) else activated end where org=:o",
        s=state,
        o=owner.org,
    )
    return {"ok": True}
