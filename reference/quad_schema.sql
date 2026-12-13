-- Attedra 0.2.0 native storage contract for a NEW schema only.
-- This is the physical identity and source-format layer. The triple Session
-- must never be pointed at these tables. A native writer must also validate
-- referenced quads, option roles, controls, lifecycle and transitions.
CREATE TABLE items (
    id text PRIMARY KEY,
    kind text NOT NULL,
    label text,
    definition jsonb NOT NULL DEFAULT '{}'::jsonb,
    origin_format text NOT NULL CHECK (origin_format IN ('0.1.0','0.2.0')),
    CHECK (jsonb_typeof(definition) = 'object')
);

CREATE TABLE connections (
    from_id text NOT NULL REFERENCES items (id),
    to_id text NOT NULL REFERENCES items (id),
    properties jsonb NOT NULL,
    origin_format text NOT NULL CHECK (origin_format IN ('0.1.0','0.2.0')),
    PRIMARY KEY (from_id, to_id),
    CHECK (jsonb_typeof(properties) = 'object')
);

CREATE TABLE assertions (
    item_id text NOT NULL REFERENCES items (id),
    context_id text NOT NULL REFERENCES items (id),
    source_id text NOT NULL REFERENCES items (id),
    option_id text REFERENCES items (id),
    origin_format text NOT NULL CHECK (origin_format IN ('0.1.0','0.2.0')),
    "values" jsonb NOT NULL,
    recorded_at timestamptz,
    recorded_by text,
    UNIQUE NULLS NOT DISTINCT (item_id, context_id, source_id, option_id),
    CHECK (origin_format <> '0.1.0' OR option_id IS NULL),
    -- A removal is a JSON null. SQL NULL is never a submitted value.
    CHECK (jsonb_typeof("values") = 'object'
        OR (origin_format = '0.2.0' AND jsonb_typeof("values") = 'null'))
);

CREATE INDEX assertions_option_subject_idx ON assertions (option_id, item_id, source_id);
CREATE INDEX assertions_context_idx ON assertions (context_id);
CREATE INDEX assertions_source_idx ON assertions (source_id);
CREATE INDEX connections_to_idx ON connections (to_id);
CREATE INDEX assertions_values_gin ON assertions USING gin ("values" jsonb_path_ops);

