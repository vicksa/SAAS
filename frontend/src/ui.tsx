import { Slot } from "@radix-ui/react-slot";
import { cva } from "class-variance-authority";
import { twMerge } from "tailwind-merge";
import type { ComponentProps } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { Moon, Sun } from "lucide-react";
export const money = (value: number | null | undefined) =>
  value == null
    ? "—"
    : value.toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
export const date = (s?: string) =>
  s ? new Date(s.slice(0, 10) + "T12:00:00").toLocaleDateString("pt-BR") : "—";
export const now = () => {
  const parts = new Intl.DateTimeFormat("en-US", {
    timeZone: "America/Sao_Paulo",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).formatToParts(new Date());
  return ["year", "month", "day"]
    .map((key) => parts.find((p) => p.type === key)?.value)
    .join("-");
};
export const brand = (
  <Link className="brand" to="/">
    <img src="/logo.svg" alt="" />
    RepasseFlow
  </Link>
);
export function Theme() {
  return (
    <button
      className="icon"
      aria-label="Alternar tema"
      title="Alternar tema"
      onClick={() => {
        document.documentElement.classList.toggle("dark");
        localStorage.theme = document.documentElement.classList.contains("dark")
          ? "dark"
          : "light";
      }}
    >
      <Moon className="dark:hidden" />
      <Sun className="hidden dark:block" />
    </button>
  );
}
const variants = cva("btn", {
  variants: {
    variant: { primary: "primary", plain: "plain", outline: "outline" },
  },
  defaultVariants: { variant: "primary" },
});
export function Button({
  asChild,
  variant,
  className,
  ...props
}: ComponentProps<"button"> & {
  asChild?: boolean;
  variant?: "plain" | "outline" | "primary";
}) {
  const Comp = asChild ? Slot : "button";
  return (
    <Comp className={twMerge(variants({ variant }), className)} {...props} />
  );
}
export async function api<T>(path: string, body?: unknown): Promise<T> {
  const response = await fetch("/api" + path, {
    method: body ? "POST" : "GET",
    body:
      body instanceof FormData ? body : body ? JSON.stringify(body) : undefined,
    headers:
      body && !(body instanceof FormData)
        ? { "Content-Type": "application/json" }
        : {},
  });
  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw new Error(
      typeof error.detail === "string"
        ? error.detail
        : "Confira os campos e tente novamente",
    );
  }
  return response.json();
}
export const useData = <T,>(path: string, enabled = true) =>
  useQuery({
    queryKey: [path],
    queryFn: () => api<T>(path),
    retry: false,
    enabled,
  });
export function Loading() {
  return <div role="status" aria-label="Carregando" className="loading" />;
}
export function ErrorBox({ error }: { error: unknown }) {
  return error ? (
    <p role="alert" className="error">
      {String(error instanceof Error ? error.message : error)}
    </p>
  ) : null;
}
export type Org = { id: string; name: string; role: string; tolerance: number };
export type Me = {
  user: { name: string; email: string; platform_admin: boolean };
  organizations: Org[];
  demo: boolean;
  provider: string;
};
export type Shop = { name: string; id: string; marketplace: string };
export type Settings = {
  stores: Shop[];
  members: { name: string; id: string; email: string; role: string }[];
  org: Org;
  plan: { code: string; state: string; trial_end: string };
  plans: { code: string; price: number; orders: number; stores: number }[];
  rules: {
    marketplace: string;
    category: string;
    starts: string;
    rate: number;
    fixed: number;
  }[];
};
export type Props = {
  root: string;
  settings: Settings;
  query: string;
  notify: (message: string) => void;
  range: (start: string, end: string) => void;
};
export const channels = [
  "Mercado Livre",
  "Shopee",
  "Amazon",
  "Magalu",
  "Shein",
  "Outro",
];
