from datetime import date
from decimal import Decimal
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from .auth import Name, Tenant, fail, one, rows, run
from .finance import CREDITS, DEBITS, money
from .imports import calculate, encode, today

router = APIRouter()


class Store(Name):
    marketplace: Literal["Mercado Livre", "Shopee", "Amazon", "Shein", "Magalu", "Outro"]


@router.post("/stores")
def shop(data: Store, t: Tenant = Depends()):
    t.write("owner", "admin")
    t.quota("stores", one(t.db, "select count(*) n from stores where org=:o", o=t.org).n + 1)
    store = one(
        t.db,
        "insert into stores(org,name,marketplace) values(:o,:n,:m) on conflict do nothing returning id",
        o=t.org,
        n=data.name.strip(),
        m=data.marketplace,
    )
    if not store:
        fail("Loja já cadastrada", 409)
    t.audit("loja", store.id)
    return store


@router.get("/settings")
def settings(t: Tenant = Depends()):
    return dict(
        stores=rows(t.db, "select id,name,marketplace from stores where org=:o order by name", o=t.org),
        members=rows(
            t.db,
            "select u.id,u.name,u.email,m.role from organization_members m join users u on m.user_id=u.id where m.org=:o",
            o=t.org,
        ),
        rules=rows(t.db, "select * from marketplace_fee_rules where org=:o order by starts desc", o=t.org),
        plan=t.plan(),
        plans=rows(t.db, "select * from plans order by price"),
        org=one(t.db, "select * from organizations where id=:o", o=t.org),
    )


class Rule(BaseModel):
    marketplace: str
    category: str = Field(min_length=1, max_length=100)
    starts: date
    rate: Decimal = Field(ge=0, le=100, decimal_places=4)
    fixed: Decimal = Field(ge=0, le=999999, decimal_places=2)


@router.post("/rules")
def rule(data: Rule, t: Tenant = Depends()):
    t.write("owner", "admin")
    if not one(t.db, "select name from marketplaces where name=:m", m=data.marketplace):
        fail("Canal inválido", 422)
    if not one(
        t.db,
        "insert into marketplace_fee_rules(org,marketplace,category,starts,rate,fixed) values(:o,:marketplace,:category,:starts,:rate,:fixed) on conflict do nothing returning id",
        o=t.org,
        **data.model_dump(),
    ):
        fail("Vigência já cadastrada", 409)
    t.audit("regra", data.category)
    return {"ok": True}


class Filters:
    def __init__(
        self,
        start: date | None = None,
        end: date | None = None,
        store: UUID | None = None,
        marketplace: str = "",
        sku: str = "",
        search: str = "",
        status: str = "",
        reason: str = "",
        minimum: Decimal = Query(default=Decimal(0), ge=0),
        page: int = Query(default=1, ge=1),
        issues: bool = False,
    ):
        self.start = start or date(2000, 1, 1)
        self.end = end or today()
        if self.start > self.end:
            fail("Período inválido", 422)
        self.page = page
        self.issues = issues
        self.filters = dict(
            start=self.start,
            end=self.end,
            store=store,
            market=marketplace,
            sku=sku,
            search=search,
            status=status,
            reason=reason,
            minimum=minimum,
        )

    def data(self, t):
        args = dict(o=t.org, **self.filters)
        data = rows(
            t.db,
            """select a.id,a.number,a.sold,a.due,a.gross,a.expected,a.received,a.received-a.expected delta,
           coalesce(d.state,a.status) status,a.reason,s.name store,s.marketplace,u.name assignee,
           ((a.details->'costs') || case when a.details ? 'rule' then jsonb_build_object('tarifa',a.details->'rule'->>'fixed','comissao',round(a.gross*(a.details->'rule'->>'rate')::numeric/100,2)) else '{}'::jsonb end) costs,a.details->'items' items,a.details->'events' events,
           (select sum(i.quantity*(c.acquisition+c.manufacturing+c.packaging+c.operational)+round(i.gross*c.tax/100,2))
           from order_items i left join lateral (select * from product_cost_history h where h.org=i.org and h.sku=i.sku and h.starts<=a.sold order by starts desc limit 1) c on true
           where i.org=a.org and i.order_id=a.id having count(*)=count(c.sku)) cost
           from orders a join stores s on s.org=a.org and s.id=a.store
           left join discrepancies d on d.org=a.org and d.order_id=a.id left join users u on u.id=d.assignee
           where a.org=:o and a.sold between :start and :end and (cast(:store as uuid) is null or a.store=:store)
           and (:market='' or s.marketplace=:market) and (:sku='' or exists(select 1 from order_items i where i.org=a.org and i.order_id=a.id and i.sku=:sku))
           and strpos(lower(a.number),lower(:search))>0 and strpos(lower(a.reason),lower(:reason))>0
           and (:status='' or coalesce(d.state,a.status)=:status) and (:minimum=0 or abs(a.received-a.expected)>=:minimum)
           order by abs(a.received-a.expected) desc nulls last,a.sold desc,a.id""",
            **args,
        )
        if self.issues:
            data = [r for r in data if r.status in ("Divergente", "Em análise", "Resolvido")]
        return data


def summarize(data, filters):
    groups: dict[str, dict] = {}
    markets: dict[str, dict] = {}
    flow: dict[str, Decimal] = {}
    products: dict[str, Decimal] = {}
    totals: dict = {
        k: Decimal(0)
        for k in ("gross", "net", "received", "pending", "divergent", "contribution", *DEBITS, *CREDITS)
    }
    incomplete = 0
    issues = 0
    unknown = 0
    current_day = str(today())
    for row in data:
        totals["gross"] += row.gross
        totals["received"] += row.received
        if row.expected is None:
            unknown += 1
        else:
            totals["net"] += row.expected
        if row.status in ("Divergente", "Em análise") and row.delta is not None:
            issues += 1
            totals["divergent"] += abs(row.delta)
        if row.status in ("Aguardando repasse", "Parcialmente recebido"):
            totals["pending"] -= row.delta
        for k in (*DEBITS, *CREDITS):
            totals[k] += Decimal(row.costs.get(k) or 0)
        for series, label in ((groups, str(row.sold)), (markets, row.marketplace)):
            bucket = series.setdefault(label, dict(label=label, gross=0, net=0, divergent=0, received=0))
            bucket["gross"] += row.gross
            bucket["net"] += row.expected or 0
            bucket["received"] += row.received
            if row.status in ("Divergente", "Em análise") and row.delta is not None:
                bucket["divergent"] += abs(row.delta)
        for event in row.events.values():
            if event["date"] <= current_day:
                flow[event["date"]] = flow.get(event["date"], 0) + Decimal(event["amount"])
        if row.status == "Cancelado":
            continue
        if row.cost is None or row.expected is None:
            incomplete += 1
        else:
            totals["contribution"] += row.expected - row.cost
            if len(row["items"]) == 1:
                sku = next(iter(row["items"].values()))["sku"]
                products[sku] = products.get(sku, 0) + row.expected - row.cost
    if incomplete:
        totals["contribution"] = None
    if unknown:
        totals["net"] = None
    return dict(
        totals=totals,
        ticket=money(totals["gross"] / len(data)) if data else None,
        margin=money(totals["contribution"] * 100 / totals["gross"])
        if totals["gross"] and totals["contribution"] is not None
        else None,
        costs=sum(totals[k] for k in DEBITS),
        count=len(data),
        issues=issues,
        incomplete=incomplete,
        unknown=unknown,
        trend=[groups[k] for k in sorted(groups)],
        markets=list(markets.values()),
        flow=[dict(label=k, received=flow[k]) for k in sorted(flow)],
        products=[
            dict(label=k, contribution=v)
            for k, v in sorted(products.items(), key=lambda kv: kv[1], reverse=True)
        ],
    )


@router.get("/dashboard")
def dashboard(f: Filters = Depends(), t: Tenant = Depends()):
    result = summarize(f.data(t), f)
    # O caixa segue a data de liberação, independente da competência da venda.
    result["flow"] = rows(
        t.db,
        """select e.released as label,sum(e.amount) received from settlement_events e
    join orders a on a.org=e.org and a.id=e.order_id join stores s on s.org=a.org and s.id=a.store
    where e.org=:o and e.released between :start and :end and e.released<=:today
    and (cast(:store as uuid) is null or a.store=:store) and (:market='' or s.marketplace=:market)
    and (:sku='' or exists(select 1 from order_items i where i.org=a.org and i.order_id=a.id and i.sku=:sku))
    group by e.released order by e.released""",
        o=t.org,
        today=today(),
        **f.filters,
    )
    return result


@router.get("/orders")
def orders(f: Filters = Depends(), t: Tenant = Depends()):
    data = f.data(t)
    return dict(count=len(data), items=data[(f.page - 1) * 15 : f.page * 15])


@router.get("/orders/{oid}")
def detail(oid: UUID, t: Tenant = Depends()):
    order = one(
        t.db,
        "select a.*,d.state,d.assignee,s.name store_name,s.marketplace from orders a join stores s on s.org=a.org and s.id=a.store left join discrepancies d on d.org=a.org and d.order_id=a.id where a.org=:o and a.id=:id",
        o=t.org,
        id=oid,
    )
    if not order:
        fail("Pedido indisponível", 404)
    return dict(
        order=order,
        delta=order.received - order.expected if order.expected is not None else None,
        contribution=next(
            (
                r.expected - r.cost
                for r in Filters(
                    minimum=Decimal(0),
                    page=1,
                    search=order.number,
                    start=order.sold,
                    end=order.sold,
                    store=order.store,
                ).data(t)
                if r.id == oid and r.cost is not None and r.expected is not None
            ),
            None,
        ),
        history=rows(
            t.db,
            "select created,evidence from reconciliations where org=:o and order_id=:id order by revision desc",
            o=t.org,
            id=oid,
        ),
        comments=rows(
            t.db,
            "select c.created,u.name,c.note from discrepancy_comments c join users u on u.id=c.author where c.org=:o and c.order_id=:id order by created",
            o=t.org,
            id=oid,
        ),
    )


class Review(BaseModel):
    state: Literal["Resolvido", "Em análise", "Divergente"]
    note: str = Field(min_length=1, max_length=1500, pattern=r"\S")
    assignee: UUID | None = None


@router.post("/orders/{oid}")
def review(oid: UUID, data: Review, t: Tenant = Depends()):
    t.write()
    if data.assignee and not one(
        t.db, "select user_id from organization_members where org=:o and user_id=:u", o=t.org, u=data.assignee
    ):
        fail()
    if not one(
        t.db,
        "update discrepancies set state=:s,assignee=:a where org=:o and order_id=:id returning order_id",
        o=t.org,
        id=oid,
        s=data.state,
        a=data.assignee,
    ):
        fail()
    run(
        t.db,
        "insert into discrepancy_comments(org,order_id,author,note) values(:o,:id,:u,:n)",
        o=t.org,
        id=oid,
        u=t.uid,
        n=data.state + " · " + data.note,
    )
    t.audit(data.state, oid)
    return {"ok": True}


class Tolerance(BaseModel):
    tolerance: Decimal = Field(ge=0, le=10, decimal_places=2)


@router.post("/reconcile")
def refresh(data: Tolerance, t: Tenant = Depends()):
    t.write("owner", "admin")
    run(t.db, "update organizations set tolerance=:v where id=:o", o=t.org, v=data.tolerance)
    count = 0
    for order in rows(t.db, "select * from orders where org=:o", o=t.org):
        details = order.details
        if details.get("categoria") and not details.get("net"):
            active = one(
                t.db,
                "select r.id,r.category,r.starts,r.rate,r.fixed from marketplace_fee_rules r join stores s on s.org=r.org and s.marketplace=r.marketplace where s.id=:s and r.org=:o and r.category=:c and r.starts<=:d order by r.starts desc limit 1",
                s=order.store,
                o=t.org,
                c=details["categoria"],
                d=order.sold,
            )
            if active:
                details["rule"] = dict(active)
        result, evidence = calculate(details, today(), data.tolerance)
        run(
            t.db,
            "update orders set details=cast(:details as jsonb),received=:received,expected=:expected,status=:status,reason=:reason where org=:o and id=:id",
            o=t.org,
            id=order.id,
            details=encode(details),
            **result,
        )
        run(
            t.db,
            "insert into reconciliations(org,order_id,evidence) values(:o,:id,cast(:e as jsonb))",
            o=t.org,
            id=order.id,
            e=encode(evidence),
        )
        if result["status"] == "Divergente":
            run(
                t.db,
                "insert into discrepancies(org,order_id,state) values(:o,:id,'Divergente') on conflict do nothing",
                o=t.org,
                id=order.id,
            )
        else:
            run(
                t.db,
                "update discrepancies set state='Resolvido' where org=:o and order_id=:id",
                o=t.org,
                id=order.id,
            )
        count += 1
    t.audit("reconciliação", count)
    return {"count": count}
