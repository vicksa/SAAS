# Configuração de produção planejada

A execução local usa Compose. Para Vercel construir frontend com npm ci e npm run build e publicar dist. Configurar fallback de rotas e proxy de /api para o backend sob a mesma origem. No Render usar backend como raiz, instalar requirements.txt e iniciar uvicorn app.main:app --host 0.0.0.0 --port $PORT --no-access-log. Configurar /health.

No Supabase PostgreSQL usar conexão TLS com credenciais separadas para migração e aplicação. Executar alembic upgrade head com o perfil de migração. Aplicar os grants do script local com um novo perfil restrito e credenciais próprias. Nunca usar o perfil de migração no servidor web.

Definir APP_ENV=production, DEMO=0, FRONTEND_ORIGIN com a origem HTTPS, AUTH_PROVIDER=supabase e BILLING_PROVIDER=asaas_sandbox apenas para homologação. O servidor recebe SUPABASE_URL, SUPABASE_KEY, ASAAS_API_KEY e ASAAS_WEBHOOK_TOKEN. Não expor as variáveis no bundle. Configurar e-mail de confirmação e recuperação OTP. Validar os webhooks em ambiente autorizado.

O Compose local usa credenciais exclusivamente de desenvolvimento. Nunca publicar a demonstração com os mesmos dados ou senhas. A configuração de faturamento possui apenas sandbox e simulação. A ativação comercial depende de revisão e autorização.
