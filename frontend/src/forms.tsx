import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";
import { Download, Upload, Check } from "lucide-react";
import {
  api,
  Button,
  ErrorBox,
  channels,
  date,
  money,
  now,
  useData,
  type Props,
} from "./ui";
type Summary = {
  rows: number;
  created: number;
  updated: number;
  duplicates: number;
  errors: { line: number; reason: string }[];
};
type Preview = Summary & {
  start: string;
  end: string;
  columns: string[];
  mapping: Record<string, string>;
  preview: Record<string, string>[];
  token: string;
};
export function Import({ root, settings, notify, range }: Props) {
  const [file, setFile] = useState<File>();
  const [store, setStore] = useState(settings.stores[0]?.id || "");
  const [preview, setPreview] = useState<Preview>();
  const [mapping, setMapping] = useState<Record<string, string>>({});
  const [result, setResult] = useState<Summary>();
  const [dirty, setDirty] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const qc = useQueryClient();
  async function submit(confirm: boolean) {
    if (!file) return;
    setBusy(true);
    setError("");
    const body = new FormData();
    body.append("store", store);
    body.append("file", file);
    body.append("mapping", JSON.stringify(mapping));
    if (confirm && preview) {
      body.append("confirm", "true");
      body.append("token", preview.token);
    }
    try {
      const response = await api<Preview>(root + "/imports", body);
      if (confirm) {
        if (response.start) range(response.start, response.end);
        setResult(response);
        setPreview(undefined);
        await qc.invalidateQueries();
        notify("Importação concluída");
      } else {
        setPreview(response);
        setMapping(response.mapping);
        setDirty(false);
      }
    } catch (e) {
      setError(String(e));
    } finally {
      setBusy(false);
    }
  }
  function reset() {
    setPreview(undefined);
    setMapping({});
    setResult(undefined);
    setError("");
  }
  if (!store)
    return (
      <div className="empty">
        <h2>Cadastre a primeira loja</h2>
        <Button asChild>
          <Link to="/app/lojas">Cadastrar loja</Link>
        </Button>
      </div>
    );
  const data = result || preview;
  return (
    <section className="panel">
      <h3>
        {result ? "Importação concluída" : "Conferência de vendas e repasses"}
      </h3>
      {!result && (
        <>
          <p>
            Use o modelo genérico ou associe as colunas do seu arquivo. Até 5 MB
            e 10 mil linhas.
          </p>
          <div className="form-grid">
            <label>
              Loja e marketplace
              <select
                value={store}
                onChange={(e) => {
                  reset();
                  setStore(e.target.value);
                }}
              >
                {settings.stores.map((s) => (
                  <option value={s.id} key={s.id}>
                    {s.name} · {s.marketplace}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Arquivo CSV ou XLSX
              <input
                type="file"
                accept=".csv,.xlsx"
                onChange={(e) => {
                  reset();
                  setFile(e.target.files?.[0]);
                }}
              />
            </label>
          </div>
          <p>
            <a href="/sintetico.csv" download>
              <Download />
              Modelo CSV
            </a>{" "}
            ·{" "}
            <a href="/sintetico.xlsx" download>
              Modelo Excel
            </a>
          </p>
          {preview && (
            <details open={preview.errors.length > 0}>
              <summary>Mapear colunas</summary>
              <div className="form-grid">
                {Object.entries(mapping).map(([field, col]) => (
                  <label key={field}>
                    {field}
                    <select
                      value={col}
                      onChange={(e) => {
                        setMapping({ ...mapping, [field]: e.target.value });
                        setDirty(true);
                      }}
                    >
                      <option value="">Ignorar</option>
                      {preview.columns.map((c) => (
                        <option key={c}>{c}</option>
                      ))}
                    </select>
                  </label>
                ))}
              </div>
            </details>
          )}
          <Button disabled={!file || busy} onClick={() => submit(false)}>
            <Upload />
            {busy
              ? "Processando…"
              : preview
                ? "Atualizar prévia"
                : "Visualizar planilha"}
          </Button>
        </>
      )}
      <ErrorBox error={error} />
      {data && (
        <>
          <div className="metrics">
            {Object.entries({
              "Novos pedidos": data.created,
              Atualizados: data.updated,
              Duplicados: data.duplicates,
              Erros: data.errors.length,
            }).map(([label, v]) => (
              <div key={label}>
                <small>{label}</small>
                <b>{v}</b>
              </div>
            ))}
          </div>
          {data.errors.length > 0 && (
            <details open>
              <summary>Linhas ignoradas</summary>
              {data.errors.map((err, i) => (
                <p key={i}>
                  Linha {err.line} · {err.reason}
                </p>
              ))}
            </details>
          )}
          {preview && (
            <>
              <div className="scroll">
                <table>
                  <thead>
                    <tr>
                      {[
                        "Pedido",
                        "Venda",
                        "SKU",
                        "Bruto",
                        "Liberação",
                        "Recebido",
                      ].map((c) => (
                        <th key={c}>{c}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {preview.preview.map((r, i) => (
                      <tr key={i}>
                        <td>{r.pedido}</td>
                        <td>{date(r.venda)}</td>
                        <td>{r.sku}</td>
                        <td>{r.bruto}</td>
                        <td>{date(r.liberacao)}</td>
                        <td>{r.recebido}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <Button
                disabled={dirty || busy || !(data.created + data.updated)}
                onClick={() => submit(true)}
              >
                <Check />
                Confirmar importação
              </Button>
            </>
          )}
          {result && (
            <div className="actions">
              <Button asChild>
                <Link to="/app/divergencias">Ver divergências</Link>
              </Button>
              <Button
                variant="outline"
                onClick={() => {
                  reset();
                  setFile(undefined);
                }}
              >
                Nova importação
              </Button>
            </div>
          )}
        </>
      )}
    </section>
  );
}
export function useSubmit({ root, notify }: Props) {
  const qc = useQueryClient();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function save(
    e: FormEvent<HTMLFormElement>,
    path: string,
    success: string,
  ) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const response = await api<Record<string, number>>(
        root + path,
        Object.fromEntries(new FormData(e.currentTarget)),
      );
      await qc.invalidateQueries();
      notify(success);
      return response;
    } catch (e) {
      setError(String(e));
    } finally {
      setBusy(false);
    }
  }
  return { save, error, busy };
}
export function Stores(props: Props) {
  const { settings } = props;
  const { save, error, busy } = useSubmit(props);
  return (
    <>
      <section className="panel">
        <h3>Suas lojas</h3>
        {settings.stores.map((s) => (
          <div className="row line" key={s.id}>
            {s.name}
            <small>{s.marketplace}</small>
          </div>
        ))}
        <form onSubmit={(e) => save(e, "/stores", "Loja cadastrada")}>
          <div className="form-grid">
            <label>
              Nome da loja
              <input name="name" required />
            </label>
            <label>
              Marketplace
              <select name="marketplace">
                {channels.map((c) => (
                  <option key={c}>{c}</option>
                ))}
              </select>
            </label>
          </div>
          <Button disabled={busy}>Cadastrar loja</Button>
        </form>
        <ErrorBox error={error} />
      </section>
      <section className="panel">
        <h3>Regras de comissão</h3>
        <p>
          A regra vigente na data da venda é aplicada à categoria informada na
          importação.
        </p>
        {settings.rules.map((r, i) => (
          <p key={i}>
            {r.marketplace} · {r.category} · {date(r.starts)} · {r.rate}% +{" "}
            {money(r.fixed)}
          </p>
        ))}
        <form onSubmit={(e) => save(e, "/rules", "Regra registrada")}>
          <div className="form-grid">
            <label>
              Marketplace
              <select name="marketplace">
                {channels.map((c) => (
                  <option key={c}>{c}</option>
                ))}
              </select>
            </label>
            <label>
              Categoria
              <input name="category" required />
            </label>
            <label>
              Vigência
              <input type="date" name="starts" required />
            </label>
            <label>
              Comissão (%)
              <input type="number" name="rate" step="0.01" required />
            </label>
            <label>
              Tarifa fixa
              <input type="number" name="fixed" step="0.01" required />
            </label>
          </div>
          <Button disabled={busy}>Salvar regra</Button>
        </form>
      </section>
      <section className="panel">
        <h3>Reconciliar pedidos</h3>
        <form onSubmit={(e) => save(e, "/reconcile", "Pedidos recalculados")}>
          <label>
            Tolerância em reais
            <input
              type="number"
              min="0"
              max="10"
              step="0.01"
              name="tolerance"
              defaultValue={settings.org.tolerance}
            />
          </label>
          <Button disabled={busy}>Recalcular</Button>
        </form>
      </section>
    </>
  );
}
export function Products(props: Props) {
  const { save, error, busy } = useSubmit(props);
  const products = useData<
    { name: string; sku: string; starts: string; price: number }[]
  >(props.root + "/products");
  const [result, set] = useState<Record<string, number>>();
  const fields = {
    acquisition: "Aquisição",
    manufacturing: "Fabricação",
    packaging: "Embalagem",
    operational: "Operação",
    tax: "Impostos (%)",
    margin: "Margem desejada (%)",
    price: "Preço de venda",
    rate: "Comissão (%)",
    fixed: "Tarifa fixa",
  };
  return (
    <>
      <section className="panel">
        <h3>Cadastro e precificação</h3>
        <form
          onSubmit={async (e) => {
            const simulate =
              (e.nativeEvent as SubmitEvent).submitter?.id === "simulate";
            set(
              await save(
                e,
                "/products" + (simulate ? "?simulate=true" : ""),
                simulate ? "Simulação concluída" : "Custo salvo",
              ),
            );
          }}
        >
          <div className="form-grid">
            <label>
              SKU
              <input name="sku" required />
            </label>
            <label>
              Produto
              <input name="name" required />
            </label>
            <label>
              Categoria
              <input name="category" required />
            </label>
            <label>
              Vigência
              <input type="date" name="starts" required defaultValue={now()} />
            </label>
            {Object.entries(fields).map(([name, label]) => (
              <label key={name}>
                {label}
                <input
                  name={name}
                  type="number"
                  min="0"
                  step=".01"
                  required
                  defaultValue={name === "price" ? 100 : 0}
                />
              </label>
            ))}
          </div>
          <div className="actions">
            <Button disabled={busy} variant="outline" id="simulate">
              Simular
            </Button>
            <Button disabled={busy}>Salvar produto</Button>
          </div>
        </form>
        <ErrorBox error={error} />
        {result && (
          <p>
            Preço mínimo {money(result.minimum)} · Receita líquida{" "}
            {money(result.net)} · Contribuição {money(result.contribution)} ·
            Margem {result.margin}% · Markup {result.markup ?? "—"}
          </p>
        )}
      </section>
      <section className="panel">
        <h3>Histórico de preços</h3>
        {products.data?.map((p, i) => (
          <div key={i} className="row line">
            {p.sku} · {p.name}
            <small>
              {date(p.starts)} · {money(p.price)}
            </small>
          </div>
        ))}
      </section>
    </>
  );
}
export function Reports({ root, query }: Props) {
  return (
    <section className="panel">
      <h3>Exportar dados do período</h3>
      {Object.entries({
        resumo: "Resumo financeiro",
        pedidos: "Conciliação detalhada",
        divergencias: "Divergências",
        pendentes: "Repasses pendentes",
        tarifas: "Comissões e tarifas",
        produtos: "Rentabilidade por SKU",
        canais: "Resultado por marketplace",
        fechamento: "Fechamento mensal",
      }).map(([key, name]) => (
        <div className="row line" key={key}>
          {name}
          <div className="actions">
            {["csv", "xlsx", "pdf"].map((fmt) => (
              <a
                key={fmt}
                className="btn outline"
                href={
                  "/api" +
                  root +
                  "/reports?" +
                  query +
                  "&kind=" +
                  key +
                  "&fmt=" +
                  fmt
                }
              >
                {fmt.toUpperCase()}
              </a>
            ))}
          </div>
        </div>
      ))}
    </section>
  );
}
