CREATE TABLE conversations (
    id text PRIMARY KEY,
    revision bigint NOT NULL DEFAULT 0 CHECK (revision >= 0),
    status text NOT NULL DEFAULT 'pending',
    owner text,
    due_at timestamptz,
    stopped_at timestamptz
);

CREATE TABLE events (
    event_id text PRIMARY KEY,
    conversation_id text NOT NULL REFERENCES conversations(id),
    sequence bigint NOT NULL CHECK (sequence > 0),
    text text NOT NULL,
    received_at timestamptz NOT NULL DEFAULT now(),
    state text NOT NULL DEFAULT 'queued',
    lease_until timestamptz,
    claim_token uuid,
    language text,
    extractor_mode text,
    failure_reason text,
    receipt jsonb NOT NULL,
    UNIQUE (conversation_id, sequence)
);

CREATE TABLE facts (
    event_id text NOT NULL REFERENCES events(event_id),
    field text NOT NULL,
    value jsonb NOT NULL,
    evidence text NOT NULL,
    revision bigint NOT NULL,
    PRIMARY KEY (event_id, field)
);

CREATE TABLE messages (
    dedupe_key text PRIMARY KEY,
    conversation_id text NOT NULL REFERENCES conversations(id),
    kind text NOT NULL,
    body text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
