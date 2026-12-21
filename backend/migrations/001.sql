BEGIN;
CREATE TABLE IF NOT EXISTS trades (
 id uuid PRIMARY KEY,
 source text NOT NULL, execution_id text NOT NULL,
 execution jsonb NOT NULL,
 price numeric(12,4) NOT NULL CHECK(price > 0),
 status text NOT NULL DEFAULT 'RECEIVED',
 version integer NOT NULL DEFAULT 1,
 received_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 UNIQUE(source,execution_id)
);
CREATE INDEX IF NOT EXISTS receipt_order ON trades(received_at,id);
CREATE TABLE IF NOT EXISTS receipts (
 key text PRIMARY KEY, trade_id uuid NOT NULL REFERENCES trades
);
CREATE TABLE IF NOT EXISTS audit (
 trade_id uuid REFERENCES trades, version integer, status text NOT NULL,
 actor text NOT NULL, reason text, recorded_at timestamptz DEFAULT clock_timestamp(),
 PRIMARY KEY(trade_id,version)
);
CREATE TABLE IF NOT EXISTS outbox (
 message_id uuid PRIMARY KEY, correlation_id uuid NOT NULL REFERENCES trades,
 type text NOT NULL, payload jsonb NOT NULL,
 created_at timestamptz DEFAULT clock_timestamp(), published_at timestamptz
);
COMMIT;
