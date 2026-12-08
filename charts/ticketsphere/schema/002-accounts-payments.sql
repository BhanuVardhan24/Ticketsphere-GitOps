ALTER TABLE events ADD COLUMN service_date date;

UPDATE events
SET service_date = DATE '2026-12-12';

ALTER TABLE events ALTER COLUMN service_date SET NOT NULL;

INSERT INTO events (category, title, venue, departure, price_inr, service_date)
VALUES
    ('Movie', 'The Last Monsoon', 'Banjara Hills · Screen 1', '4:15 PM', 220, '2026-12-12'),
    ('Movie', 'Orbit Nine', 'Madhapur · IMAX', '9:45 PM', 350, '2026-12-12'),
    ('Bus', 'Bengaluru Nightliner', 'Hyderabad → Bengaluru', '8:30 PM', 1100, '2026-12-12'),
    ('Bus', 'Vijayawada Express', 'Hyderabad → Vijayawada', '7:00 AM', 540, '2026-12-12'),
    ('Train', 'Godavari Express', 'Secunderabad → Visakhapatnam', '5:20 PM', 820, '2026-12-12'),
    ('Train', 'Charminar Express', 'Hyderabad → Chennai', '6:00 PM', 890, '2026-12-12');

INSERT INTO seats (event_id, seat_no)
SELECT events.id, n
FROM events CROSS JOIN generate_series(1, 24) AS n
ON CONFLICT DO NOTHING;

CREATE TABLE accounts (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email text UNIQUE NOT NULL,
    display_name text NOT NULL,
    password_hash text NOT NULL
);

CREATE TABLE sessions (
    token_hash text PRIMARY KEY,
    account_id bigint NOT NULL REFERENCES accounts(id),
    expires_at timestamptz NOT NULL
);

ALTER TABLE bookings ADD COLUMN account_id bigint REFERENCES accounts(id);

CREATE TABLE payments (
    id uuid PRIMARY KEY,
    account_id bigint NOT NULL REFERENCES accounts(id),
    event_id integer NOT NULL,
    seat_no integer NOT NULL,
    scenario text NOT NULL CHECK (scenario IN ('success', 'failed', 'retry_success')),
    status text NOT NULL CHECK (status IN ('pending', 'failed', 'succeeded', 'seat_taken')),
    attempts integer NOT NULL DEFAULT 0,
    booking_ref uuid UNIQUE REFERENCES bookings(reference),
    FOREIGN KEY (event_id, seat_no) REFERENCES seats(event_id, seat_no)
);