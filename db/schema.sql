-- PostgreSQL: the facts that must be right (who, when, which technician).
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS customers (
    id           SERIAL PRIMARY KEY,
    name         TEXT NOT NULL,
    phone        TEXT NOT NULL UNIQUE,
    language     TEXT NOT NULL DEFAULT 'en' CHECK (language IN ('en', 'hi')),
    do_not_call  BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE IF NOT EXISTS technicians (
    id    SERIAL PRIMARY KEY,
    name  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS visits (
    id             SERIAL PRIMARY KEY,
    customer_id    INT  NOT NULL REFERENCES customers(id),
    technician_id  INT  REFERENCES technicians(id),
    visit_date     DATE NOT NULL,
    slot           TEXT NOT NULL CHECK (slot IN ('09-11', '11-13', '14-16', '16-18')),
    appliance      TEXT NOT NULL,
    problem        TEXT,
    landmark       TEXT,
    status         TEXT NOT NULL DEFAULT 'booked'
                   CHECK (status IN ('booked', 'confirmed', 'rescheduled', 'cancelled', 'needs_human'))
);

CREATE TABLE IF NOT EXISTS waiting_list (
    id               SERIAL PRIMARY KEY,
    customer_id      INT  NOT NULL REFERENCES customers(id),
    appliance        TEXT NOT NULL,
    preferred_slots  TEXT[] NOT NULL,
    priority         INT  NOT NULL DEFAULT 2,          -- 1 = most urgent
    joined_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    status           TEXT NOT NULL DEFAULT 'waiting'
                     CHECK (status IN ('waiting', 'offered', 'scheduled', 'declined', 'skipped'))
);

-- One row per call attempt, including no answer and wrong key.
CREATE TABLE IF NOT EXISTS call_responses (
    id           SERIAL PRIMARY KEY,
    visit_id     INT  NOT NULL REFERENCES visits(id),
    attempt      INT  NOT NULL,
    key_pressed  TEXT,                                 -- NULL when nobody answered
    outcome      TEXT NOT NULL
                 CHECK (outcome IN ('confirm', 'cancel', 'reschedule', 'wrong_key', 'no_answer', 'spoke')),
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (visit_id, attempt)
);

CREATE TABLE IF NOT EXISTS schedule (
    id             SERIAL PRIMARY KEY,
    visit_date     DATE NOT NULL,
    slot           TEXT NOT NULL CHECK (slot IN ('09-11', '11-13', '14-16', '16-18')),
    technician_id  INT  NOT NULL REFERENCES technicians(id),
    visit_id       INT  NOT NULL UNIQUE REFERENCES visits(id),   -- a visit has one place
    status         TEXT NOT NULL CHECK (status IN ('held', 'confirmed')),
    source         TEXT NOT NULL CHECK (source IN ('booking', 'waiting_list')),
    reason         TEXT NOT NULL,
    UNIQUE (technician_id, visit_date, slot)                     -- no double booking, ever
);

-- FAQ and price list chunks for retrieval (bge-m3 embeddings are 1024 wide).
CREATE TABLE IF NOT EXISTS kb_chunks (
    id         TEXT PRIMARY KEY,
    source     TEXT NOT NULL,
    content    TEXT NOT NULL,
    embedding  VECTOR(1024) NOT NULL
);
