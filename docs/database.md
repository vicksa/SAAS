# Modelo de dados

UUIDs identificam empresas, lojas, pedidos e lotes. Chaves compostas incluem a empresa nas referências financeiras. As tabelas financeiras usam RLS forçado. O usuário da aplicação precisa de NOSUPERUSER e NOBYPASSRLS. A migration inicial contém o DDL completo.

```mermaid
erDiagram
  users ||--o{ sessions : possui
  users ||--o{ organization_members : participa
  organizations ||--o{ organization_members : permite
  organizations ||--o{ invitations : convida
  organizations ||--o{ stores : administra
  marketplaces ||--o{ stores : canal
  stores ||--o{ imports : recebe
  imports ||--o{ import_errors : registra
  stores ||--o{ orders : vende
  orders ||--o{ order_items : inclui
  orders ||--o{ settlement_events : libera
  orders ||--o{ financial_transactions : registra
  imports ||--o{ financial_transactions : origina
  orders ||--o{ reconciliations : revisa
  orders ||--o| discrepancies : sinaliza
  discrepancies ||--o{ discrepancy_comments : comenta
  organizations ||--o{ products : cadastra
  products ||--o{ product_cost_history : versiona
  organizations ||--o{ marketplace_fee_rules : configura
  organizations ||--o{ monthly_closings : fecha
  monthly_closings ||--o{ tasks : acompanha
  organization_members ||--o{ notifications : recebe
  organizations ||--o{ audit_logs : audita
  organizations ||--|| subscriptions : assina
  plans ||--o{ subscriptions : limita
  subscriptions ||--o{ invoices : fatura
  webhook_events {
    text id PK
    text event
  }
```

A unicidade de pedido vale por empresa e loja. Itens e liberações têm identificadores por pedido. Importações usam hash do arquivo e mapeamento. Evidências JSON preservam parâmetros originais e resultados. A tabela de webhooks deduplica pelo identificador do provedor.
