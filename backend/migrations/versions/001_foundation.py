from alembic import op

revision = "001"
down_revision = None

tenant_tables = (
    "stores",
    "imports",
    "orders",
    "order_items",
    "settlement_events",
    "reconciliations",
    "discrepancies",
    "discrepancy_comments",
    "audit_logs",
    "marketplace_fee_rules",
    "products",
    "product_cost_history",
    "monthly_closings",
    "tasks",
    "subscriptions",
    "invoices",
    "notifications",
    "import_errors",
    "financial_transactions",
)


def upgrade():
    op.execute("""
    CREATE TABLE users(id uuid primary key default gen_random_uuid(), email text unique not null, name text not null, password text, external_id uuid unique, platform_admin boolean not null default false);
    CREATE TABLE sessions(token text primary key, user_id uuid references users on delete cascade, expires timestamptz not null);
    CREATE TABLE organizations(id uuid primary key default gen_random_uuid(), name text not null, tolerance numeric(6,2) not null default .01 check(tolerance between 0 and 10), office text, created timestamptz default now());
    CREATE TABLE organization_members(org uuid references organizations on delete cascade, user_id uuid references users, role text not null check(role in ('owner','admin','analyst','accountant','viewer')), primary key(org,user_id));
    CREATE TABLE invitations(id uuid primary key default gen_random_uuid(),org uuid references organizations on delete cascade,email text not null, role text not null, expires timestamptz default now()+interval '7 days',unique(org,email));
    CREATE TABLE marketplaces(name text primary key);
    INSERT INTO marketplaces VALUES ('Mercado Livre'),('Shopee'),('Amazon'),('Magalu'),('Shein'),('Outro');
    CREATE TABLE plans(code text primary key, price numeric(10,2) check(price>=0), stores int check(stores>0), orders int check(orders>0));
    INSERT INTO plans VALUES ('Starter',59.90,1,300),('Pro',129.90,3,2000),('Business',249.90,10,10000),('Enterprise',null,null,null);
    CREATE TABLE subscriptions(org uuid primary key references organizations on delete cascade, plan text references plans default 'Starter', state text not null default 'trial', trial_end timestamptz default now()+interval '7 days', provider_id text unique, activated timestamptz, cancelled timestamptz);
    CREATE TABLE invoices(org uuid references subscriptions on delete cascade, id text primary key, amount numeric(14,2) not null, state text not null, created timestamptz default now());
    CREATE TABLE webhook_events(id text primary key, event text not null, created timestamptz default now());
    CREATE TABLE stores(org uuid references organizations on delete cascade,id uuid default gen_random_uuid(), name text not null, marketplace text references marketplaces not null, primary key(org,id),unique(org,name));
    CREATE TABLE imports(org uuid, id uuid default gen_random_uuid(), store uuid, digest text not null, mapping jsonb not null, summary jsonb not null, created timestamptz default now(),primary key(org,id),foreign key(org,store) references stores on delete cascade,unique(org,store,digest));
    CREATE TABLE import_errors(org uuid, batch uuid, line int, reason text, foreign key(org,batch) references imports on delete cascade);
    CREATE TABLE orders(org uuid, id uuid default gen_random_uuid(), store uuid not null, number text not null, sold date not null, due date, gross numeric(16,2) not null check(gross>=0), expected numeric(16,2), received numeric(16,2) not null default 0, status text not null, reason text not null, details jsonb not null, primary key(org,id),foreign key(org,store) references stores on delete cascade,unique(org,store,number));
    CREATE INDEX order_dates ON orders(org,sold,status);
    CREATE TABLE order_items(org uuid, order_id uuid, item text, sku text, quantity int check(quantity>0), gross numeric(16,2), primary key(org,order_id,item),foreign key(org,order_id) references orders on delete cascade);
    CREATE TABLE settlement_events(org uuid,order_id uuid, event text, released date not null, amount numeric(16,2) not null, primary key(org,order_id,event), foreign key(org,order_id) references orders on delete cascade);
    CREATE INDEX settlement_dates ON settlement_events(org,released);
    CREATE TABLE financial_transactions(org uuid,order_id uuid, batch uuid, line int, kind text, amount numeric(16,2),foreign key(org,order_id) references orders on delete cascade,foreign key(org,batch) references imports on delete cascade);
    CREATE TABLE reconciliations(org uuid, order_id uuid, revision bigint generated always as identity, evidence jsonb not null, created timestamptz default now(),primary key(org,order_id,revision),foreign key(org,order_id) references orders on delete cascade);
    CREATE TABLE discrepancies(org uuid,order_id uuid, assignee uuid, state text not null, primary key(org,order_id),foreign key(org,order_id) references orders on delete cascade,foreign key(org,assignee) references organization_members);
    CREATE TABLE discrepancy_comments(org uuid, order_id uuid, author uuid references users, note text not null, created timestamptz default now(),foreign key(org,order_id) references discrepancies on delete cascade);
    CREATE TABLE audit_logs(org uuid references organizations on delete cascade,actor uuid references users, action text, target text, created timestamptz default now());
    CREATE TABLE marketplace_fee_rules(org uuid references organizations on delete cascade, id uuid default gen_random_uuid(),marketplace text references marketplaces,category text, starts date, rate numeric(7,4) check(rate between 0 and 100), fixed numeric(14,2) check(fixed>=0), primary key(org,id),unique(org,marketplace,category,starts));
    CREATE TABLE products(org uuid references organizations on delete cascade, sku text, name text,category text,primary key(org,sku));
    CREATE TABLE product_cost_history(org uuid, sku text, starts date, acquisition numeric(14,2), manufacturing numeric(14,2), packaging numeric(14,2), operational numeric(14,2), tax numeric(7,4), margin numeric(7,4), price numeric(14,2),primary key(org,sku,starts),foreign key(org,sku) references products on delete cascade);
    CREATE TABLE monthly_closings(org uuid references organizations on delete cascade, period date, checklist jsonb, closed timestamptz, snapshot jsonb, primary key(org,period));
    CREATE TABLE tasks(org uuid, id uuid default gen_random_uuid(), period date, title text, assignee uuid, done boolean default false,primary key(org,id),foreign key(org,period) references monthly_closings on delete cascade,foreign key(org,assignee) references organization_members);
    CREATE TABLE notifications(org uuid, user_id uuid, message text, created timestamptz default now(),foreign key(org,user_id) references organization_members on delete cascade);
    """)
    for table in tenant_tables:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(f"""CREATE POLICY tenant ON {table} USING (org=nullif(current_setting('rf.org',true),'')::uuid AND EXISTS
        (SELECT 1 FROM organization_members m WHERE m.org={table}.org AND m.user_id=nullif(current_setting('rf.user',true),'')::uuid))""")


def downgrade():
    op.execute(
        "DROP TABLE "
        + ", ".join(tenant_tables)
        + ", webhook_events, invitations, organization_members, organizations, sessions, users, plans, marketplaces CASCADE"
    )
