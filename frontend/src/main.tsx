import { Account, Closing, Admin, Invites } from "./management";
import { CalendarCheck, ShieldCheck } from "lucide-react";
import { createRoot } from "react-dom/client";
import {
  BrowserRouter,
  Routes,
  Route,
  NavLink,
  Link,
  Navigate,
  useNavigate,
  useLocation,
} from "react-router-dom";
import { useState, useEffect, type FormEvent } from "react";
import { QueryClientProvider, QueryClient } from "@tanstack/react-query";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import {
  LogOut,
  PanelLeft,
  Menu,
  X,
  LayoutDashboard,
  Upload,
  TriangleAlert,
  Store,
  Package,
  FileChartColumn,
  Settings2,
  ReceiptText,
  ChevronDown,
} from "lucide-react";
import {
  api,
  brand,
  Button,
  Theme,
  Loading,
  ErrorBox,
  useData,
  now,
  channels,
  type Me,
  type Settings,
  type Props,
} from "./ui";
import { Landing, Policy } from "./landing";
import { Dashboard, Orders } from "./dashboard";
import { Import, Stores, Products, Reports } from "./forms";
import "@fontsource-variable/inter";
import "@fontsource-variable/geist-mono";
import "./style.css";
if (localStorage.theme === "dark")
  document.documentElement.classList.add("dark");
const client = new QueryClient({
  defaultOptions: { queries: { staleTime: 10000 } },
});
const credentials = z.object({
  email: z.email("E-mail inválido"),
  name: z.string(),
  password: z.string().min(8, "Use pelo menos oito caracteres"),
});
function Auth({
  register = false,
  demo = false,
}: {
  register?: boolean;
  demo?: boolean;
}) {
  const options = useData<{ demo: boolean; provider: string }>("/auth/options");
  const navigate = useNavigate();
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const form = useForm<z.infer<typeof credentials>>({
    resolver: zodResolver(credentials),
    defaultValues: { name: "" },
  });
  async function submit(values: z.infer<typeof credentials>) {
    try {
      const r = await api<{ message?: string }>(
        "/auth/" + (register ? "register" : "login"),
        values,
      );
      if (r.message) {
        setMessage(r.message);
        return;
      }
      client.clear();
      navigate("/app");
    } catch (e) {
      setError(String(e));
    }
  }
  return (
    <div className="auth">
      <header>
        {brand}
        <Theme />
      </header>
      <form onSubmit={form.handleSubmit(submit)}>
        <h2>
          {register
            ? "Crie sua conta"
            : demo
              ? "Explorar demonstração"
              : "Entrar no RepasseFlow"}
        </h2>
        {demo && !options.data?.demo ? (
          <p>Ative a demonstração local com DEMO=1.</p>
        ) : demo ? (
          <>
            <p>
              Ambiente local com dados sintéticos. Use a conta de demonstração
              após executar a carga inicial.
            </p>
            <Button
              type="button"
              onClick={() =>
                submit({
                  email: "demo@example.org",
                  name: "",
                  password: "RepasseDemo2026",
                })
              }
            >
              Entrar na demonstração
            </Button>
          </>
        ) : (
          <>
            {register && (
              <label>
                Nome
                <input
                  required
                  autoComplete="name"
                  {...form.register("name")}
                />
              </label>
            )}
            <label>
              E-mail
              <input
                type="email"
                autoComplete="email"
                required
                {...form.register("email")}
              />
            </label>
            <label>
              Senha
              <input
                type="password"
                required
                autoComplete={register ? "new-password" : "current-password"}
                {...form.register("password")}
              />
            </label>
            <ErrorBox
              error={
                form.formState.errors.email?.message ||
                form.formState.errors.password?.message
              }
            />
            <Button disabled={form.formState.isSubmitting}>
              {register ? "Criar conta" : "Entrar"}
            </Button>
          </>
        )}
        <ErrorBox error={error} />
        <p>{message}</p>
        {!register && !demo && options.data?.provider === "supabase" && (
          <Link to="/recuperar">Recuperar senha</Link>
        )}
        <Link to={register ? "/entrar" : "/cadastro"}>
          {register ? "Já tenho conta" : "Criar conta gratuita"}
        </Link>
      </form>
    </div>
  );
}
const sections = [
  ["", "Visão financeira", LayoutDashboard],
  ["importar", "Importar planilha", Upload],
  ["pedidos", "Pedidos", ReceiptText],
  ["divergencias", "Divergências", TriangleAlert],
  ["produtos", "Produtos", Package],
  ["relatorios", "Relatórios", FileChartColumn],
  ["lojas", "Lojas e regras", Store],
  ["fechamento", "Fechamento", CalendarCheck],
  ["conta", "Empresa e plano", Settings2],
  ["admin", "Administração", ShieldCheck],
] as const;
function period(mode: string) {
  const end = now();
  const d = new Date(end + "T12:00:00Z");
  if (mode === "month" || mode === "last") {
    d.setUTCDate(1);
    if (mode === "last") {
      d.setUTCDate(0);
      const last = d.toISOString().slice(0, 10);
      d.setUTCDate(1);
      return [d.toISOString().slice(0, 10), last];
    }
  } else d.setUTCDate(d.getUTCDate() - Number(mode) + 1);
  return [d.toISOString().slice(0, 10), end];
}
function Workspace() {
  const me = useData<Me>("/me");
  const [org, setOrg] = useState(localStorage.org || "");
  const [store, setStore] = useState("");
  const [market, setMarket] = useState("");
  const [sku, setSku] = useState("");
  const [mode, setMode] = useState("30");
  const [dates, setDates] = useState(period("30"));
  const [menu, setMenu] = useState(false);
  const [collapsed, setCollapsed] = useState(false);
  const [message, notify] = useState("");
  const [creating, setCreating] = useState(false);
  const navigate = useNavigate();
  const page = useLocation().pathname.split("/")[2] || "";
  const selected =
    me.data?.organizations.find((o) => o.id === org) ||
    me.data?.organizations[0];
  const root = "/orgs/" + selected?.id;
  const settings = useData<Settings>(root + "/settings", !!selected);
  useEffect(() => {
    if (message) {
      const timer = setTimeout(() => notify(""), 4500);
      return () => clearTimeout(timer);
    }
  }, [message]);
  function selectCompany(id: string) {
    setOrg(id);
    localStorage.org = id;
    setStore("");
    setSku("");
    setMarket("");
    setCreating(false);
    navigate("/app");
  }
  async function create(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    try {
      const r = await api<{ id: string }>(
        "/organizations",
        Object.fromEntries(new FormData(e.currentTarget)),
      );
      await me.refetch({ throwOnError: true });
      selectCompany(r.id);
      navigate("/app/lojas");
    } catch (err) {
      notify(String(err));
    }
  }
  if (me.isPending) return <Loading />;
  if (!me.data) return <Navigate to="/entrar" replace />;
  if (!selected || creating)
    return (
      <div className="auth">
        <header>{brand}</header>
        <form onSubmit={create}>
          <Invites
            accept={async (id) => {
              await me.refetch();
              selectCompany(id);
            }}
          />
          <h2>Cadastre sua empresa</h2>
          <label>
            Nome da empresa
            <input name="name" required maxLength={100} />
          </label>
          <Button>Criar empresa</Button>
          {selected && (
            <Button
              variant="plain"
              type="button"
              onClick={() => setCreating(false)}
            >
              Voltar
            </Button>
          )}
          <p>{message}</p>
        </form>
      </div>
    );
  if (!settings.data)
    return settings.error ? <ErrorBox error={settings.error} /> : <Loading />;
  const config = settings.data;
  const query = new URLSearchParams({
    start: dates[0],
    end: dates[1],
    ...(store ? { store } : {}),
    marketplace: market,
    sku,
  }).toString();
  const props: Props = {
    root,
    settings: config,
    query,
    notify,
    range: (a, b) => {
      setMode("custom");
      setDates([a, b]);
      setStore("");
      setSku("");
      setMarket("");
    },
  };
  return (
    <div
      className={
        "workspace " + (collapsed ? "collapsed " : "") + (menu ? "opened" : "")
      }
    >
      {menu && (
        <button
          aria-label="Fechar menu"
          className="overlay"
          onClick={() => setMenu(false)}
        />
      )}
      <aside>
        <div className="row">
          {brand}
          <button
            className="icon mobile"
            onClick={() => setMenu(false)}
            aria-label="Fechar"
          >
            <X />
          </button>
        </div>
        <div className="company">
          <Store />
          <select
            aria-label="Empresa"
            value={selected.id}
            onChange={(e) =>
              e.target.value === "add"
                ? setCreating(true)
                : selectCompany(e.target.value)
            }
          >
            {me.data.organizations.map((o) => (
              <option key={o.id} value={o.id}>
                {o.name}
              </option>
            ))}
            <option value="add">+ Nova empresa</option>
          </select>
          <ChevronDown />
        </div>
        <nav>
          {sections
            .filter((s) => s[0] !== "admin" || me.data?.user.platform_admin)
            .map(([path, label, Icon]) => (
              <NavLink
                key={path}
                end
                to={"/app/" + path}
                title={label}
                onClick={() => setMenu(false)}
              >
                <Icon />
                <span>{label}</span>
              </NavLink>
            ))}
        </nav>
        <div className="profile">
          <div className="avatar">
            {me.data.user.name.slice(0, 2).toUpperCase()}
          </div>
          <div>
            <strong>{me.data.user.name}</strong>
            <small>{config.plan.code}</small>
          </div>
          <button
            className="icon"
            title="Sair"
            aria-label="Sair"
            onClick={async () => {
              await api("/logout", {});
              client.clear();
              navigate("/");
            }}
          >
            <LogOut />
          </button>
        </div>
      </aside>
      <main>
        <header>
          <button
            className="icon desktop"
            aria-label="Recolher menu"
            onClick={() => setCollapsed(!collapsed)}
          >
            <PanelLeft />
          </button>
          <button
            className="icon mobile"
            aria-label="Abrir menu"
            onClick={() => setMenu(true)}
          >
            <Menu />
          </button>
          <h1>{sections.find((s) => s[0] === page)?.[1]}</h1>
          {me.data.demo && <small className="demo">Demonstração</small>}
          <Theme />
          <Button asChild className="desktop">
            <Link to="/app/importar">
              <Upload />
              Importar
            </Link>
          </Button>
        </header>
        <div className="content" key={selected.id}>
          {["", "pedidos", "divergencias", "relatorios"].includes(page) && (
            <div className="filters">
              <select
                aria-label="Período"
                value={mode}
                onChange={(e) => {
                  setMode(e.target.value);
                  if (e.target.value !== "custom")
                    setDates(period(e.target.value));
                }}
              >
                {Object.entries({
                  "1": "Hoje",
                  "7": "Últimos 7 dias",
                  "30": "Últimos 30 dias",
                  month: "Mês atual",
                  last: "Mês anterior",
                  custom: "Personalizado",
                }).map(([k, n]) => (
                  <option key={k} value={k}>
                    {n}
                  </option>
                ))}
              </select>
              {mode === "custom" &&
                dates.map((v, i) => (
                  <input
                    key={i}
                    aria-label={i ? "Fim" : "Início"}
                    type="date"
                    value={v}
                    onChange={(e) =>
                      setDates(
                        i
                          ? [dates[0], e.target.value]
                          : [e.target.value, dates[1]],
                      )
                    }
                  />
                ))}
              <select
                aria-label="Loja"
                value={store}
                onChange={(e) => setStore(e.target.value)}
              >
                <option value="">Todas as lojas</option>
                {config.stores.map((s) => (
                  <option value={s.id} key={s.id}>
                    {s.name}
                  </option>
                ))}
              </select>
              <select
                aria-label="Canal"
                value={market}
                onChange={(e) => setMarket(e.target.value)}
              >
                <option value="">Todos os canais</option>
                {channels.map((c) => (
                  <option key={c}>{c}</option>
                ))}
              </select>
              <input
                placeholder="SKU do produto"
                aria-label="SKU"
                value={sku}
                onChange={(e) => setSku(e.target.value)}
              />
            </div>
          )}
          <Routes>
            <Route index element={<Dashboard {...props} />} />
            <Route path="pedidos" element={<Orders {...props} />} />
            <Route path="divergencias" element={<Orders {...props} issues />} />
            <Route path="importar" element={<Import {...props} />} />
            <Route path="lojas" element={<Stores {...props} />} />
            <Route path="produtos" element={<Products {...props} />} />
            <Route path="relatorios" element={<Reports {...props} />} />
            <Route
              path="fechamento"
              element={<Closing {...props} companies={me.data.organizations} />}
            />
            <Route path="admin" element={<Admin />} />
            <Route
              path="conta"
              element={
                <Account
                  {...props}
                  me={me.data}
                  accept={async (id) => {
                    await me.refetch();
                    selectCompany(id);
                  }}
                />
              }
            />
          </Routes>
        </div>
        {message && (
          <div className="toast" role="status">
            {message}
          </div>
        )}
      </main>
    </div>
  );
}
createRoot(document.getElementById("root")!).render(
  <QueryClientProvider client={client}>
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Landing />} />
        <Route path="/entrar" element={<Auth />} />
        <Route path="/cadastro" element={<Auth register />} />
        <Route path="/recuperar" element={<Recovery />} />
        <Route path="/demo" element={<Auth demo />} />
        <Route path="/privacidade" element={<Policy privacy />} />
        <Route path="/termos" element={<Policy privacy={false} />} />
        <Route path="/app/*" element={<Workspace />} />
        <Route path="*" element={<Navigate to="/" />} />
      </Routes>
    </BrowserRouter>
  </QueryClientProvider>,
);

function Recovery() {
  const [message, setMessage] = useState("");
  const [requested, setRequested] = useState(false);
  return (
    <div className="auth">
      <header>{brand}</header>
      <form
        onSubmit={async (e) => {
          e.preventDefault();
          try {
            const r = await api<{ message: string }>(
              "/recovery",
              Object.fromEntries(new FormData(e.currentTarget)),
            );
            setMessage(r.message);
            setRequested(true);
          } catch (err) {
            setMessage(String(err));
          }
        }}
      >
        <h2>Recuperar senha</h2>
        <label>
          E-mail
          <input type="email" name="email" required />
        </label>
        {requested && (
          <>
            <label>
              Código enviado por e-mail
              <input name="token" required />
            </label>
            <label>
              Nova senha
              <input type="password" name="password" minLength={8} required />
            </label>
          </>
        )}
        <Button>{requested ? "Salvar senha" : "Solicitar código"}</Button>
        <p role="status">{message}</p>
        <Link to="/entrar">Entrar</Link>
      </form>
    </div>
  );
}
