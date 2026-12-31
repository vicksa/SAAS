from datetime import date, timedelta
from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from .auth import Tenant, fail, one, rows, run
from .imports import encode, today
from .ledger import Filters, summarize

router = APIRouter()


def month(period: date):
    if period.day != 1 or period > today():
        fail("Selecione o primeiro dia de um mês iniciado", 422)
    return (period + timedelta(days=32)).replace(day=1)


def setup(t, period):
    month(period)
    run(
        t.db,
        "insert into monthly_closings(org,period) values(:o,:p) on conflict do nothing",
        o=t.org,
        p=period,
    )
    if one(t.db, "select closed from monthly_closings where org=:o and period=:p", o=t.org, p=period).closed:
        fail("Período encerrado", 409)


@router.get("/closings")
def list_closings(t: Tenant = Depends()):
    return dict(
        history=rows(t.db, "select * from monthly_closings where org=:o order by period desc", o=t.org),
        tasks=rows(
            t.db,
            "select t.*,u.name from tasks t left join users u on u.id=t.assignee where t.org=:o order by t.period desc",
            o=t.org,
        ),
    )


class Task(BaseModel):
    period: date
    title: str = Field(min_length=1, max_length=180)
    assignee: UUID | None = None


@router.post("/tasks")
def create(data: Task, t: Tenant = Depends()):
    t.write()
    setup(t, data.period)
    if data.assignee:
        if not one(
            t.db,
            "select user_id from organization_members where org=:o and user_id=:u",
            o=t.org,
            u=data.assignee,
        ):
            fail()
        run(
            t.db,
            "insert into notifications(org,user_id,message) values(:o,:u,:m)",
            o=t.org,
            u=data.assignee,
            m=data.title,
        )
    target = one(
        t.db,
        "insert into tasks(org,period,title,assignee) values(:o,:period,:title,:assignee) returning id",
        o=t.org,
        **data.model_dump(),
    )
    t.audit("tarefa", target.id)
    return target


@router.post("/tasks/{id}")
def update(id: UUID, move: bool = False, t: Tenant = Depends()):
    t.write()
    task = one(t.db, "select * from tasks where org=:o and id=:id", o=t.org, id=id)
    if not task or task.done:
        fail()
    setup(t, task.period)
    if move:
        following = month(task.period)
        if following > today():
            run(
                t.db,
                "insert into monthly_closings(org,period) values(:o,:p) on conflict do nothing",
                o=t.org,
                p=following,
            )
        else:
            setup(t, following)
        run(t.db, "update tasks set period=:p where org=:o and id=:id", o=t.org, id=id, p=following)
    else:
        run(t.db, "update tasks set done=true where org=:o and id=:id", o=t.org, id=id)
    t.audit("transferência" if move else "conclusão", id)
    return {"ok": True}


class Checklist(BaseModel):
    period: date
    sales: bool
    payouts: bool
    costs: bool


@router.post("/closings")
def close(data: Checklist, t: Tenant = Depends()):
    t.write("owner", "admin", "accountant")
    setup(t, data.period)
    end = month(data.period) - timedelta(days=1)
    if end >= today():
        fail("Aguarde o fim do mês", 409)
    if not (data.sales and data.payouts and data.costs):
        fail("Revise todos os itens", 422)
    if one(t.db, "select id from tasks where org=:o and period=:p and not done", o=t.org, p=data.period):
        fail("Há tarefas em aberto", 409)
    filters = Filters(start=data.period, end=end, minimum=Decimal(0), page=1)
    result = summarize(filters.data(t), filters)
    result["cash"] = one(
        t.db,
        "select coalesce(sum(amount),0) total from settlement_events where org=:o and released between :p and :e",
        o=t.org,
        p=data.period,
        e=end,
    ).total
    run(
        t.db,
        "update monthly_closings set checklist=cast(:c as jsonb),closed=now(),snapshot=cast(:s as jsonb) where org=:o and period=:p",
        c=encode(data.model_dump()),
        s=encode(result),
        o=t.org,
        p=data.period,
    )
    t.audit("fechamento", data.period)
    return result


@router.get("/notifications")
def notifications(t: Tenant = Depends()):
    return rows(
        t.db,
        "select message,created from notifications where org=:o and user_id=:u order by created desc limit 50",
        o=t.org,
        u=t.uid,
    )
