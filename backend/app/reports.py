import csv
import io
from datetime import date, datetime
from typing import Literal
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Response
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfgen.canvas import Canvas

from .auth import Tenant, fail, one, rows, session, user
from .ledger import Filters, detail, summarize

router = APIRouter()


def safe(v):
    if v is None:
        return "—"
    s = str(v)
    if isinstance(v, str) and (
        s.lstrip().startswith(("=", "+", "-", "@")) or s.startswith(("\t", "\r", "\n"))
    ):
        return "'" + s
    return s


def render(table, fmt):
    buffer = io.BytesIO()
    if fmt == "csv":
        out = io.StringIO()
        csv.writer(out, delimiter=";").writerows([[safe(v) for v in line] for line in table])
        return out.getvalue().encode("utf-8-sig"), "text/csv"
    if fmt == "xlsx":
        book = Workbook()
        sheet = book.active
        sheet.title = "RepasseFlow"
        for line in table:
            sheet.append([safe(v) if isinstance(v, str) or v is None else v for v in line])
        sheet.freeze_panes = "A5"
        for col in sheet.columns:
            sheet.column_dimensions[col[0].column_letter].width = 23
            for cell in col[:4]:
                cell.font = Font(color="FFFFFF", bold=True)
                cell.fill = PatternFill("solid", fgColor="047857")
        book.save(buffer)
        return buffer.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    pdf = Canvas(buffer, pagesize=landscape(A4))
    pdf.setTitle("RepasseFlow")
    for start in range(4, max(len(table), 5), 26):
        pdf.setFillColorRGB(0.02, 0.42, 0.32)
        pdf.rect(24, 518, 794, 50, fill=1, stroke=0)
        pdf.setFillColorRGB(1, 1, 1)
        pdf.setFont("Helvetica-Bold", 11)
        pdf.drawString(34, 550, str(table[0][0])[:110])
        pdf.setFont("Helvetica", 9)
        pdf.drawString(34, 532, str(table[1][0])[:150])
        pdf.setFillColorRGB(0.05, 0.10, 0.18)
        pdf.drawString(34, 498, str(table[2][0])[:160])
        for index, line in enumerate([table[3], *table[start : start + 26]]):
            width = 790 / max(len(line), 1)
            pdf.setFont("Helvetica-Bold" if index == 0 else "Helvetica", 8)
            for j, v in enumerate(line):
                pdf.drawString(30 + width * j, 477 - index * 16, safe(v)[: int(width / 4.7)])
        pdf.drawString(740, 28, "Página " + str(pdf.getPageNumber()))
        pdf.showPage()
    pdf.save()
    return buffer.getvalue(), "application/pdf"


@router.get("/reports")
def report(
    fmt: Literal["csv", "pdf", "xlsx"] = "csv",
    kind: Literal[
        "pedidos",
        "divergencias",
        "pendentes",
        "tarifas",
        "resumo",
        "produtos",
        "canais",
        "evidencia",
        "fechamento",
    ] = "pedidos",
    oid: UUID | None = None,
    f: Filters = Depends(),
    t: Tenant = Depends(),
):
    org = one(t.db, "select name,office from organizations where id=:o", o=t.org)
    data = f.data(t)
    if kind == "divergencias":
        data = [r for r in data if r.status in ("Divergente", "Em análise", "Resolvido")]
    if kind == "pendentes":
        data = [r for r in data if r.status in ("Aguardando repasse", "Parcialmente recebido")]
    if kind == "evidencia":
        if not oid:
            fail("Selecione um pedido", 422)
        info = detail(oid, t)
        data = [r for r in data if r.id == oid]
        if not data:
            fail("Pedido fora do período", 404)
    summary = summarize(data, f)
    totals = summary["totals"]
    filters = " · ".join(
        str(k) + "=" + str(v) for k, v in f.filters.items() if v and k not in ("start", "end")
    )
    table: list = [
        ["RepasseFlow · " + (org.office or "") + " " + org.name + " · " + kind],
        [
            f"{f.start:%d/%m/%Y} a {f.end:%d/%m/%Y} · {datetime.now(ZoneInfo('America/Sao_Paulo')):%d/%m/%Y %H:%M} · {filters}"
        ],
        [
            f"{len(data)} pedidos · Bruto R$ {totals['gross']} · Esperado R$ {totals['net']} · Recebido R$ {totals['received']} · Divergências R$ {totals['divergent']}"
        ],
    ]
    if kind == "fechamento":
        history = rows(
            t.db,
            "select period,snapshot from monthly_closings where org=:o and closed is not null and period between :a and :b order by period",
            o=t.org,
            a=f.start.replace(day=1),
            b=f.end,
        )
        table[2] = ["Fechamentos registrados · " + str(len(history))]
        table.append(["Competência", "Pedidos", "Bruto", "Esperado", "Recebido no mês"])
        for h in history:
            table.append(
                [
                    h.period,
                    h.snapshot["count"],
                    h.snapshot["totals"]["gross"],
                    h.snapshot["totals"]["net"],
                    h.snapshot["cash"],
                ]
            )
    elif kind == "resumo":
        table.extend([["Indicador", "Valor"], *totals.items()])
    elif kind == "produtos":
        table.extend(
            [["SKU", "Contribuição"], *[(p["label"], p["contribution"]) for p in summary["products"]]]
        )
    elif kind == "canais":
        table.extend(
            [
                ["Canal", "Bruto", "Esperado", "Recebido", "Divergência"],
                *[
                    (p["label"], p["gross"], p["net"], p["received"], p["divergent"])
                    for p in summary["markets"]
                ],
            ]
        )
    elif kind == "tarifas":
        table.extend(
            [
                ["Pedido", "Comissão", "Tarifa", "Frete"],
                *[
                    (r.number, r.costs.get("comissao"), r.costs.get("tarifa"), r.costs.get("frete"))
                    for r in data
                ],
            ]
        )
    else:
        table.append(
            ["Pedido", "Canal", "Venda", "Previsto", "Bruto", "Esperado", "Recebido", "Diferença", "Situação"]
        )
        for r in data:
            table.append(
                [r.number, r.marketplace, r.sold, r.due, r.gross, r.expected, r.received, r.delta, r.status]
            )
        if kind == "evidencia":
            table.append(["Motivo", data[0].reason])
            ev = info["history"][0]["evidence"]
            for k, v in ev["inputs"]["costs"].items():
                table.append([k, v])
            for k, v in ev["inputs"]["events"].items():
                table.append([k, v["date"], v["amount"]])
            for c in info["comments"]:
                table.append([c.name, c.note])
    raw, mime = render(table, fmt)
    return Response(
        raw,
        media_type=mime,
        headers={"Content-Disposition": f"attachment; filename=repasseflow-{kind}.{fmt}"},
    )


public = APIRouter()


@public.get("/consolidated")
def consolidated(
    period: date, fmt: Literal["pdf", "xlsx", "csv"] = "csv", u=Depends(user), db=Depends(session)
):
    from datetime import timedelta
    from decimal import Decimal

    from .closing import month

    end = month(period) - timedelta(days=1)
    table: list = [
        ["RepasseFlow · Consolidado de empresas"],
        [f"{period:%m/%Y} · {datetime.now(ZoneInfo('America/Sao_Paulo')):%d/%m/%Y %H:%M}"],
        ["Por competência da venda"],
        ["Empresa", "Pedidos", "Bruto", "Esperado", "Recebido", "Divergências"],
    ]
    totals = [0, Decimal(0), Decimal(0), Decimal(0), Decimal(0)]
    for org in rows(
        db,
        "select o.id,o.name from organizations o join organization_members m on m.org=o.id where m.user_id=:u",
        u=u.id,
    ):
        t = Tenant(org.id, db, u)
        f = Filters(start=period, end=end, minimum=Decimal(0), page=1)
        summary = summarize(f.data(t), f)
        values = [
            summary["count"],
            *(summary["totals"][k] for k in ("gross", "net", "received", "divergent")),
        ]
        table.append([org.name, *values])
        totals = [
            a + b if a is not None and b is not None else None for a, b in zip(totals, values, strict=True)
        ]
    table.append(["Total", *totals])
    raw, mime = render(table, fmt)
    return Response(
        raw, media_type=mime, headers={"Content-Disposition": f"attachment; filename=consolidado.{fmt}"}
    )
