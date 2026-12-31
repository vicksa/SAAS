import copy
import hashlib
import json
from collections import Counter
from datetime import datetime
from decimal import Decimal as D
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Form, HTTPException, UploadFile

from .auth import Tenant, fail, one, rows, run
from .finance import CREDITS, DEBITS, money, reconcile
from .sheets import MAX_BYTES, parse, read

router = APIRouter()


def today():
    return datetime.now(ZoneInfo("America/Sao_Paulo")).date()


def encode(obj):
    return json.dumps(obj, default=str, ensure_ascii=False, sort_keys=True)


def merge(data, v, rule):
    if v["bruto"] is not None:
        for key in ("venda", "previsao", "categoria", "liquido"):
            field = {"venda": "sold", "previsao": "due", "liquido": "net"}.get(key, key)
            if v[key]:
                if data.get(field) and data[field] != v[key]:
                    raise ValueError("Dados da venda conflitantes")
                data[field] = v[key]
        if v["cancelado"]:
            data["cancelled"] = True
        item = v["item"] or v["sku"] or "único"
        record = dict(sku=v["sku"], gross=v["bruto"], quantity=v["quantidade"])
        if item in data["items"] and data["items"][item] != record:
            raise ValueError("Item conflitante. Utilize um identificador por item")
        data["items"][item] = record
        for key in (*DEBITS, *CREDITS):
            if v[key] is not None:
                if data["costs"].get(key) not in (None, v[key]):
                    raise ValueError("Valores do pedido conflitantes em " + key)
                data["costs"][key] = v[key]
    if v["recebido"] is not None:
        evt = dict(date=v["liberacao"], amount=v["recebido"])
        if v["evento"] in data["events"] and data["events"][v["evento"]] != evt:
            raise ValueError("Evento de liberação conflitante")
        data["events"][v["evento"]] = evt
    if data.get("sold") and v["liberacao"] and v["liberacao"] < data["sold"]:
        raise ValueError("Liberação anterior à venda")
    if not data.get("sold"):
        raise ValueError("Importe a venda antes do repasse")
    if rule and not data.get("net") and not data.get("rule"):
        data["rule"] = json.loads(encode(dict(rule)))
    return data


def calculate(data, day, tolerance):
    snapshot = copy.deepcopy(data)
    if r := snapshot.get("rule"):
        costs = snapshot["costs"]
        r["observed"] = costs.get("comissao")
        gross = sum(D(i["gross"]) for i in snapshot["items"].values())
        costs["comissao"] = str(money(gross * D(r["rate"]) / 100))
        costs["tarifa"] = str(r["fixed"])
    result = reconcile(snapshot, day, tolerance)
    return result, dict(inputs=snapshot, as_of=day, tolerance=tolerance, output=result, version=1)


def save(t, store, number, data, batch, day, tolerance):
    result, evidence = calculate(data, day, tolerance)
    args = dict(o=t.org, s=store, n=number, sold=data["sold"], due=data.get("due"), d=encode(data), **result)
    oid = one(
        t.db,
        """insert into orders(org,store,number,sold,due,gross,expected,received,status,reason,details)
    values(:o,:s,:n,:sold,:due,:gross,:expected,:received,:status,:reason,cast(:d as jsonb))
    on conflict(org,store,number) do update set due=excluded.due,gross=excluded.gross,expected=excluded.expected,received=excluded.received,status=excluded.status,reason=excluded.reason,details=excluded.details returning id""",
        **args,
    ).id
    for key, item in data["items"].items():
        run(
            t.db,
            "insert into order_items values(:o,:id,:k,:sku,:quantity,:gross) on conflict do nothing",
            o=t.org,
            id=oid,
            k=key,
            **item,
        )
    for key, event in data["events"].items():
        run(
            t.db,
            "insert into settlement_events values(:o,:id,:k,:date,:amount) on conflict do nothing",
            o=t.org,
            id=oid,
            k=key,
            **event,
        )
    for source in data["sources"]:
        if source["batch"] == str(batch):
            run(
                t.db,
                "insert into financial_transactions values(:o,:id,:b,:l,:k,:a)",
                o=t.org,
                id=oid,
                b=batch,
                l=source["line"],
                k="repasse" if source["amount"] else "venda",
                a=source["amount"],
            )
    run(
        t.db,
        "insert into reconciliations(org,order_id,evidence) values(:o,:id,cast(:e as jsonb))",
        o=t.org,
        id=oid,
        e=encode(evidence),
    )
    if result["status"] == "Divergente":
        run(
            t.db,
            "insert into discrepancies(org,order_id,state) values(:o,:id,'Divergente') on conflict(org,order_id) do update set state=excluded.state",
            o=t.org,
            id=oid,
        )
    else:
        run(t.db, "update discrepancies set state='Resolvido' where org=:o and order_id=:id", o=t.org, id=oid)


def process(t, store, frame, mapping, digest, confirm, token):
    t.write()
    shop = one(t.db, "select marketplace from stores where org=:o and id=:s", o=t.org, s=store)
    if not shop:
        fail()
    mapping, records, errors = parse(frame, mapping)
    digest = hashlib.sha256((digest + encode(mapping)).encode()).hexdigest()
    past = one(
        t.db, "select id from imports where org=:o and store=:s and digest=:d", o=t.org, s=store, d=digest
    )
    existing = {
        r.number: r.details
        for r in rows(
            t.db,
            "select number,details from orders where org=:o and store=:s and number=any(:ns)",
            o=t.org,
            s=store,
            ns=list({v["pedido"] for v in records}),
        )
    }
    rules = rows(
        t.db,
        "select id,category,starts,rate,fixed from marketplace_fee_rules where org=:o and marketplace=:m order by starts desc",
        o=t.org,
        m=shop.marketplace,
    )
    tolerance = one(t.db, "select tolerance from organizations where id=:o", o=t.org).tolerance
    changes: dict[str, dict] = {}
    dupes = 0
    day = today()
    for v in sorted(records, key=lambda v: v["bruto"] is None):
        number = v["pedido"]
        old = changes.get(number, existing.get(number, dict(items={}, events={}, costs={}, sources=[])))
        rule = next(
            (r for r in rules if r.category == v["categoria"] and v["venda"] and str(r.starts) <= v["venda"]),
            None,
        )
        try:
            new = merge(copy.deepcopy(old), v, rule)
        except ValueError as exc:
            errors.append(dict(line=v["line"], reason=str(exc)))
            continue
        if new == old or past:
            dupes += 1
            continue
        new["sources"].append(dict(line=v["line"], amount=v["recebido"], batch=None))
        changes[number] = new
    counts = Counter(data["sold"][:7] for n, data in changes.items() if n not in existing)
    summary = dict(
        created=sum(counts.values()),
        updated=len(changes) - sum(counts.values()),
        duplicates=dupes,
        errors=errors,
        rows=frame.height,
    )
    hashed = hashlib.sha256(
        encode([digest, str(store), changes, summary, day, tolerance]).encode()
    ).hexdigest()
    result = dict(**summary, columns=frame.columns, mapping=mapping, preview=records[:5], token=hashed)
    if changes:
        dates = [d["sold"] for d in changes.values()]
        result.update(start=min(dates), end=max(dates))
    if not confirm:
        return result
    if hashed != token:
        fail("A prévia mudou. Revise o arquivo novamente", 409)
    if past:
        return result
    for month, count in counts.items():
        current = one(
            t.db,
            "select count(*) as n from orders where org=:o and to_char(sold,'YYYY-MM')=:m",
            o=t.org,
            m=month,
        ).n
        t.quota("orders", count + current)
    t.quota("orders", 0)
    batch = one(
        t.db,
        "insert into imports(org,store,digest,mapping,summary) values(:o,:s,:d,cast(:m as jsonb),cast(:a as jsonb)) returning id",
        o=t.org,
        s=store,
        d=digest,
        m=encode(mapping),
        a=encode(summary),
    ).id
    for err in errors:
        run(t.db, "insert into import_errors values(:o,:b,:line,:reason)", o=t.org, b=batch, **err)
    for n, data in changes.items():
        for source in data["sources"]:
            if source["batch"] is None:
                source["batch"] = str(batch)
        save(t, store, n, data, batch, day, tolerance)
    t.audit("importação", batch)
    return result


@router.post("/imports")
def upload(
    file: UploadFile,
    store: UUID = Form(),
    mapping: str = Form("{}"),
    confirm: bool = Form(False),
    token: str = Form(""),
    t: Tenant = Depends(),
):
    try:
        raw = file.file.read(MAX_BYTES + 1)
        frame = read(raw, file.filename or "")
        fields = json.loads(mapping)
        if not isinstance(fields, dict) or not all(isinstance(v, str) for v in fields.values()):
            raise ValueError()
    except Exception as e:
        raise HTTPException(
            422, str(e) if isinstance(e, ValueError) and len(str(e)) < 120 else "Arquivo inválido"
        ) from e
    try:
        return process(t, store, frame, fields, hashlib.sha256(raw).hexdigest(), confirm, token)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


@router.get("/imports")
def history(t: Tenant = Depends()):
    return rows(
        t.db,
        "select i.created,s.name,i.summary from imports i join stores s on s.org=i.org and s.id=i.store where i.org=:o order by i.created desc limit 50",
        o=t.org,
    )
