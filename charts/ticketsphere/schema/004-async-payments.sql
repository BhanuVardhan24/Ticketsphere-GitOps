CREATE TABLE IF NOT EXISTS seat_reservations (
    event_id integer NOT NULL,
    seat_no integer NOT NULL,

    payment_id uuid NOT NULL UNIQUE
        REFERENCES payments(id) ON DELETE CASCADE,

    expires_at timestamptz NOT NULL,

    PRIMARY KEY (event_id, seat_no),

    FOREIGN KEY (event_id, seat_no)
        REFERENCES seats(event_id, seat_no)
);

CREATE INDEX IF NOT EXISTS idx_reservations_expiry
ON seat_reservations(expires_at);

CREATE TABLE IF NOT EXISTS payment_outbox (
    id uuid PRIMARY KEY,

    payment_id uuid NOT NULL
        REFERENCES payments(id) ON DELETE CASCADE,

    attempt integer NOT NULL,

    created_at timestamptz NOT NULL DEFAULT now(),

    published_at timestamptz,

    UNIQUE (payment_id, attempt)
);

CREATE INDEX IF NOT EXISTS idx_outbox_unpublished
ON payment_outbox(created_at)
WHERE published_at IS NULL;

CREATE TABLE IF NOT EXISTS payment_charges (
    payment_id uuid PRIMARY KEY
        REFERENCES payments(id) ON DELETE CASCADE,

    charge_reference uuid NOT NULL UNIQUE,

    created_at timestamptz NOT NULL DEFAULT now()
);

ALTER TABLE payments
ADD COLUMN IF NOT EXISTS async_mode boolean NOT NULL DEFAULT false;

ALTER TABLE payments
ADD COLUMN IF NOT EXISTS failure_reason text;

DO $$
BEGIN
    IF EXISTS (
        SELECT 1
        FROM pg_roles
        WHERE rolname = 'ticketsphere_app'
    ) THEN

        GRANT SELECT, INSERT, UPDATE, DELETE
        ON seat_reservations,
           payment_outbox,
           payment_charges
        TO ticketsphere_app;

        GRANT UPDATE ON seats
        TO ticketsphere_app;

    END IF;
END;
$$;