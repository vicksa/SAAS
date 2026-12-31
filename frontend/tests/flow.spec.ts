import { test, expect } from "@playwright/test";
test("importação, conferência e exportação", async ({ page }, info) => {
  const button = (name: string) =>
    page.getByRole("button", { name, exact: true });
  const mobile = info.project.name === "mobile";
  await page.goto("/");
  await page.waitForTimeout(450);
  await page.screenshot({ path: info.outputPath("landing.png") });
  await page
    .getByRole("link", { name: "Começar gratuitamente", exact: true })
    .first()
    .click();
  await page.getByLabel("Nome").fill("Conta de teste");
  await page.getByLabel("E-mail").fill("teste" + Date.now() + "@example.org");
  await page.getByLabel("Senha").fill("sintetico123");
  await button("Criar conta").click();
  await page.getByLabel("Nome da empresa").fill("Mercado Teste");
  await button("Criar empresa").click();
  await expect(page).toHaveURL(/\/app\/lojas$/);
  await page.getByLabel("Nome da loja").fill("Minha loja");
  await button("Cadastrar loja").click();
  await expect(page.getByText("Loja cadastrada")).toBeVisible();
  if (mobile) await button("Abrir menu").click();
  await page.getByRole("link", { name: "Importar planilha" }).click();
  await page
    .locator("input[type=file]")
    .setInputFiles("../examples/sintetico." + (mobile ? "xlsx" : "csv"));
  await button("Visualizar planilha").click();
  await button("Confirmar importação").click();
  await page.getByRole("link", { name: "Ver divergências" }).click();
  await button("DEMO-001").click();
  await expect(
    page.getByText("Repasse incompleto após o vencimento", { exact: true }),
  ).toBeVisible();
  const download = page.waitForEvent("download");
  await page.getByText("Relatório para contestação").click();
  expect((await download).suggestedFilename()).toContain(".pdf");
  await button("Fechar").click();
  if (mobile) await button("Abrir menu").click();
  await page.getByRole("link", { name: "Visão financeira" }).click();
  await expect(page.getByText("3 vendas")).toBeVisible();
  await expect(
    page.getByRole("columnheader", { name: "Diferença" }),
  ).toBeVisible();
});
test("painel demonstrativo", async ({ page }, info) => {
  page.on("response", (r) => {
    if (r.status() >= 400) console.log(r.status(), r.url());
  });
  await page.goto("/demo");
  await page.getByRole("button", { name: "Entrar na demonstração" }).click();
  await expect(page.getByText("Composição dos custos")).toBeVisible();
  await page.waitForTimeout(700);
  await page.screenshot({
    path: info.outputPath("dashboard.png"),
    fullPage: true,
  });
  expect(
    await page.evaluate(() => document.body.scrollWidth <= window.innerWidth),
  ).toBe(true);
});
