"""Server-configured rewards and fulfilment reservations."""

from alembic import op

revision = "0006"
down_revision = "0005"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE reward_catalogue (
            code text PRIMARY KEY CHECK (code IN ('plus','bag','book','hotel')),
            title text NOT NULL, price integer NOT NULL CHECK (price > 0),
            conditions text NOT NULL, enabled boolean NOT NULL DEFAULT false,
            stock integer CHECK (stock >= 0), per_user integer CHECK (per_user > 0),
            policy text NOT NULL DEFAULT 'append' CHECK (policy IN ('append','inactive_only')),
            hotel_offer jsonb
        )
    """)
    op.execute("""
        INSERT INTO reward_catalogue(code,title,price,conditions,enabled,stock) VALUES
        ('plus','ROVA Plus',1500,'One month of ROVA Plus. Existing paid benefits are preserved.',true,null),
        ('bag','ROVA Travel Bag',5000,'Olive travel backpack. Shipping address and stock confirmation required.',false,0),
        ('book','ROVA Travel Book',10000,'Your photos · Up to 25 pages. Review your layout and confirm shipping before production.',false,0),
        ('hotel','ROVA 1-Night Hotel Stay',20000,'One night at a participating property. Subject to date, occupancy, value limit and manual confirmation.',false,0)
    """)
    op.execute("""
        CREATE TABLE reward_orders (
            id uuid PRIMARY KEY, user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            code text NOT NULL REFERENCES reward_catalogue(code), price integer NOT NULL CHECK(price > 0),
            request_key uuid NOT NULL, request_hash text NOT NULL,
            status text NOT NULL CHECK (status IN ('requested','pending_confirmation','confirmed',
                   'processing','fulfilled','cancelled','failed')),
            shipping text, pages jsonb, hotel_offer jsonb, entitlement_id uuid UNIQUE REFERENCES entitlements(id) ON DELETE SET NULL,
            created_at timestamptz NOT NULL DEFAULT now(), UNIQUE(user_id,request_key)
        )
    """)
    op.execute("""
        CREATE TABLE reward_events (
            id bigserial PRIMARY KEY, order_id uuid NOT NULL REFERENCES reward_orders(id) ON DELETE CASCADE,
            actor uuid NOT NULL, status text NOT NULL, created_at timestamptz NOT NULL DEFAULT now()
        )
    """)


def downgrade() -> None:
    op.drop_table("reward_events")
    op.drop_table("reward_orders")
    op.drop_table("reward_catalogue")
