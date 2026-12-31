import { useState, type FormEvent } from "react";
import { useQueryClient } from "@tanstack/react-query";
import {
  api,
  Button,
  ErrorBox,
  Loading,
  useData,
  money,
  date,
  now,
  type Props,
  type Me,
  type Org,
} from "./ui";
import { useSubmit } from "./forms";
type Accept = { accept: (id: string) => void };
export function Invites({ accept }: Accept) {
  const invites =
    useData<{ id: string; name: string; role: string }[]>("/invites");
  const [error, setError] = useState("");
  return (
    <>
      {invites.data?.map((i) => (
        <div className="row" key={i.id}>
          <span>
            {i.name} · {i.role}
          </span>
          <Button
            type="button"
            onClick={async () => {
              try {
                const result = await api<{ id: string }>(
                  "/invites/" + i.id,
                  {},
                );
                await invites.refetch();
                accept(result.id);
              } catch (e) {
                setError(String(e));
              }
            }}
          >
            Aceitar convite
          </Button>
        </div>
      ))}
      <ErrorBox error={error} />
    </>
  );
}
const roles = {
  admin: "Administrador",
  analyst: "Analista financeiro",
  accountant: "Contador",
  viewer: "Visualizador",
  owner: "Proprietário",
};
export function Account(props: Props & Accept & { me: Me }) {
  const { root, settings, me, notify } = props;
  const { save, error, busy } = useSubmit(props);
  const qc = useQueryClient();
  const billing = useData<{
    provider: string;
    invoices: { amount: number; state: string; created: string }[];
  }>(root + "/billing");
  const role = settings.members.find((m) => m.email === me.user.email)?.role;
  async function profile(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    try {
      await api("/profile", Object.fromEntries(new FormData(e.currentTarget)));
      await qc.invalidateQueries();
      notify("Perfil atualizado");
    } catch (err) {
      notify(String(err));
    }
  }
  return (
    <>
      <section className="panel">
        <h3>Perfil</h3>
        <form onSubmit={profile}>
          <label>
            Nome
            <input name="name" required defaultValue={me.user.name} />
          </label>
          <div className="actions">
            <Button>Salvar perfil</Button>
            <Button
              variant="outline"
              type="button"
              onClick={async () => {
                await api("/sessions/revoke", {});
                location.href = "/entrar";
              }}
            >
              Encerrar todas as sessões
            </Button>
          </div>
        </form>
        {me.provider === "local" && (
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              try {
                await api(
                  "/password",
                  Object.fromEntries(new FormData(e.currentTarget)),
                );
                location.href = "/entrar";
              } catch (err) {
                notify(String(err));
              }
            }}
          >
            <div className="form-grid">
              <label>
                Senha atual
                <input type="password" name="current" required />
              </label>
              <label>
                Nova senha
                <input name="password" type="password" minLength={8} required />
              </label>
            </div>
            <Button variant="outline">Alterar senha</Button>
          </form>
        )}
      </section>
      <section className="panel">
        <h3>{settings.org.name}</h3>
        <p>
          Plano {settings.plan.code} ·{" "}
          {settings.plan.state === "trial"
            ? "Teste até " + date(settings.plan.trial_end)
            : settings.plan.state}
        </p>
        {billing.data && (
          <p>
            {billing.data.provider === "local"
              ? "Simulação local"
              : "Asaas sandbox"}
          </p>
        )}
        {role === "owner" && (
          <form onSubmit={(e) => save(e, "/billing", "Assinatura atualizada")}>
            <div className="form-grid">
              <label>
                Plano
                <select name="code" defaultValue={settings.plan.code}>
                  {settings.plans
                    .filter((p) => p.price != null)
                    .map((p) => (
                      <option key={p.code} value={p.code}>
                        {p.code} · {money(p.price)} / mês
                      </option>
                    ))}
                  <option value="cancel">Cancelar assinatura</option>
                </select>
              </label>
              {billing.data?.provider === "asaas_sandbox" && (
                <label>
                  CPF/CNPJ de teste
                  <input name="document" pattern="[0-9]{11}|[0-9]{14}" />
                </label>
              )}
            </div>
            <Button disabled={busy}>Confirmar alteração</Button>
          </form>
        )}
        {billing.data?.invoices.map((v, i) => (
          <div key={i} className="row line">
            {date(v.created)} · {v.state}
            <b>{money(v.amount)}</b>
          </div>
        ))}
      </section>
      <section className="panel">
        <h3>Equipe</h3>
        <Invites accept={props.accept} />
        {settings.members.map((m) => (
          <div className="line row" key={m.id}>
            {m.name} · {m.email}
            <small>{roles[m.role as keyof typeof roles]}</small>
            {role === "owner" && m.role !== "owner" && (
              <Button
                variant="outline"
                onClick={async () => {
                  try {
                    await api(root + "/members/" + m.id + "/remove", {});
                    await qc.invalidateQueries();
                  } catch (e) {
                    notify(String(e));
                  }
                }}
              >
                Remover
              </Button>
            )}
          </div>
        ))}
        {(role === "owner" || role === "admin") && (
          <>
            <form
              onSubmit={(e) =>
                save(
                  e,
                  "/invitations",
                  "Convite disponível na conta do colaborador",
                )
              }
            >
              <div className="form-grid">
                <label>
                  E-mail do colaborador
                  <input type="email" required name="email" />
                </label>
                <label>
                  Perfil
                  <select name="role">
                    {Object.entries(roles)
                      .filter(
                        ([key]) =>
                          key !== "owner" &&
                          (key !== "admin" || role === "owner"),
                      )
                      .map(([k, v]) => (
                        <option key={k} value={k}>
                          {v}
                        </option>
                      ))}
                  </select>
                </label>
              </div>
              <Button disabled={busy}>Convidar</Button>
            </form>
            <form onSubmit={(e) => save(e, "/office", "Identidade salva")}>
              <label>
                Nome do escritório nos relatórios
                <input name="name" required />
              </label>
              <Button>Salvar identidade</Button>
            </form>
          </>
        )}
        <ErrorBox error={error} />
      </section>
      {role === "owner" && (
        <section className="panel">
          <h3>Dados da empresa</h3>
          <a className="btn outline" href={"/api" + root + "/privacy"}>
            Exportar dados da empresa
          </a>
          <details>
            <summary>Excluir empresa</summary>
            <p>
              Esta ação remove definitivamente as lojas, os pedidos, o histórico
              e as permissões desta empresa. Exporte uma cópia antes de
              continuar.
            </p>
            <form
              onSubmit={async (e) => {
                e.preventDefault();
                try {
                  await api(
                    root + "/privacy/delete",
                    Object.fromEntries(new FormData(e.currentTarget)),
                  );
                  qc.clear();
                  location.href = "/app";
                } catch (err) {
                  notify(String(err));
                }
              }}
            >
              <label>
                Digite o nome da empresa
                <input required name="name" placeholder={settings.org.name} />
              </label>
              <label>
                Senha da conta
                <input
                  type="password"
                  name="password"
                  autoComplete="current-password"
                  required
                />
              </label>
              <label>
                Digite EXCLUIR para confirmar
                <input name="confirmation" required pattern="EXCLUIR" />
              </label>
              <Button className="outline red">Excluir definitivamente</Button>
            </form>
          </details>
        </section>
      )}
    </>
  );
}
type Closings = {
  tasks: {
    id: string;
    period: string;
    name: string;
    title: string;
    done: boolean;
  }[];
  history: {
    period: string;
    closed: string;
    snapshot: { count: number; cash: string; totals: Record<string, string> };
  }[];
};
export function Closing(props: Props & { companies: Org[] }) {
  const { root, settings, notify } = props;
  const { save, error, busy } = useSubmit(props);
  const qc = useQueryClient();
  const [month, setMonth] = useState(now().slice(0, 7));
  const data = useData<Closings>(root + "/closings");
  const notifications = useData<{ message: string; created: string }[]>(
    root + "/notifications",
  );
  const period = month + "-01";
  const closed = data.data?.history.find((h) => h.period === period)?.closed;
  async function update(id: string, move: boolean) {
    try {
      await api(root + "/tasks/" + id + "?move=" + move, {});
      await qc.invalidateQueries();
      notify("Tarefa atualizada");
    } catch (e) {
      notify(String(e));
    }
  }
  return (
    <>
      <section className="panel">
        <h3>Fechamento mensal</h3>
        <label>
          Competência
          <input
            type="month"
            value={month}
            onChange={(e) => setMonth(e.target.value)}
          />
        </label>
        {data.data?.tasks
          .filter((t) => t.period === period)
          .map((t) => (
            <div key={t.id} className="line row">
              <span>
                {t.title} · {t.name}
              </span>
              {t.done ? (
                "Concluída"
              ) : (
                <div className="actions">
                  <Button variant="outline" onClick={() => update(t.id, true)}>
                    Transferir
                  </Button>
                  <Button onClick={() => update(t.id, false)}>Concluir</Button>
                </div>
              )}
            </div>
          ))}
        {closed ? (
          <p>Encerrado em {date(closed)}</p>
        ) : (
          <>
            <form onSubmit={(e) => save(e, "/tasks", "Tarefa adicionada")}>
              <input name="period" type="hidden" value={period} />
              <div className="form-grid">
                <label>
                  Pendência
                  <input name="title" required />
                </label>
                <label>
                  Responsável
                  <select name="assignee">
                    {settings.members.map((m) => (
                      <option key={m.id} value={m.id}>
                        {m.name}
                      </option>
                    ))}
                  </select>
                </label>
              </div>
              <Button disabled={busy}>Adicionar tarefa</Button>
            </form>
            <form onSubmit={(e) => save(e, "/closings", "Mês encerrado")}>
              <input type="hidden" name="period" value={period} />
              {Object.entries({
                sales: "Vendas conferidas",
                payouts: "Repasses verificados",
                costs: "Custos revisados",
              }).map(([k, v]) => (
                <label className="actions" key={k}>
                  <input name={k} type="checkbox" required />
                  {v}
                </label>
              ))}
              <Button disabled={busy}>Encerrar mês</Button>
            </form>
          </>
        )}
        <ErrorBox error={error} />
      </section>
      <section className="panel">
        <h3>Histórico</h3>
        {data.data?.history
          .filter((h) => h.closed)
          .map((h) => (
            <p key={h.period}>
              {date(h.period).slice(3)} · {h.snapshot.count} pedidos · Recebido
              no mês {money(Number(h.snapshot.cash))}
            </p>
          ))}
        <h3>Notificações</h3>
        {notifications.data?.map((n, i) => (
          <p key={i}>
            {date(n.created)} · {n.message}
          </p>
        ))}
      </section>
      <section className="panel">
        <h3>Consolidado de empresas</h3>
        <p>{props.companies.map((o) => o.name).join(" · ")}</p>
        <div className="actions">
          {["csv", "xlsx", "pdf"].map((fmt) => (
            <a
              key={fmt}
              className="btn outline"
              href={"/api/consolidated?period=" + period + "&fmt=" + fmt}
            >
              {fmt.toUpperCase()}
            </a>
          ))}
        </div>
      </section>
    </>
  );
}
type Overview = {
  mrr: number;
  arr: number;
  average: number;
  clients: {
    id: string;
    name: string;
    plan: string;
    state: string;
    orders: number;
    errors: number;
    activated: string;
  }[];
  logs: { created: string; action: string }[];
  plans: { code: string; price: number; stores: number; orders: number }[];
};
export function Admin() {
  const { data, error, refetch } = useData<Overview>("/admin");
  const [err, setError] = useState("");
  if (!data) return error ? <ErrorBox error={error} /> : <Loading />;
  const states = {
    trial: "Teste",
    active: "Ativos",
    cancelled: "Cancelados",
    overdue: "Inadimplentes",
  };
  return (
    <>
      <section className="panel metrics">
        {Object.entries({
          MRR: money(data.mrr),
          ARR: money(data.arr),
          "Ticket médio": money(data.average),
          Clientes: data.clients.length,
        }).map(([k, v]) => (
          <div key={k}>
            <small>{k}</small>
            <b>{v}</b>
          </div>
        ))}
      </section>
      <section className="panel">
        <h3>Assinaturas</h3>
        <p>
          {Object.entries(states)
            .map(
              ([k, v]) =>
                v + " " + data.clients.filter((c) => c.state === k).length,
            )
            .join(" · ")}
        </p>
        {data.clients.map((c) => (
          <div className="row line" key={c.id}>
            {c.name} · {c.plan} · {c.state}
            <small>
              {c.orders} pedidos · {c.errors} erros
            </small>
          </div>
        ))}
      </section>
      <section className="panel">
        <h3>Planos</h3>
        {data.plans.map((p) => (
          <form
            key={p.code}
            onSubmit={async (e) => {
              e.preventDefault();
              try {
                await api(
                  "/admin/plan",
                  Object.fromEntries(new FormData(e.currentTarget)),
                );
                await refetch();
              } catch (e) {
                setError(String(e));
              }
            }}
          >
            <input type="hidden" name="code" value={p.code} />
            <div className="form-grid">
              <strong>{p.code}</strong>
              <label>
                Preço
                <input
                  name="price"
                  type="number"
                  step=".01"
                  required
                  defaultValue={p.price}
                />
              </label>
              <label>
                Lojas
                <input
                  name="stores"
                  type="number"
                  required
                  defaultValue={p.stores}
                />
              </label>
              <label>
                Pedidos
                <input
                  name="orders"
                  type="number"
                  required
                  defaultValue={p.orders}
                />
              </label>
            </div>
            <Button>Atualizar</Button>
          </form>
        ))}
        <ErrorBox error={err} />
      </section>
      <section className="panel">
        <h3>Auditoria</h3>
        {data.logs.map((r, i) => (
          <p key={i}>
            {date(r.created)} · {r.action}
          </p>
        ))}
      </section>
    </>
  );
}
