from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import text

from app.db import engine
from app.main import app
from app.reports import safe


def account():
    client = TestClient(app)
    form = dict(email=f"{uuid4()}@example.org", password="local-test-password")
    assert client.post("/api/auth/register", json=form).status_code == 200
    assert client.post("/api/logout").is_success
    assert client.get("/api/me").status_code == 401
    assert client.post("/api/auth/login", json=form).is_success
    org = client.post("/api/organizations", json={"name": "Teste"}).json()["id"]
    root = "/api/orgs/" + org
    store = client.post(root + "/stores", json={"name": "Loja", "marketplace": "Mercado Livre"}).json()["id"]
    return client, root, store


def import_file(c, root, store, raw, name="test.csv"):
    args = dict(files={"file": (name, raw)}, data={"store": store})
    p = c.post(root + "/imports", **args)
    assert p.is_success, p.text
    args["data"].update(confirm=True, token=p.json()["token"])
    return c.post(root + "/imports", **args)


def test_flow():
    c, root, store = account()
    raw = Path("examples/sintetico.csv").read_bytes()
    r = import_file(c, root, store, raw)
    assert r.is_success, r.text
    assert r.json()["created"] == 3
    assert import_file(c, root, store, raw).json()["duplicates"] == 4
    assert c.get(root + "/dashboard").json()["issues"] == 1
    orders = c.get(root + "/orders").json()["items"]
    assert orders[0]["delta"] == -6
    assert next(r for r in orders if r["number"] == "DEMO-002")["received"] == 160
    oid = orders[0]["id"]
    assert c.post(root + "/orders/" + oid, json={"state": "Em análise", "note": "Verificar"}).is_success
    assert c.get(root + "/orders/" + oid).json()["comments"]
    for fmt in ("xlsx", "pdf", "csv"):
        resp = c.get(root + "/reports?fmt=" + fmt)
        assert resp.is_success and len(resp.content) > 100
    other, other_root, other_store = account()
    assert other.get(root + "/dashboard").status_code == 403
    assert other.get(other_root + "/orders/" + oid).status_code == 404
    assert c.get(root + "/orders?store=" + other_store).json()["count"] == 0
    assert c.post(root + "/stores", json={"name": "Nova", "marketplace": "Shopee"}).status_code == 409
    with engine.begin() as db:
        assert not db.execute(text("select * from orders")).first()
        assert not db.execute(
            text("select rolbypassrls or rolsuper from pg_roles where rolname=current_user")
        ).scalar()


def test_invalid():
    c, root, store = account()
    assert (
        c.post(root + "/imports", data={"store": store}, files={"file": ("a.xlsx", b"bad")}).status_code
        == 422
    )
    assert safe(" =SUM(A1)") == "' =SUM(A1)"


def test_permissions():
    owner, root, _ = account()
    viewer, _, _ = account()
    email = viewer.get("/api/me").json()["user"]["email"]
    invite = owner.post(root + "/invitations", json={"email": email, "role": "viewer"}).json()["id"]
    assert owner.post("/api/invites/" + invite, json={}).status_code == 403
    assert viewer.post("/api/invites/" + invite, json={}).is_success
    assert viewer.get(root + "/settings").is_success
    assert viewer.post(root + "/stores", json={"name": "Nova", "marketplace": "Shopee"}).status_code == 403
    assert viewer.post(root + "/billing", json={"code": "Pro"}).status_code == 403
    assert owner.get("/api/admin").status_code == 403
    assert viewer.get("/api/consolidated?period=2025-06-01").is_success
    uid = viewer.get("/api/me").json()["user"]["id"]
    assert owner.post(root + "/members/" + uid + "/remove", json={}).is_success
    assert viewer.get(root + "/settings").status_code == 403


def test_billing(monkeypatch):
    c, root, _ = account()
    assert c.post(root + "/billing", json={"code": "Pro"}).is_success
    with engine.begin() as db:
        org = root.split("/")[-1]
        uid = c.get("/api/me").json()["user"]["id"]
        from app.db import scope

        scope(db, uid, org)
        sub = db.execute(text("select provider_id from subscriptions where org=:o"), {"o": org}).scalar()
    monkeypatch.setenv("ASAAS_WEBHOOK_TOKEN", "local-test-token")
    payload = dict(
        event="PAYMENT_OVERDUE",
        id=str(uuid4()),
        payment=dict(id=str(uuid4()), subscription=sub, externalReference=org, value="129.90"),
    )
    assert c.post("/api/webhooks/asaas", json=payload).status_code == 403
    headers = {"asaas-access-token": "local-test-token"}
    assert c.post("/api/webhooks/asaas", json=payload, headers=headers).is_success
    assert c.post("/api/webhooks/asaas", json=payload, headers=headers).json()["duplicate"]
    assert c.get(root + "/settings").json()["plan"]["state"] == "overdue"
    assert len(c.get(root + "/billing").json()["invoices"]) == 2
    assert c.post(root + "/billing", json={"code": "cancel"}).is_success


def test_closing():
    c, root, store = account()
    assert import_file(c, root, store, Path("examples/sintetico.xlsx").read_bytes(), "test.xlsx").is_success
    task = c.post(root + "/tasks", json=dict(period="2025-06-01", title="Revisar")).json()["id"]
    payload = dict(period="2025-06-01", sales=True, costs=True, payouts=True)
    assert c.post(root + "/closings", json=payload).status_code == 409
    assert c.post(root + "/tasks/" + task + "?move=true", json={}).is_success
    result = c.post(root + "/closings", json=payload)
    assert result.is_success, result.text
    assert result.json()["cash"] == 0
    assert result.json()["count"] == 2
    assert c.post(root + "/closings", json=payload).status_code == 409
    assert c.get(root + "/reports?kind=fechamento").is_success


def test_items_rules():
    c, root, store = account()
    raw = b"pedido;venda;previsao;item;sku;bruto;categoria;frete;evento;liberacao;recebido\nA;2025-01-01;2025-02-01;1;K;50;Casa;12;A;2025-02-01;114\nA;2025-01-01;2025-02-01;2;L;100;Casa;12;;;\n"
    assert import_file(c, root, store, raw).is_success
    assert c.get(root + "/orders").json()["items"][0]["status"] == "Dados insuficientes"
    assert c.post(
        root + "/rules",
        json=dict(marketplace="Mercado Livre", category="Casa", starts="2025-01-01", rate=12, fixed=6),
    ).is_success
    assert c.post(root + "/reconcile", json={"tolerance": "0.01"}).is_success
    order = c.get(root + "/orders").json()["items"][0]
    assert (order["gross"], order["expected"], order["status"]) == (150, 114, "Conciliado")
    assert c.get(root + "/dashboard").json()["totals"]["comissao"] == 18
    assert import_file(c, root, store, raw).json()["duplicates"] == 2


def test_limit_and_changed_preview():
    c, root, store = account()
    raw = "pedido;venda;bruto\n" + "".join(f"{i};2025-06-01;1\n" for i in range(301))
    assert import_file(c, root, store, raw.encode()).status_code == 409
    assert c.get(root + "/orders").json()["count"] == 0
    assert (
        c.post(
            root + "/imports",
            data={"store": store, "confirm": True, "token": "bad"},
            files={"file": ("test.csv", raw)},
        ).status_code
        == 409
    )


def test_privacy():
    c, root, store = account()
    assert import_file(c, root, store, Path("examples/sintetico.csv").read_bytes()).is_success
    data = c.get(root + "/privacy").json()
    assert len(data["orders"]) == 3
    assert "password" not in data["members"][0]
    payload = dict(name="Teste", password="local-test-password", confirmation="EXCLUIR")
    assert c.post(root + "/privacy/delete", json=dict(payload, password="incorrect")).status_code == 403
    assert c.post(root + "/privacy/delete", json=payload).is_success
    assert c.get(root + "/privacy").status_code == 403
    assert c.get("/api/me").json()["organizations"] == []
