CREATE TABLE audit (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    conversation_id text NOT NULL REFERENCES conversations(id),
    agent text NOT NULL,
    reason text NOT NULL,
    revision bigint NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE slots (
    id text PRIMARY KEY DEFAULT gen_random_uuid()::text,
    unit_id text NOT NULL,
    starts_at timestamptz NOT NULL,
    address text NOT NULL,
    visit_type text NOT NULL,
    UNIQUE (unit_id, starts_at)
);

CREATE TABLE offers (
    id text PRIMARY KEY DEFAULT gen_random_uuid()::text,
    conversation_id text NOT NULL REFERENCES conversations(id),
    revision bigint NOT NULL,
    agent text NOT NULL,
    unit_id text NOT NULL,
    UNIQUE (conversation_id, revision),
    UNIQUE (conversation_id, id)
);

CREATE TABLE offer_slots (
    offer_id text NOT NULL REFERENCES offers(id),
    slot_id text NOT NULL REFERENCES slots(id),
    PRIMARY KEY (offer_id, slot_id)
);

CREATE TABLE bookings (
    id text PRIMARY KEY DEFAULT gen_random_uuid()::text,
    event_id text NOT NULL UNIQUE,
    conversation_id text NOT NULL UNIQUE REFERENCES conversations(id),
    offer_id text NOT NULL,
    slot_id text NOT NULL UNIQUE,
    created_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (offer_id, slot_id) REFERENCES offer_slots(offer_id, slot_id),
    FOREIGN KEY (conversation_id, offer_id) REFERENCES offers(conversation_id, id)
);

-- Each model apartment has its own gallery room. Always use local wall time.
CREATE FUNCTION seed_viewing_slots() RETURNS void LANGUAGE sql AS $$
    WITH calendar AS (
        SELECT (now() AT TIME ZONE 'Africa/Cairo')::date AS today
    )
    INSERT INTO slots (unit_id, starts_at, address, visit_type)
    SELECT unit, ((today + offset_days) + local_time) AT TIME ZONE 'Africa/Cairo',
           'Demo Gallery, Fifth Settlement, Room ' || unit, 'Model apartment viewing'
    FROM calendar
    CROSS JOIN generate_series(1, 14) AS days(offset_days)
    CROSS JOIN (VALUES ('A'), ('B'), ('D'), ('E')) AS units(unit)
    CROSS JOIN (VALUES (time '11:00'), (time '14:00')) AS times(local_time)
    WHERE extract(isodow FROM today + offset_days) = 6
    ON CONFLICT (unit_id, starts_at) DO NOTHING;
$$;

SELECT seed_viewing_slots();
