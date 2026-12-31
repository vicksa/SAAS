// @vitest-environment jsdom
import { test, expect } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import { money, Theme, date } from "./ui";
test("formatação brasileira", () => {
  expect(money(114)).toMatch(/R\$\s114,00/);
  expect(date("2025-07-01")).toBe("01/07/2025");
  expect(money(null)).toBe("—");
});
test("tema acessível", () => {
  render(<Theme />);
  fireEvent.click(screen.getByRole("button", { name: "Alternar tema" }));
  expect(document.documentElement.classList.contains("dark")).toBe(true);
});
