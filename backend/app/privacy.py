from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field

from .auth import Tenant, fail, one, passwords, provider, rows, run, supabase
from .imports import encode

router = APIRouter()
# Tabelas da empresa. A seleção de campos de usuários exclui credenciais e sessões.
TABLES = (
    "stores",
    "products",
    "product_cost_history",
    "marketplace_fee_rules",
    "orders",
    "order_items",
    "financial_transactions",
    "settlement_events",
    "imports",
    "import_errors",
    "reconciliations",
    "discrepancies",
    "discrepancy_comments",
    "monthly_closings",
    "tasks",
    "notifications",
    "subscriptions",
    "invoices",
    "audit_logs",
    "invitations",
)


@router.get("/privacy")
def export(t: Tenant = Depends()):
    if t.role != "owner":
        fail()
    data = {
        "organization": dict(one(t.db, "select * from organizations where id=:o", o=t.org)),
        "members": [
            dict(r)
            for r in rows(
                t.db,
                "select u.id,u.name,u.email,m.role from users u join organization_members m on m.user_id=u.id where m.org=:o",
                o=t.org,
            )
        ],
    }
    for table in TABLES:
        data[table] = [dict(r) for r in rows(t.db, f"select * from {table} where org=:o", o=t.org)]
    t.audit("exportação de empresa", t.org)
    return Response(
        encode(data),
        media_type="application/json",
        headers={"Content-Disposition": "attachment; filename=repasseflow-empresa.json"},
    )


class Erasure(BaseModel):
    name: str = Field(max_length=100)
    password: str = Field(min_length=8, max_length=128)
    confirmation: str


@router.post("/privacy/delete")
def delete(data: Erasure, t: Tenant = Depends()):
    t.write("owner")
    if (
        data.confirmation != "EXCLUIR"
        or data.name != one(t.db, "select name from organizations where id=:o", o=t.org).name
    ):
        fail("Confirme o nome da empresa e a exclusão", 422)
    record = one(t.db, "select password,external_id from users where id=:u", u=t.uid)
    if provider == "local":
        if not record.password or not passwords.verify(data.password, record.password):
            fail("Senha inválida")
    else:
        info = supabase("token?grant_type=password", {"email": t.email, "password": data.password})
        if info["user"]["id"] != str(record.external_id):
            fail()
    subscription = one(t.db, "select provider_id,state from subscriptions where org=:o", o=t.org)
    if subscription.provider_id and subscription.state != "cancelled":
        fail("Cancele a assinatura antes da exclusão", 409)
    run(t.db, "delete from organizations where id=:o", o=t.org)
    return {"ok": True}
