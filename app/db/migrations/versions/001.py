from alembic import op

revision = "001"
down_revision = None


def upgrade() -> None:
    for sql in [
        """CREATE TABLE threads(
 id text primary key,tenant text not null,awb text not null, secret text not null,
 brand text not null,reason text not null,language text not null,status text not null default 'waiting',
 outcome text, pending text, reminder_sent boolean not null default false,
 created timestamptz not null default now(), updated timestamptz not null default now(), resolved timestamptz,
 UNIQUE(tenant,awb))""",
        """CREATE TABLE timeline_events(id bigserial primary key, conversation_id text references threads not null,
 event text not null, body text, at timestamptz not null default clock_timestamp())""",
        "CREATE INDEX timeline_thread ON timeline_events(conversation_id,id)",
        """CREATE FUNCTION immutable_event() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'immutable timeline'; END $$""",
        "CREATE TRIGGER immutable BEFORE UPDATE OR DELETE OR TRUNCATE ON timeline_events FOR EACH STATEMENT EXECUTE FUNCTION immutable_event()",
        """CREATE TABLE tms_write_ledger(tenant text, idempotency_key text,conversation_id text references threads not null,
 action text not null,payload text not null,state text not null,attempts int not null default 0,updated timestamptz default now(),primary key(tenant,idempotency_key))""",
        "CREATE TABLE quotas(tenant text primary key, hits double precision[] not null default '{}')",
    ]:
        op.execute(sql)


def downgrade() -> None:
    op.execute("DROP TABLE timeline_events,tms_write_ledger,threads,quotas")
    op.execute("DROP FUNCTION immutable_event()")
