ALTER TABLE payments
ADD COLUMN IF NOT EXISTS created_at timestamptz;

ALTER TABLE payments
ADD COLUMN IF NOT EXISTS updated_at timestamptz;

ALTER TABLE payments
ALTER COLUMN created_at SET DEFAULT now();

ALTER TABLE payments
ALTER COLUMN updated_at SET DEFAULT now();

UPDATE payments AS p
SET
    created_at = b.created_at,
    updated_at = b.created_at
FROM bookings AS b
WHERE p.booking_ref = b.reference
AND p.created_at IS NULL;

CREATE INDEX IF NOT EXISTS idx_payments_account_created
ON payments (
    account_id,
    created_at DESC NULLS LAST,
    id DESC
);

CREATE INDEX IF NOT EXISTS idx_bookings_account_created
ON bookings (
    account_id,
    created_at DESC
);

CREATE OR REPLACE FUNCTION update_payment_timestamp()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at = now();

    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_payment_timestamp
ON payments;

CREATE TRIGGER trg_payment_timestamp
BEFORE UPDATE ON payments
FOR EACH ROW
EXECUTE FUNCTION update_payment_timestamp();