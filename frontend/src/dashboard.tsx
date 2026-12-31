import { useRef, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";
import {
  getCoreRowModel,
  useReactTable,
  flexRender,
  createColumnHelper,
} from "@tanstack/react-table";
import {
  ChevronRight,
  Download,
  X,
  Search,
  ArrowLeft,
  ArrowRight,
} from "lucide-react";
import {
  useData,
  Button,
  api,
  money,
  date,
  Loading,
  ErrorBox,
  type Props,
} from "./ui";
import { Bars, Trend, labels, type Point } from "./charts";
type Summary = {
  ticket: number;
  margin: number;
  costs: number;
  totals: Record<string, number>;
  count: number;
  issues: number;
  incomplete: number;
  unknown: number;
  trend: Point[];
  markets: Point[];
  flow: Point[];
  products: Point[];
};
export function Dashboard(props: Props) {
  const { root, query } = props;
  const { data, error } = useData<Summary>(root + "/dashboard?" + query);
  const [chart, setChart] = useState("sales");
  if (!data) return error ? <ErrorBox error={error} /> : <Loading />;
  const { totals: t, count, issues } = data;
  if (!count)
    return (
      <div className="empty">
        <h2>Comece pela primeira venda</h2>
        <p>Importe a planilha de uma loja ou confira o período selecionado.</p>
        <Button asChild>
          <Link
            to={props.settings.stores.length ? "/app/importar" : "/app/lojas"}
          >
            {props.settings.stores.length
              ? "Importar planilha"
              : "Cadastrar loja"}
          </Link>
        </Button>
      </div>
    );
  const costs = [
    "comissao",
    "tarifa",
    "frete",
    "desconto",
    "imposto",
    "reembolso",
    "chargeback",
  ];
  const total = data.costs;
  return (
    <>
      <section className="panel">
        <div className="metrics">
          {["gross", "net", "received", "divergent"].map((k) => (
            <div key={k}>
              <small>{labels[k]}</small>
              <b className={k === "divergent" ? "red" : ""}>{money(t[k])}</b>
              <small>
                {k === "gross"
                  ? count + " vendas"
                  : k === "net"
                    ? "Após deduções"
                    : k === "received"
                      ? "Das vendas do período"
                      : issues + " pedidos em análise ou divergentes"}
              </small>
            </div>
          ))}
        </div>
      </section>
      <div className="split">
        <section className="panel">
          <div className="row">
            <h3>
              {chart === "sales"
                ? "Receita bruta e líquida"
                : chart === "flow"
                  ? "Liberações por data"
                  : "Evolução das divergências"}
            </h3>
            <select
              aria-label="Gráfico"
              value={chart}
              onChange={(e) => setChart(e.target.value)}
            >
              <option value="sales">Receita</option>
              <option value="flow">Recebimentos</option>
              <option value="diff">Divergências</option>
            </select>
          </div>
          {chart === "sales" && (
            <div className="legend">
              <span>Bruta</span>
              <span>Líquida</span>
            </div>
          )}
          <Trend
            data={chart === "flow" ? data.flow : data.trend}
            keys={
              chart === "flow"
                ? ["received"]
                : chart === "diff"
                  ? ["divergent"]
                  : ["gross", "net"]
            }
          />
        </section>
        <section className="panel">
          <h3>Composição dos custos</h3>
          <b>{money(total)}</b>
          {costs
            .filter((k) => t[k])
            .map((k) => (
              <div className="cost" key={k}>
                <div className="row">
                  <span>{labels[k]}</span>
                  <strong>{money(t[k])}</strong>
                </div>
                <progress value={t[k]} max={total} />
              </div>
            ))}
        </section>
      </div>
      <section className="panel metrics">
        {[
          ["Ticket médio", money(data.ticket)],
          ["A receber", money(t.pending)],
          ["Contribuição estimada", money(t.contribution)],
          [
            "Margem de contribuição",
            t.contribution == null || !t.gross
              ? "—"
              : data.margin.toFixed(2).replace(".", ",") + "%",
          ],
        ].map(([title, value]) => (
          <div key={title}>
            <small>{title}</small>
            <b>{value}</b>
          </div>
        ))}
      </section>
      {data.incomplete > 0 && (
        <p className="notice">
          Faltam custos por SKU ou valores esperados em {data.incomplete}{" "}
          pedidos. Complete os dados para calcular a contribuição.
        </p>
      )}
      <section className="panel">
        <div className="row">
          <h3>Maiores divergências</h3>
          <Link to="/app/divergencias">
            Ver todas <ChevronRight />
          </Link>
        </div>
        <Orders {...props} issues compact />
      </section>
      <div className="split">
        <section className="panel">
          <h3>Receita por canal</h3>
          <Bars data={data.markets} field="net" />
        </section>
        <section className="panel">
          <h3>Contribuição por SKU</h3>
          {data.products.length ? (
            <Bars
              data={
                data.products.length > 6
                  ? [...data.products.slice(0, 3), ...data.products.slice(-3)]
                  : data.products
              }
              field="contribution"
            />
          ) : (
            <p>Cadastre os custos dos produtos.</p>
          )}
        </section>
      </div>
    </>
  );
}
type Order = {
  id: string;
  number: string;
  sold: string;
  due: string;
  store: string;
  marketplace: string;
  status: string;
  reason: string;
  gross: number;
  received: number;
  expected: number;
  delta: number;
  cost: number;
};
type Detail = {
  delta: number;
  contribution: number;
  order: Order & { store_name: string; state: string; assignee: string };
  history: {
    created: string;
    evidence: {
      inputs: {
        costs: Record<string, string>;
        events: Record<string, { date: string; amount: number }>;
        sources: { line: number; batch: string }[];
      };
      as_of: string;
      tolerance: number;
    };
  }[];
  comments: { created: string; name: string; note: string }[];
};
const col = createColumnHelper<Order>();
const columns = [
  col.accessor("number", {
    header: "Pedido",
    cell: (c) => <strong>{c.getValue()}</strong>,
  }),
  col.accessor("sold", { header: "Venda", cell: (c) => date(c.getValue()) }),
  col.accessor("marketplace", { header: "Canal" }),
  col.accessor("expected", {
    header: "Esperado",
    cell: (c) => money(c.getValue()),
  }),
  col.accessor("received", {
    header: "Recebido",
    cell: (c) => money(c.getValue()),
  }),
  col.accessor("delta", {
    header: "Diferença",
    cell: (c) => (
      <span className={c.getValue() < 0 ? "red" : ""}>
        {money(c.getValue())}
      </span>
    ),
  }),
  col.accessor("status", {
    header: "Situação",
    cell: (c) => (
      <span className={"badge " + (c.getValue() === "Divergente" ? "bad" : "")}>
        {c.getValue()}
      </span>
    ),
  }),
];
export function Orders(props: Props & { issues?: boolean; compact?: boolean }) {
  const { root, query, issues, compact } = props;
  const [filters, set] = useState({
    search: "",
    status: "",
    minimum: "0",
    reason: "",
  });
  const [page, setPage] = useState(1);
  const [id, select] = useState("");
  const dialog = useRef<HTMLDialogElement>(null);
  const filterQuery = new URLSearchParams({
    ...filters,
    issues: String(!!issues),
    page: String(page),
  });
  const { data, error } = useData<{ items: Order[]; count: number }>(
    root + "/orders?" + query + "&" + filterQuery,
  );
  const table = useReactTable({
    data: data?.items || [],
    columns,
    getCoreRowModel: getCoreRowModel(),
  });
  function update(key: string, val: string) {
    set({ ...filters, [key]: val });
    setPage(1);
  }
  return (
    <div className={compact ? "" : "panel"}>
      {!compact && (
        <div className="filters">
          <label className="search">
            <Search />
            <input
              placeholder="Buscar pedido"
              value={filters.search}
              onChange={(e) => update("search", e.target.value)}
            />
          </label>
          <select
            aria-label="Situação"
            value={filters.status}
            onChange={(e) => update("status", e.target.value)}
          >
            <option value="">Todas as situações</option>
            {[
              "Divergente",
              "Em análise",
              "Resolvido",
              ...(issues
                ? []
                : [
                    "Conciliado",
                    "Cancelado",
                    "Reembolsado",
                    "Aguardando repasse",
                    "Parcialmente recebido",
                    "Dados insuficientes",
                  ]),
            ].map((s) => (
              <option key={s}>{s}</option>
            ))}
          </select>
          <input
            aria-label="Motivo"
            placeholder="Motivo"
            onChange={(e) => update("reason", e.target.value)}
          />
          <input
            type="number"
            min="0"
            aria-label="Impacto mínimo"
            placeholder="Impacto mínimo"
            onChange={(e) => update("minimum", e.target.value || "0")}
          />
          <a
            href={"/api" + root + "/reports?" + query + "&" + filterQuery}
            className="btn outline"
          >
            <Download />
            CSV
          </a>
        </div>
      )}
      {error ? (
        <ErrorBox error={error} />
      ) : !data ? (
        <Loading />
      ) : !data.count ? (
        <p className="empty">Nenhum pedido encontrado com estes filtros.</p>
      ) : (
        <>
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  {table.getFlatHeaders().map((h) => (
                    <th key={h.id} data-column={h.column.id}>
                      {flexRender(h.column.columnDef.header, h.getContext())}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {table
                  .getRowModel()
                  .rows.slice(0, compact ? 5 : 15)
                  .map((row) => (
                    <tr
                      key={row.id}
                      onClick={() => {
                        select(row.original.id);
                        dialog.current?.showModal();
                      }}
                    >
                      {row.getVisibleCells().map((c, i) => (
                        <td key={c.id} data-column={c.column.id}>
                          {i === 0 ? (
                            <button>
                              {flexRender(
                                c.column.columnDef.cell,
                                c.getContext(),
                              )}
                            </button>
                          ) : (
                            flexRender(c.column.columnDef.cell, c.getContext())
                          )}
                        </td>
                      ))}
                    </tr>
                  ))}
              </tbody>
            </table>
          </div>
          {!compact && (
            <div className="row">
              <small>
                {data.count} pedidos · Página {page} de{" "}
                {Math.ceil(data.count / 15)}
              </small>
              <div className="actions">
                <button
                  className="icon"
                  aria-label="Anterior"
                  disabled={page === 1}
                  onClick={() => setPage(page - 1)}
                >
                  <ArrowLeft />
                </button>
                <button
                  className="icon"
                  aria-label="Próxima"
                  disabled={page * 15 >= data.count}
                  onClick={() => setPage(page + 1)}
                >
                  <ArrowRight />
                </button>
              </div>
            </div>
          )}
        </>
      )}
      <dialog
        ref={dialog}
        onClose={() => select("")}
        aria-label="Detalhes do pedido"
      >
        <button
          className="icon close"
          aria-label="Fechar"
          onClick={() => dialog.current?.close()}
        >
          <X />
        </button>
        {id && <Evidence {...props} id={id} />}
      </dialog>
    </div>
  );
}
function Evidence({ root, settings, id, notify }: Props & { id: string }) {
  const { data, error } = useData<Detail>(root + "/orders/" + id);
  const qc = useQueryClient();
  const [err, setErr] = useState("");
  async function review(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    const values = Object.fromEntries(new FormData(form));
    try {
      await api(root + "/orders/" + id, {
        ...values,
        assignee: values.assignee || null,
      });
      await qc.invalidateQueries();
      form.reset();
      notify("Análise registrada");
    } catch (err) {
      setErr(String(err));
    }
  }
  if (!data) return error ? <ErrorBox error={error} /> : <Loading />;
  const { order: o, history, comments } = data;
  const ev = history[0].evidence;
  return (
    <>
      <small>
        {o.marketplace} · {o.store_name}
      </small>
      <h2>Pedido {o.number}</h2>
      <p>
        Venda {date(o.sold)} · Previsto para {date(o.due)}
      </p>
      <h3>{o.state || o.status}</h3>
      <p>{o.reason}</p>
      {Object.entries({
        Bruto: o.gross,
        Esperado: o.expected,
        Recebido: o.received,
        Diferença: data.delta,
        Contribuição: data.contribution,
      }).map(([k, v]) => (
        <div key={k} className="row line">
          <span>{k}</span>
          <b>{money(v)}</b>
        </div>
      ))}
      <h3>Evidências</h3>
      {Object.entries(ev.inputs.costs).map(([k, v]) => (
        <div key={k} className="row">
          <span>{labels[k] || k}</span>
          {money(Number(v))}
        </div>
      ))}
      {Object.entries(ev.inputs.events).map(([k, v]) => (
        <div key={k} className="row">
          <span>
            {k} · {date(v.date)}
          </span>
          {money(Number(v.amount))}
        </div>
      ))}
      <p>
        Linhas importadas {ev.inputs.sources.map((s) => s.line).join(", ")} ·
        Tolerância {money(ev.tolerance)}
      </p>
      <a
        className="btn outline"
        href={"/api" + root + "/reports?kind=evidencia&fmt=pdf&oid=" + id}
      >
        <Download />
        Relatório para contestação
      </a>
      {comments.map((c, i) => (
        <p key={i}>
          {c.name} · {date(c.created)}
          <br />
          {c.note}
        </p>
      ))}
      {o.state && (
        <form onSubmit={review}>
          <label>
            Responsável
            <select name="assignee" defaultValue={o.assignee || ""}>
              <option value="">Sem responsável</option>
              {settings.members.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.name}
                </option>
              ))}
            </select>
          </label>
          <label>
            Situação
            <select name="state" defaultValue={o.state}>
              <option>Em análise</option>
              <option>Resolvido</option>
              <option>Divergente</option>
            </select>
          </label>
          <label>
            Comentário
            <textarea name="note" required />
          </label>
          <ErrorBox error={err} />
          <Button>Salvar análise</Button>
        </form>
      )}
      <details>
        <summary>Histórico de cálculos</summary>
        {history.map((h, i) => (
          <details key={i}>
            <summary>
              {date(h.created)} · Revisão {history.length - i}
            </summary>
            <pre>{JSON.stringify(h.evidence, null, 2)}</pre>
          </details>
        ))}
      </details>
    </>
  );
}
