# API

Swagger em /docs e especificação em /openapi.json na API. Em desenvolvimento o frontend usa o proxy /api. Autenticação por cookie HttpOnly. As rotas de empresa exigem associação ativa.

- POST /api/auth/register e /api/auth/login recebem email, password e name. A verificação de e-mail depende do Supabase. POST /api/logout encerra a sessão atual.
- GET /api/me lista empresas. POST /api/organizations recebe name. GET /api/invites e POST /api/invites/{id} permitem aceitar convites.
- Sob /api/orgs/{org}, GET /settings lista lojas, equipe e regras. POST /stores recebe name e marketplace.
- POST /imports recebe multipart com file, store e mapping em JSON. A prévia devolve token, linhas, duplicidades e erros. Envie novamente com confirm=true e token. GET /imports lista lotes.
- GET /dashboard, /orders e /reports aceitam start, end, store, marketplace, sku, search, reason, status e minimum. Pedidos usam page e issues. Relatórios usam fmt e kind. Para evidência informe oid.
- GET /orders/{id} exibe revisões. POST /orders/{id} recebe state, note e assignee. POST /reconcile recebe tolerance.
- /products, /rules, /billing, /invitations, /tasks e /closings atendem operações específicas. GET /api/consolidated recebe period no primeiro dia do mês e fmt.
- GET /api/orgs/{org}/privacy exporta a empresa. POST /api/orgs/{org}/privacy/delete exige proprietário, nome, senha e confirmation igual a EXCLUIR.
- POST /api/webhooks/asaas exige asaas-access-token. GET /api/admin requer autorização explícita de plataforma.

Códigos 401, 403, 409, 422 e 429 correspondem a sessão inválida, falta de permissão, conflito, entrada inválida e limite de tentativas.
