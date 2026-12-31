# Progresso · 31/12/2026

## Entrega local

MVP versionado em main. O fluxo foi verificado com dados sintéticos em PostgreSQL 16 e no Compose. A demonstração usa um volume separado. O repositório contém os modelos de exemplo, a pesquisa, as instruções de execução e o pipeline CI.

- Fundação com React, TypeScript, FastAPI, SQLAlchemy, Alembic, autorização por associação e RLS nas tabelas de domínio. Cadastro, login, perfil, sessões, convites e gestão de lojas.
- CSV e XLSX, mapeamento, prévia, erros por linha, reimportação, eventos independentes, cálculo com Decimal, regras por categoria, tolerância e evidências por revisão. Filtros e análise de divergências com responsável, comentários e relatório.
- Painel de receitas e custos, produtos, histórico de custos, cálculo de preços, relatórios em PDF, CSV e XLSX, exportação de empresa e exclusão por proprietário.
- Planos e limites, teste gratuito, faturamento local, integração Asaas sandbox e autenticação Supabase configuráveis. Painel administrativo inicial com métricas, planos, clientes e auditoria.
- Fechamento mensal, tarefas, transferência de pendências, notificações e consolidado. Demonstração com 3 empresas, 5 lojas, 100 produtos e 2.100 pedidos.

## Verificações locais

- Migrations aplicadas em bancos limpos, perfil restrito e Docker Compose com PostgreSQL 16. Inicialização da demonstração confirmada.
- Pytest com 15 testes aprovados e 100% de cobertura de linhas de app.finance. O TestClient emite aviso de depreciação sobre httpx.
- Ruff, mypy, ESLint, TypeScript e build Vite concluídos. Vitest e React Testing Library com dois testes aprovados. Auditoria npm com zero vulnerabilidades após atualização do jsdom.
- Playwright com quatro testes aprovados no Chrome em 1440 × 940 e 390 × 844. Revisão visual da landing e do painel. Ajuste da tabela móvel para manter valor e situação visíveis.
- O CI inicialmente falhou com o runner Ubuntu 26.04 e depois com o tempo de espera do cadastro. O runner foi fixado em Ubuntu 24.04, a consulta da empresa passou a aguardar o cadastro e o tempo do teste foi ampliado. Consulte o histórico do GitHub Actions.

## Limitações e próximos passos

O layout é genérico e os exemplos são sintéticos. Validar amostras reais autorizadas por canal. O cálculo conserva a revisão até novo processamento. O recálculo manual atualiza a data de referência e as tarifas. A rentabilidade por SKU usa pedidos de item único. O fechamento guarda uma fotografia do mês. O fluxo de caixa usa a data da liberação.

Testar Supabase, e-mail e Asaas sandbox com credenciais. A simulação local registra mudanças de plano sem ciclo automático. O webhook foi testado com payload sintético. O painel administrativo ainda precisa de séries históricas, conversão, churn, gestão de clientes e assinaturas. Permissões comerciais por recurso ainda estão em desenvolvimento.

Próximos passos incluem tratamento de eventos financeiros corretivos, distribuição de custos entre itens, processamento assíncrono para grandes volumes, revisão jurídica de termos e política, proteção de dados, avaliação de carga e backups. Não houve deploy público ou cobrança real.
