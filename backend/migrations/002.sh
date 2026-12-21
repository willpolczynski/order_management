psql -v ON_ERROR_STOP=1 --username postgres --set=pwd="$APP_PASSWORD" <<'SQL'
CREATE ROLE intake LOGIN PASSWORD :'pwd';
GRANT SELECT, INSERT ON trades, receipts, audit TO intake;
GRANT INSERT ON outbox TO intake;
SQL
