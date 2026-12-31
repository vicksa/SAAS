from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

D = Decimal
ZERO = D("0")
CENT = D("0.01")
DEBITS = ("comissao", "tarifa", "frete", "desconto", "imposto", "reembolso", "chargeback")
CREDITS = ("cupom", "bonus", "ajuste")


def money(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def reconcile(data: dict[str, Any], today: date, tolerance: Decimal) -> dict[str, Any]:
    gross = sum((D(i["gross"]) for i in data["items"].values()), ZERO)
    received = sum(
        (D(e["amount"]) for e in data["events"].values() if date.fromisoformat(e["date"]) <= today), ZERO
    )
    costs = data["costs"]
    expected = None
    if data.get("net") is not None:
        expected = D(data["net"])
    elif all(costs.get(k) is not None for k in DEBITS[:3]):
        expected = (
            gross
            - sum((D(costs.get(k) or 0) for k in DEBITS), ZERO)
            + sum((D(costs.get(k) or 0) for k in CREDITS), ZERO)
        )
    if data.get("cancelled"):
        expected = ZERO
    due = date.fromisoformat(data["due"]) if data.get("due") else None
    delta = received - expected if expected is not None else None
    if delta is None:
        status, reason = "Dados insuficientes", "Informe comissão, tarifa e frete ou o líquido esperado"
    elif abs(delta) <= tolerance:
        if data.get("cancelled"):
            status, reason = "Cancelado", "Cancelamento registrado"
        elif gross and D(costs.get("reembolso") or 0) >= gross:
            status, reason = "Reembolsado", "Reembolso integral"
        else:
            status, reason = "Conciliado", "Diferença dentro da tolerância"
    elif delta < 0 and not due:
        status, reason = "Dados insuficientes", "Informe a data prevista para avaliar o atraso"
    elif delta < 0 and due and today <= due:
        status = "Parcialmente recebido" if received else "Aguardando repasse"
        reason = "Saldo a liberar dentro do prazo"
    else:
        status = "Divergente"
        reason = "Repasse acima do esperado" if delta > 0 else "Repasse incompleto após o vencimento"
        if data.get("rule") and data["rule"].get("observed") is not None:
            if abs(D(data["rule"]["observed"]) - D(costs["comissao"])) > tolerance:
                reason = "Comissão informada difere da regra vigente"
    return dict(gross=gross, received=received, expected=expected, status=status, reason=reason, delta=delta)


def pricing(cost: Decimal, rate: Decimal, margin: Decimal, fixed: Decimal, price: Decimal) -> dict:
    if rate + margin >= 100 or price <= 0:
        raise ValueError("Percentuais ou preço inválidos")
    minimum = ((cost + fixed) * 100 / (100 - rate - margin)).quantize(CENT, rounding="ROUND_CEILING")
    net = price - money(price * rate / 100) - fixed
    return dict(
        minimum=minimum,
        net=net,
        contribution=net - cost,
        margin=money((net - cost) * 100 / price),
        markup=money(price / cost) if cost else None,
    )
