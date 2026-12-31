import csv
import io
import re
import unicodedata
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from zipfile import ZipFile

import polars as pl
from openpyxl import load_workbook

from .finance import CREDITS, DEBITS

FIELDS = (
    "pedido",
    "venda",
    "previsao",
    "item",
    "sku",
    "quantidade",
    "bruto",
    "categoria",
    *DEBITS,
    *CREDITS,
    "liquido",
    "evento",
    "liberacao",
    "recebido",
    "cancelado",
)
MAX_BYTES = 5 * 1024 * 1024


def normalize(s):
    return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKD", s.lower()))


def read(raw, name):
    if not raw or len(raw) > MAX_BYTES:
        raise ValueError("Arquivo vazio ou acima de 5 MB")
    if name.lower().endswith(".xlsx"):
        with ZipFile(io.BytesIO(raw)) as archive:
            if (
                len(archive.infolist()) > 300
                or sum(i.file_size for i in archive.infolist()) > 30 * 1024 * 1024
            ):
                raise ValueError("Planilha expandida acima do limite")
        book = load_workbook(io.BytesIO(raw), read_only=True, data_only=False, keep_links=False)
        sheet = book.worksheets[0]
        if (sheet.max_column or 0) > 80 or (sheet.max_row or 0) > 10001:
            raise ValueError("Planilha acima do limite")
        rows: list = []
        for line in sheet.iter_rows():
            if len(rows) >= 10001 or len(line) > 80:
                raise ValueError("Planilha acima do limite")
            if any(c.data_type in ("f", "e") for c in line):
                raise ValueError("Substitua fórmulas e erros por valores")
            rows.append([str(c.value) if c.value is not None else "" for c in line])
        book.close()
    elif name.lower().endswith(".csv"):
        try:
            content = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            content = raw.decode("cp1252")
        if "\x00" in content:
            raise ValueError("CSV inválido")
        header = content.splitlines()[0]
        sep = max(";,\t|", key=header.count)
        rows = list(csv.reader(io.StringIO(content), delimiter=sep, strict=True))
    else:
        raise ValueError("Selecione CSV ou XLSX")
    if not rows or len(rows) > 10001:
        raise ValueError("Limite de 10 mil linhas")
    columns = [c.strip() for c in rows[0]]
    if len(columns) > 80 or len(set(columns)) != len(columns) or any(not c or len(c) > 120 for c in columns):
        raise ValueError("Revise os títulos das colunas")
    body = [r for r in rows[1:] if any(v.strip() for v in r)]
    if not body or any(len(r) != len(columns) or any(len(v) > 500 for v in r) for r in body):
        raise ValueError("Verifique a quantidade de colunas e o conteúdo das linhas")
    return pl.DataFrame(body, schema=columns, orient="row", infer_schema_length=None).select(
        pl.all().str.strip_chars()
    )


def amount(value):
    if not value:
        return None
    value = value.replace("R$", "").replace(" ", "").replace("\xa0", "")
    if "," in value:
        if not re.fullmatch(r"[+-]?(?:\d+|\d{1,3}(?:\.\d{3})+),\d{1,2}", value):
            raise ValueError("Valor monetário inválido")
        value = value.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"[+-]?\d{1,3}(?:\.\d{3})+", value):
        value = value.replace(".", "")
    if not re.fullmatch(r"[+-]?\d{1,12}(?:\.\d{1,2})?", value):
        raise ValueError("Valor monetário inválido")
    return str(Decimal(value).quantize(Decimal(".01")))


def day(value):
    if not value:
        return None
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError:
        pass
    for fmt in ("%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(value, fmt).date().isoformat()
        except ValueError:
            continue
    raise ValueError("Data inválida")


def parse(frame, mapping):
    cols = {normalize(c): c for c in frame.columns}
    mapping = {f: mapping.get(f, cols.get(f, "")) for f in FIELDS}
    selected = [c for c in mapping.values() if c]
    if len(selected) != len(set(selected)) or any(c not in frame.columns for c in selected):
        raise ValueError("Mapeamento inválido ou repetido")
    if not mapping["pedido"]:
        return mapping, [], [dict(line=1, reason="Mapeie o número do pedido")]
    records = []
    errors = []
    for i, row in enumerate(frame.iter_rows(named=True), 2):
        v = {f: row.get(c, "") for f, c in mapping.items()}
        try:
            if not v["pedido"] or len(v["pedido"]) > 120:
                raise ValueError("Pedido vazio ou muito longo")
            for f in ("venda", "previsao", "liberacao"):
                v[f] = day(v[f])
            for f in ("bruto", "liquido", "recebido", *DEBITS, *CREDITS):
                v[f] = amount(v[f])
                if f not in ("recebido", "ajuste", "liquido") and D(v[f] or 0) < 0:
                    raise ValueError("Informe deduções positivas")
            if v["bruto"] is None and v["recebido"] is None:
                raise ValueError("Informe bruto ou recebido")
            if v["recebido"] is not None and (not v["liberacao"] or not v["evento"]):
                raise ValueError("Informe ID do evento e data de liberação")
            if v["bruto"] is not None and not v["venda"]:
                raise ValueError("Informe a data da venda")
            if v["previsao"] and v["venda"] and v["previsao"] < v["venda"]:
                raise ValueError("Previsão anterior à venda")
            v["quantidade"] = int(v["quantidade"] or 1)
            if not 0 < v["quantidade"] <= 1000000:
                raise ValueError("Quantidade inválida")
            if normalize(v["cancelado"]) not in ("", "sim", "nao", "0", "1"):
                raise ValueError("Cancelado deve ser sim ou não")
            v["cancelado"] = normalize(v["cancelado"]) in ("sim", "1")
            v["line"] = i
            records.append(v)
        except (ValueError, InvalidOperation) as e:
            errors.append(dict(line=i, reason=str(e)))
    return mapping, records, errors


D = Decimal
