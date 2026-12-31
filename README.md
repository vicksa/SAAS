# RepasseFlow

Cada venda importa. Cada centavo também.

Aplicação brasileira para comparar vendas, descontos e liberações por pedido. O MVP usa arquivos CSV e XLSX genéricos e mantém dados no PostgreSQL. Valores em BRL e datas em America/Sao_Paulo.

## Iniciar localmente

Instale Git e Docker com Compose v2. No Windows use Docker Desktop com WSL2 e contêineres Linux. No Linux e Pop!_OS use Docker Engine com o plugin Compose e acesso ao daemon. Execute no terminal da sua plataforma.

```sh
git clone https://github.com/vicksa/SAAS.git
cd SAAS
docker compose up --build
```

Abra [RepasseFlow](http://localhost:5173) e [Swagger](http://localhost:8712/docs). A primeira execução inicializa o PostgreSQL, cria o perfil restrito, roda Alembic e inicia a API e o Vite. O banco fica na rede interna do Compose. Os serviços web e API escutam no loopback. Para interromper, use Ctrl+C e `docker compose down`. Os volumes persistem.

Crie uma conta, cadastre uma empresa e uma loja. Em **Importar planilha**, selecione a loja, baixe o modelo e revise a prévia. Confirme os pedidos válidos. O painel seleciona o intervalo das vendas importadas. Abra **Divergências** e selecione DEMO-001 para ver o repasse esperado de R$ 114,00 e o recebido de R$ 108,00. Exporte o PDF. Reenvie o arquivo e confira os quatro registros duplicados. Os modelos estão também em [examples](examples/).

### Demonstração isolada

Use um projeto Compose separado e mantenha o ambiente local. O volume tem sufixo diferente para cada modo.

Linux e Pop!_OS

```sh
DEMO=1 docker compose -p repasseflow-demo up --build
```

Windows PowerShell

```powershell
$env:DEMO="1"
docker compose -p repasseflow-demo up --build
```

Abra [a demonstração](http://localhost:5173/demo). Conta sintética `demo@example.org` com senha `RepasseDemo2026`. O botão de entrada preenche os dados automaticamente. A carga cria 3 empresas, 5 lojas, 100 produtos e 2.100 pedidos em 180 dias. A primeira carga pode levar alguns segundos. Em modo normal, a página de apresentação oferece uma prévia sintética estática.

### Configuração

O Compose tem valores locais padrão. Para personalizar, copie `.env.example` para `.env` e ajuste as variáveis. No PowerShell use `Copy-Item .env.example .env`. No Linux use `cp .env.example .env`. Nunca versionar o arquivo preenchido.

- `DEMO` habilita a demonstração. `RF_WEB_PORT` e `RF_API_PORT` alteram portas do host. Se mudar a porta web, inclua a origem em `FRONTEND_ORIGIN`.
- `AUTH_PROVIDER=local` usa Argon2 e sessões em cookie. Para Supabase, use `AUTH_PROVIDER=supabase`, `SUPABASE_URL` e `SUPABASE_KEY` com chave publicável. Habilite confirmação por e-mail e configure o modelo de recuperação para enviar o código OTP.
- `BILLING_PROVIDER=local` simula mudanças e faturas. Para Asaas use `asaas_sandbox`, `ASAAS_API_KEY` e `ASAAS_WEBHOOK_TOKEN`. Só use dados sintéticos do sandbox. A URL do provedor é fixa no código. A integração real depende de credenciais e validação.
- `DATABASE_URL` é obrigatório em execução direta. Use a URL de migração apenas no Alembic e a URL restrita na API. O Compose gerencia as duas internamente.
- `APP_ENV=production` bloqueia login local, demonstração e cobrança simulada. Consulte [deploy](docs/deployment.md).

## Execução direta

Requisitos Python 3.12, Node 22 e PostgreSQL 16. Crie o banco vazio `repasseflow` com um usuário administrador local. Execute `psql -d repasseflow -v ON_ERROR_STOP=1 -f scripts/init-db.sql` como o usuário que executará a migration. A senha do perfil de aplicação do script é exclusiva para desenvolvimento local. Para recuperar a senha de uma conta local execute `python -m app.local_password` com acesso ao banco ou `docker compose exec api python -m app.local_password`.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
export PYTHONPATH=backend
export DATABASE_URL='postgresql+psycopg://localhost/repasseflow'
alembic -c backend/alembic.ini upgrade head
export DATABASE_URL='postgresql+psycopg://rf_app:rf-local-only@localhost/repasseflow'
uvicorn app.main:app --port 8712 --no-access-log
```

Ajuste a primeira URL conforme seu administrador local. No Windows use `py -3.12 -m venv .venv`, `.\.venv\Scripts\Activate.ps1` e substitua `export NOME=valor` por `$env:NOME="valor"`. Para gerar dados, defina `DEMO=1` em um banco separado e execute `python -m app.demo` antes do Uvicorn.

Em outro terminal, execute `cd frontend`, `npm ci` e `npm run dev`.

## Verificação

Use um banco de testes descartável com migrations aplicadas e usuário restrito. Os testes criam usuários e empresas sintéticos. O pipeline em [.github/workflows/ci.yml](.github/workflows/ci.yml) mostra a sequência completa.

```sh
ruff check backend
cd backend && mypy app
```

Na raiz, com `PYTHONPATH=backend`, execute `pytest backend/tests --cov=app.finance --cov-fail-under=90`. Na pasta frontend, execute `npm run lint`, `npm test`, `npm run build`, `npx playwright install chromium` e `npm run e2e` com a aplicação demonstrativa ativa. Para Chrome instalado defina `CHROME_BIN`. A variável `APP_URL` seleciona a URL do frontend.

## Documentos

[Progresso](docs/progress.md) · [Arquitetura](docs/architecture.md) · [Banco](docs/database.md) · [API](docs/api.md) · [Regras financeiras](docs/financial-rules.md) · [Pesquisa](docs/market-research.md) · [Segurança](docs/security.md) · [Modelo comercial](docs/business-model.md) · [Roadmap](ROADMAP.md)
