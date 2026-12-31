import os
from contextlib import contextmanager
from datetime import timedelta
from types import SimpleNamespace

import polars as pl

from .auth import Tenant, one, passwords, production, provider, run
from .db import scope, session
from .imports import process, today


def seed():
    if production or provider != "local" or os.getenv("DEMO") != "1":
        raise RuntimeError("Ative DEMO=1 localmente")
    with engine_session() as db:
        email = "demo@example.org"
        if one(db, "select id from users where email=:e", e=email):
            return
        uid = one(
            db,
            "insert into users(email,name,password) values(:e,'Marina Costa',:p) returning id",
            e=email,
            p=passwords.hash("RepasseDemo2026"),
        ).id
        for index, name in enumerate(("Casa Aurora", "Estúdio Norte", "Ponto Verde")):
            org = one(
                db,
                "insert into organizations(name,office) values(:n,'Costa Contabilidade') returning id",
                n=name,
            ).id
            run(db, "insert into organization_members values(:o,:u,'owner')", o=org, u=uid)
            scope(db, str(uid), str(org))
            run(
                db,
                "insert into subscriptions(org,plan,state,activated) values(:o,'Business','active',now())",
                o=org,
            )
            t = Tenant(org, db, SimpleNamespace(id=uid, email=email))
            count = (40, 40, 20)[index]
            for j in range(count):
                sku = f"RF-{index}{j:02}"
                run(
                    db,
                    "insert into products values(:o,:s,:n,:c)",
                    o=org,
                    s=sku,
                    n=["Luminária", "Caderno", "Garrafa", "Organizador"][j % 4] + " " + str(j + 1),
                    c=["Casa", "Papelaria", "Acessórios"][j % 3],
                )
                run(
                    db,
                    "insert into product_cost_history values(:o,:s,:d,:a,0,3,4,5,25,150)",
                    o=org,
                    s=sku,
                    d=today() - timedelta(days=220),
                    a=25 + j % 15,
                )
            for k in range(2 if index < 2 else 1):
                store = one(
                    db,
                    "insert into stores(org,name,marketplace) values(:o,:n,:m) returning id",
                    o=org,
                    n=name + (" · ML" if not k else " · SP"),
                    m="Mercado Livre" if not k else "Shopee",
                ).id
                records = []
                for j in range(420):
                    age = (j * 37 + index * 5 + k) % 180
                    sold = today() - timedelta(days=age)
                    due = sold + timedelta(days=8)
                    gross = 100 + 10 * ((j * 13 + k * 5 + index) % 21)
                    commission = gross * 12 // 100
                    shipping = 6 + j % 9
                    received = gross - commission - 6 - shipping
                    refund = 0
                    cancel = j % 37 == 0
                    if cancel:
                        received = 0
                    elif j % 29 == 0:
                        refund = gross
                        received = -commission - 6 - shipping
                    elif j % 11 == 0:
                        refund = 10
                        received -= 10
                    if not cancel and j % 9 == 0:
                        received -= 6 + j % 19
                    if age < 8:
                        received = received // 2 if j % 2 else 0
                    records.append(
                        dict(
                            pedido=f"RF{index}{k}-{j + 1:05}",
                            sku=f"RF-{index}{j % count:02}",
                            venda=str(sold),
                            previsao=str(due),
                            bruto=str(gross),
                            comissao=str(commission),
                            frete=str(shipping),
                            tarifa="6",
                            reembolso=str(refund),
                            cancelado="sim" if cancel else "nao",
                            evento="L1" if received else "",
                            liberacao=str(sold + timedelta(days=min(age, 6))) if received else "",
                            recebido=str(received) if received else "",
                        )
                    )
                frame = pl.DataFrame(records)
                preview = process(t, store, frame, {}, str(store), False, "")
                assert not preview["errors"]
                process(t, store, frame, {}, str(store), True, preview["token"])
        print("Demonstração criada com 2.100 pedidos")


engine_session = contextmanager(session)
if __name__ == "__main__":
    seed()
