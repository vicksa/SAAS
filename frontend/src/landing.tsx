import {
  ArrowRight,
  ArrowUpRight,
  ChartNoAxesCombined,
  FileSpreadsheet,
  ScanSearch,
  Check,
  Menu,
  X,
} from "lucide-react";
import { Link } from "react-router-dom";
import { useState } from "react";
import { motion } from "motion/react";
import { brand, Button, Theme, money, useData } from "./ui";
import { Trend } from "./charts";
const defaultPlans = [
  ["Starter", "59,90", "1 loja", "300 pedidos", "Conciliação e painel"],
  ["Pro", "129,90", "3 lojas", "2.000 pedidos", "Análise de rentabilidade"],
  ["Business", "249,90", "10 lojas", "10.000 pedidos", "Equipe e fechamento"],
  [
    "Enterprise",
    "Sob consulta",
    "Lojas personalizadas",
    "Volume negociado",
    "Atendimento dedicado",
  ],
];
const questions = [
  [
    "Preciso conectar minha conta?",
    "Você pode começar com o modelo CSV ou XLSX. Se o seu relatório tem outras colunas, faça o mapeamento na prévia.",
  ],
  [
    "Como o sistema trata pagamentos parciais?",
    "Cada liberação tem um identificador próprio. O saldo em aberto permanece pendente até a data prevista.",
  ],
  [
    "Como conferir o cálculo?",
    "Abra o pedido para consultar valores, eventos e histórico. Você pode baixar as evidências para revisão.",
  ],
  [
    "O que acontece após sete dias?",
    "A assinatura precisa ser ativada para novas importações. Você mantém acesso às consultas.",
  ],
];
export function Landing() {
  const [open, set] = useState(false);
  const options = useData<{ demo: boolean }>("/auth/options");
  const catalog =
    useData<
      {
        code: string;
        price: number | null;
        stores: number | null;
        orders: number | null;
      }[]
    >("/plans");
  const plans =
    catalog.data?.map((p) => [
      p.code,
      p.price === null ? "Sob consulta" : money(p.price),
      p.stores
        ? p.stores + (p.stores === 1 ? " loja" : " lojas")
        : "Lojas personalizadas",
      p.orders
        ? p.orders.toLocaleString("pt-BR") + " pedidos"
        : "Volume negociado",
      defaultPlans.find((d) => d[0] === p.code)?.[4] || "",
    ]) ||
    defaultPlans.map(([name, price, ...rest]) => [
      name,
      name === "Enterprise" ? price : "R$ " + price,
      ...rest,
    ]);
  const points = [
    24, 32, 27, 43, 38, 44, 42, 56, 49, 60, 55, 71, 65, 68, 83, 76, 89,
  ].map((n, i) => ({
    label: "2025-06-" + String(i + 1).padStart(2, "0"),
    gross: n * 100,
    net: n * 78,
    received: 0,
    divergent: 0,
    contribution: 0,
  }));
  return (
    <div className="marketing">
      <header>
        {brand}
        <nav className={open ? "visible-nav" : ""} onClick={() => set(false)}>
          <a href="#como">Como funciona</a>
          <a href="#recursos">Recursos</a>
          <a href="#planos">Planos</a>
          <a href="#faq">Dúvidas</a>
        </nav>
        <Theme />
        <Link to="/entrar">Entrar</Link>
        <Button asChild className="desktop">
          <Link to="/cadastro">
            Começar grátis <ArrowRight />
          </Link>
        </Button>
        <button
          className="mobile icon"
          aria-label="Menu"
          onClick={() => set(!open)}
        >
          {open ? <X /> : <Menu />}
        </button>
      </header>
      <section className="hero">
        <motion.div
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.32 }}
        >
          <p className="eyebrow">Cada venda importa. Cada centavo também.</p>
          <h1>
            Você sabe quanto realmente
            <br className="desktop" /> recebe <em>por cada venda?</em>
          </h1>
          <p className="lead">
            Confira seus repasses, identifique divergências e descubra a margem
            real dos seus produtos em um único lugar.
          </p>
          <div className="actions">
            <Button asChild>
              <Link to="/cadastro">
                Começar gratuitamente <ArrowRight />
              </Link>
            </Button>
            {options.data?.demo ? (
              <Button variant="outline" asChild>
                <Link to="/demo">
                  Explorar demonstração <ArrowUpRight />
                </Link>
              </Button>
            ) : (
              <Button variant="outline" asChild>
                <a href="#previa">
                  Explorar demonstração <ArrowUpRight />
                </a>
              </Button>
            )}
          </div>
        </motion.div>
        <div className="preview" id="previa">
          <div className="row">
            <strong>Visão financeira</strong>
            <small>Prévia com dados sintéticos</small>
          </div>
          <div className="metrics">
            {[
              "Faturamento bruto",
              "Repasse esperado",
              "Recebido",
              "Divergências",
            ].map((a, i) => (
              <div key={a}>
                <small>{a}</small>
                <b>{money([92200, 71916, 71380, 536][i])}</b>
              </div>
            ))}
          </div>
          <h3>Receita bruta e líquida</h3>
          <Trend data={points} keys={["gross", "net"]} />
        </div>
      </section>
      <section id="como">
        <h2>Do pedido ao repasse</h2>
        <div className="three">
          {[
            [
              FileSpreadsheet,
              "Importe a planilha",
              "Escolha a loja, revise as colunas e confirme os pedidos.",
            ],
            [
              ScanSearch,
              "Confira cada diferença",
              "Uma tarifa inesperada ou um frete maior pode mudar seu resultado. Compare o valor previsto com os eventos de liberação.",
            ],
            [
              ChartNoAxesCombined,
              "Acompanhe o resultado",
              "Veja o que entrou, o que ainda está no prazo e quais pedidos precisam de revisão.",
            ],
          ].map(([Icon, title, desc]) => (
            <article key={String(title)}>
              <Icon />
              <h3>{String(title)}</h3>
              <p>{String(desc)}</p>
            </article>
          ))}
        </div>
      </section>
      <section id="recursos">
        <h2>Controle financeiro por loja</h2>
        <div className="three">
          {[
            "Conciliação com tolerância configurável",
            "Histórico de custos por SKU",
            "Revisão com responsável e comentários",
            "Exportação em PDF, Excel e CSV",
            "Comparativo de canais",
            "Simulador de preços",
          ].map((s) => (
            <span key={s}>
              <Check />
              {s}
            </span>
          ))}
        </div>
      </section>
      <section id="planos">
        <h2>Planos mensais</h2>
        <p>Experimente por sete dias. Limites por empresa.</p>
        <div className="plans">
          {plans.map(([name, price, ...features]) => (
            <article key={name}>
              <h3>{name}</h3>
              <b>{price}</b>
              {features.map((v) => (
                <p key={v}>{v}</p>
              ))}
              <Button variant="outline" asChild>
                <Link to="/cadastro">Criar conta</Link>
              </Button>
            </article>
          ))}
        </div>
      </section>
      <section id="faq">
        <h2>Perguntas frequentes</h2>
        {questions.map(([q, a]) => (
          <details key={q}>
            <summary>{q}</summary>
            <p>{a}</p>
          </details>
        ))}
      </section>
      <section className="cta">
        <h2>Confira seu primeiro repasse</h2>
        <Button asChild>
          <Link to="/cadastro">
            Começar gratuitamente <ArrowRight />
          </Link>
        </Button>
      </section>
      <footer>
        {brand}
        <Link to="/privacidade">Privacidade</Link>
        <Link to="/termos">Termos de uso</Link>
      </footer>
    </div>
  );
}
export function Policy({ privacy }: { privacy: boolean }) {
  return (
    <div className="marketing">
      <header>
        {brand}
        <Link to="/">Voltar</Link>
      </header>
      <section>
        <h2>{privacy ? "Política de privacidade" : "Termos de uso"}</h2>
        {privacy ? (
          <p>
            O RepasseFlow processa dados de conta, pedidos, custos e repasses
            para conciliação e auditoria. O acesso depende das permissões de
            cada empresa. O arquivo original é descartado após o processamento.
            Os registros importados permanecem no banco da empresa. Consulte o
            responsável da empresa para solicitar acesso, correção ou exclusão
            dos dados.
          </p>
        ) : (
          <p>
            Use apenas arquivos e contas que você tem autorização para
            administrar. Revise o mapeamento e as regras de cálculo antes de
            utilizar os relatórios. A análise depende dos dados fornecidos. A
            decisão de contestar um repasse cabe ao responsável pela loja. O
            teste dura sete dias e os limites são aplicados por empresa.
          </p>
        )}
      </section>
    </div>
  );
}
