from decimal import Decimal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from .auth import fail, one, rows, session, user
from .db import scope

router = APIRouter()


def admin(u=Depends(user)):
    if not u.platform_admin:
        fail()
    return u


@router.get("/admin")
def overview(u=Depends(admin), db=Depends(session)):
    clients = []
    logs = []
    total = Decimal(0)
    for owner in rows(
        db,
        "select m.org,m.user_id,o.name from organization_members m join organizations o on o.id=m.org where role='owner'",
    ):
        scope(db, str(owner.user_id), str(owner.org))
        sub = one(
            db,
            """select s.plan,s.state,s.trial_end,s.activated,s.cancelled,p.price,
        (select count(*) from orders where org=:o) as orders,
        (select count(*) from import_errors where org=:o) as errors
        from subscriptions s join plans p on p.code=s.plan where s.org=:o""",
            o=owner.org,
        )
        if not sub:
            continue
        if sub.state == "active":
            total += sub.price or 0
        clients.append(dict(id=owner.org, name=owner.name, **sub))
        logs.extend(
            rows(
                db,
                "select created,action from audit_logs where org=:o order by created desc limit 10",
                o=owner.org,
            )
        )
    active = sum(c["state"] == "active" for c in clients)
    return dict(
        clients=clients,
        mrr=total,
        arr=total * 12,
        average=round(total / active, 2) if active else 0,
        logs=sorted(logs, key=lambda r: r.created, reverse=True)[:50],
        plans=rows(db, "select * from plans order by price"),
    )


class Limits(BaseModel):
    code: str
    stores: int = Field(gt=0)
    orders: int = Field(gt=0)
    price: Decimal = Field(ge=0, decimal_places=2, max_digits=10)


@router.post("/admin/plan")
def update(data: Limits, u=Depends(admin), db=Depends(session)):
    if not one(
        db,
        "update plans set price=:price,stores=:stores,orders=:orders where code=:code returning code",
        **data.model_dump(),
    ):
        fail()
    return {"ok": True}
