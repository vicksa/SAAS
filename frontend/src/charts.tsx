import {
  AreaChart,
  Area,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
  Bar,
  BarChart,
} from "recharts";
import { money, date } from "./ui";
export type Point = {
  label: string;
  gross: number;
  net: number;
  received: number;
  divergent: number;
  contribution: number;
};
export const labels: Record<string, string> = {
  gross: "Faturamento bruto",
  net: "Repasse esperado",
  received: "Recebido",
  pending: "Pendente",
  divergent: "Divergências",
  comissao: "Comissões",
  tarifa: "Tarifas",
  frete: "Fretes",
  desconto: "Descontos",
  imposto: "Impostos",
  reembolso: "Reembolsos",
  chargeback: "Chargebacks",
  contribution: "Contribuição estimada",
};
export function Trend({ data, keys }: { data: Point[]; keys: string[] }) {
  return (
    <div className="chart">
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart
          data={data}
          margin={{ top: 8, right: 10, left: 0, bottom: 0 }}
        >
          <CartesianGrid
            vertical={false}
            stroke="var(--border)"
            strokeDasharray="4 4"
          />
          <XAxis
            dataKey="label"
            tickFormatter={(v) => date(v).slice(0, 5)}
            axisLine={false}
            tickLine={false}
            minTickGap={36}
            fontSize={11}
          />
          <YAxis
            tickFormatter={(v) =>
              v >= 1000
                ? (v / 1000).toLocaleString("pt-BR") + " mil"
                : String(v)
            }
            width={48}
            axisLine={false}
            tickLine={false}
            fontSize={11}
          />
          <Tooltip
            labelFormatter={(v) => date(String(v))}
            formatter={(v) => money(Number(v))}
            contentStyle={{
              background: "var(--surface)",
              border: "1px solid var(--border)",
            }}
          />
          {keys.map((key, i) => (
            <Area
              key={key}
              name={labels[key]}
              dataKey={key}
              type="monotone"
              stroke={
                i ? "#7985aa" : key === "divergent" ? "#ef4444" : "#10b981"
              }
              strokeWidth={2.4}
              fill={i ? "#7985aa" : "#10b981"}
              fillOpacity={0.08}
              isAnimationActive={false}
            />
          ))}
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
export function Bars({ data, field }: { data: Point[]; field: string }) {
  return (
    <div className="chart">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} layout="vertical">
          <XAxis type="number" hide />
          <YAxis
            width={100}
            dataKey="label"
            type="category"
            axisLine={false}
            tickLine={false}
            fontSize={11}
          />
          <Tooltip
            formatter={(v) => money(Number(v))}
            contentStyle={{ background: "var(--surface)" }}
          />
          <Bar
            dataKey={field}
            name={labels[field]}
            fill="#10b981"
            radius={3}
            maxBarSize={20}
          />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
