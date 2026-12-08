CREATE TABLE events (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    category text NOT NULL CHECK (category IN ('Movie', 'Train', 'Bus')),
    title text NOT NULL,
    venue text NOT NULL,
    departure text NOT NULL,
    price_inr integer NOT NULL CHECK (price_inr > 0)
);

CREATE TABLE seats (
    event_id integer NOT NULL REFERENCES events(id),
    seat_no integer NOT NULL CHECK (seat_no > 0),
    PRIMARY KEY (event_id, seat_no)
);

CREATE TABLE bookings (
    reference uuid PRIMARY KEY,
    event_id integer NOT NULL,
    seat_no integer NOT NULL,
    passenger text NOT NULL CHECK (length(trim(passenger)) BETWEEN 1 AND 80),
    created_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (event_id, seat_no) REFERENCES seats(event_id, seat_no),
    UNIQUE (event_id, seat_no)
);

INSERT INTO events (category, title, venue, departure, price_inr) VALUES
    ('Movie', 'Midnight in Hyderabad', 'Jubilee Hills · Screen 2', '7:30 PM', 250),
    ('Train', 'Deccan Express', 'Secunderabad → Pune', '6:15 AM', 780),
    ('Bus', 'Coastal Sleeper', 'Hyderabad → Visakhapatnam', '9:00 PM', 950);

INSERT INTO seats (event_id, seat_no)
SELECT events.id, seat_no
FROM events CROSS JOIN generate_series(1, 24) AS seat_no;
