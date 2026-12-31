from datetime import date
from decimal import Decimal as D

import pytest

from app.finance import pricing, reconcile
from app.sheets import amount


def calc(**values):
    data = dict(
        items={"a": {"gross": "150"}},
        events={"a": {"amount": "108", "date": "2025-07-01"}},
        due="2025-07-03",
        costs=dict(comissao=18, tarifa=6, frete=12),
    )
    data.update(values)
    return reconcile(data, date(2025, 7, 4), D(".01"))


def test_example():
    r = calc()
    assert (r["expected"], r["delta"], r["status"]) == (114, -6, "Divergente")


def test_partial():
    assert calc(due="2025-07-05")["status"] == "Parcialmente recebido"
    assert calc(events={}, due="2025-07-04")["status"] == "Aguardando repasse"
    assert calc(events={"x": {"amount": 114, "date": "2026-01-01"}}, due="2026-01-01")["received"] == 0


def test_net():
    assert calc(net="108")["status"] == "Conciliado"
    assert calc(net="108.01")["status"] == "Conciliado"
    assert calc(net="100")["delta"] == 8
    assert calc(costs={})["expected"] is None
    assert calc(due=None)["status"] == "Dados insuficientes"


def test_refunds():
    assert calc(costs=dict(comissao=18, tarifa=6, frete=12, reembolso=6))["delta"] == 0
    assert calc(cancelled=True, events={})["status"] == "Cancelado"
    assert (
        calc(costs=dict(comissao=0, tarifa=0, frete=0, reembolso=150), events={})["status"] == "Reembolsado"
    )
    assert calc(costs=dict(comissao=18, tarifa=6, frete=12, chargeback=8, cupom=2))["delta"] == 0


def test_rule():
    assert "Comissão" in calc(rule={"observed": "1"})["reason"]


def test_pricing():
    assert pricing(D(40), D(10), D(30), D(2), D(70))["minimum"] == 70
    assert pricing(D(0), D(10), D(30), D(2), D(70))["markup"] is None
    with pytest.raises(ValueError):
        pricing(D(0), D(80), D(30), D(2), D(70))


def test_amount():
    assert amount("R$ 1.234,50") == "1234.50"
    with pytest.raises(ValueError):
        amount("1,2345")
