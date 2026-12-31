# Arquitetura

Monólito modular FastAPI com SQLAlchemy 2, consultas parametrizadas, Alembic e PostgreSQL. React, TypeScript e Vite consultam a API com TanStack Query e usam React Router. Vite encaminha /api no desenvolvimento. Nenhuma chave de provedor é necessária no navegador.

Cada requisição recebe uma sessão SQLAlchemy e uma transação. A autenticação resolve o usuário e Tenant verifica a associação. O PostgreSQL recebe o contexto por transação, e políticas de linha aplicam um segundo controle. Escritas financeiras serializam por empresa. Um arquivo é processado duas vezes, na prévia e na confirmação. A confirmação confere o hash da prévia contra os dados atuais e persiste tudo em uma transação.

Módulos em backend/app incluem auth, team, imports, sheets, finance, ledger, products, closing, reports, billing e admin. Polars normaliza as colunas, OpenPyXL lê e grava XLSX e ReportLab produz PDF. Arquivos originais ficam apenas durante a requisição. Revisões e origem dos dados persistem.

O processamento síncrono atende arquivos pequenos. A leitura do painel carrega o conjunto filtrado e pagina em memória. Antes de ampliar volumes, materializar agregações, paginar no SQL e mover importações grandes para uma fila com idempotência e recuperação.
