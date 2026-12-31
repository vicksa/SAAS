# Segurança e privacidade

A conta usa Argon2 local ou validação no Supabase. Sessões de oito horas possuem token aleatório, hash no banco e cookie HttpOnly com SameSite Lax. Produção exige cookie Secure. O limitador de autenticação opera por processo. O proxy deve limitar solicitações e definir corretamente a origem.

A associação e o perfil são validados em cada operação. Em tabelas financeiras, políticas de linha restringem o contexto à empresa e ao usuário associados. A API usa consultas parametrizadas. O perfil administrativo depende de users.platform_admin, atribuído exclusivamente pelo operador do banco. Esse perfil consulta métricas e auditoria. Mantenha o banco inacessível ao navegador.

Uploads têm limite de tamanho, linhas, colunas e expansão de ZIP. Fórmulas em XLSX são rejeitadas. CSV e Excel neutralizam texto que possa iniciar uma fórmula. A aplicação não persiste arquivos originais. O banco conserva dados normalizados, erros, evidências e auditoria. O proprietário pode exportar os registros da empresa em JSON ou excluir a empresa após confirmar nome, senha e intenção. A operação exige cancelamento prévio de assinaturas vinculadas. A conta e outras empresas permanecem disponíveis.

Antes de produção, definir retenção, tratamento de backups e exclusão de contas, canal de atendimento, avisos de privacidade, revisão jurídica, backup e restauração, segregação de funções e tratamento de incidentes. Os textos da landing são rascunhos de produto. Evite informações reais na demonstração.
