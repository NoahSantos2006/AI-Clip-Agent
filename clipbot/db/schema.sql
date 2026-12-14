CREATE TABLE IF NOT EXISTS clips (
    id          BIGSERIAL PRIMARY KEY,
    source      TEXT NOT NULL,
    source_id   TEXT NOT NULL,
    streamer    TEXT,
    title       TEXT,
    url         TEXT NOT NULL,
    views       BIGINT,
    created_at  TIMESTAMPTZ,
    duration_s  FLOAT,
    fetched_at  TIMESTAMPTZ DEFAULT now(),
    raw         JSONB,
    UNIQUE(source, source_id)
)