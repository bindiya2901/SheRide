-- SheRide: Migration 003: Fix Payments Schema & Reconcile Edge Functions
-- Safe, idempotent schema update with backwards compatibility for both FastAPI and Supabase Edge Functions.

BEGIN;

-- 1. Add missing Edge Function and Razorpay columns
ALTER TABLE public.payments
    ADD COLUMN IF NOT EXISTS order_id TEXT,
    ADD COLUMN IF NOT EXISTS provider_order_id TEXT,
    ADD COLUMN IF NOT EXISTS razorpay_payment_id TEXT,
    ADD COLUMN IF NOT EXISTS provider_payment_id TEXT,
    ADD COLUMN IF NOT EXISTS provider VARCHAR(50) DEFAULT 'razorpay',
    ADD COLUMN IF NOT EXISTS provider_signature TEXT,
    ADD COLUMN IF NOT EXISTS rider_id UUID REFERENCES public.profiles(id) ON DELETE CASCADE,
    ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc'::text, now());

-- Reconcile rides.actual_fare queried by Edge Functions with rides.final_fare in 001
ALTER TABLE public.rides
    ADD COLUMN IF NOT EXISTS actual_fare NUMERIC(8, 2);

UPDATE public.rides
SET actual_fare = final_fare
WHERE actual_fare IS NULL AND final_fare IS NOT NULL;

-- 2. Drop NOT NULL constraint on transaction_ref (not available at order creation)
ALTER TABLE public.payments
    ALTER COLUMN transaction_ref DROP NOT NULL;

-- 3. Reconcile user_id and rider_id for existing rows
UPDATE public.payments
SET rider_id = user_id
WHERE rider_id IS NULL AND user_id IS NOT NULL;

UPDATE public.payments
SET user_id = rider_id
WHERE user_id IS NULL AND rider_id IS NOT NULL;

-- 4. Reconcile order_id and provider_order_id for existing rows
UPDATE public.payments
SET provider_order_id = order_id
WHERE provider_order_id IS NULL AND order_id IS NOT NULL;

UPDATE public.payments
SET order_id = provider_order_id
WHERE order_id IS NULL AND provider_order_id IS NOT NULL;

-- 5. Status constraint reconciliation (including 'created', 'processing', 'authorized')
ALTER TABLE public.payments
    DROP CONSTRAINT IF EXISTS payments_status_check;

ALTER TABLE public.payments
    ADD CONSTRAINT payments_status_check
    CHECK (
        status IN (
            'pending',
            'created',
            'processing',
            'authorized',
            'completed',
            'failed',
            'refunded'
        )
    );

-- 6. Synchronize aliased columns via trigger to prevent future desync between FastAPI and Edge Functions
CREATE OR REPLACE FUNCTION sync_payment_aliases()
RETURNS TRIGGER AS $$
BEGIN
    -- Synchronize user_id <-> rider_id
    IF NEW.user_id IS NOT NULL AND NEW.rider_id IS NULL THEN
        NEW.rider_id := NEW.user_id;
    ELSIF NEW.rider_id IS NOT NULL AND NEW.user_id IS NULL THEN
        NEW.user_id := NEW.rider_id;
    END IF;

    -- Synchronize order_id <-> provider_order_id
    IF NEW.order_id IS NOT NULL AND NEW.provider_order_id IS NULL THEN
        NEW.provider_order_id := NEW.order_id;
    ELSIF NEW.provider_order_id IS NOT NULL AND NEW.order_id IS NULL THEN
        NEW.order_id := NEW.provider_order_id;
    END IF;

    -- Synchronize razorpay_payment_id <-> provider_payment_id
    IF NEW.razorpay_payment_id IS NOT NULL AND NEW.provider_payment_id IS NULL THEN
        NEW.provider_payment_id := NEW.razorpay_payment_id;
    ELSIF NEW.provider_payment_id IS NOT NULL AND NEW.razorpay_payment_id IS NULL THEN
        NEW.razorpay_payment_id := NEW.provider_payment_id;
    END IF;

    NEW.updated_at := timezone('utc'::text, now());
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_sync_payment_aliases ON public.payments;
CREATE TRIGGER trg_sync_payment_aliases
    BEFORE INSERT OR UPDATE ON public.payments
    FOR EACH ROW
    EXECUTE FUNCTION sync_payment_aliases();

-- 7. Unique indexes to prevent duplicate payments & orders
CREATE UNIQUE INDEX IF NOT EXISTS payments_order_id_unique_idx
    ON public.payments (order_id)
    WHERE order_id IS NOT NULL;

CREATE UNIQUE INDEX IF NOT EXISTS payments_provider_order_id_unique_idx
    ON public.payments (provider_order_id)
    WHERE provider_order_id IS NOT NULL;

CREATE UNIQUE INDEX IF NOT EXISTS payments_razorpay_payment_id_unique_idx
    ON public.payments (razorpay_payment_id)
    WHERE razorpay_payment_id IS NOT NULL;

CREATE UNIQUE INDEX IF NOT EXISTS payments_provider_payment_id_unique_idx
    ON public.payments (provider_payment_id)
    WHERE provider_payment_id IS NOT NULL;

CREATE INDEX IF NOT EXISTS payments_ride_id_idx
    ON public.payments (ride_id);

CREATE INDEX IF NOT EXISTS payments_user_id_idx
    ON public.payments (user_id);

CREATE INDEX IF NOT EXISTS payments_rider_id_idx
    ON public.payments (rider_id);

-- 8. Row Level Security Policies for Payments (missing in 002 migration)
ALTER TABLE public.payments ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS payments_select_own ON public.payments;
CREATE POLICY payments_select_own ON public.payments
    FOR SELECT USING (
        user_id = auth.uid() 
        OR rider_id = auth.uid() 
        OR is_admin()
        OR ride_id IN (
            SELECT id FROM public.rides 
            WHERE rider_id = auth.uid() 
               OR driver_id IN (SELECT id FROM public.drivers WHERE profile_id = auth.uid())
        )
    );

DROP POLICY IF EXISTS payments_insert_own ON public.payments;
CREATE POLICY payments_insert_own ON public.payments
    FOR INSERT WITH CHECK (
        user_id = auth.uid() 
        OR rider_id = auth.uid()
        OR is_admin()
    );

DROP POLICY IF EXISTS payments_update_admin ON public.payments;
CREATE POLICY payments_update_admin ON public.payments
    FOR UPDATE USING (
        is_admin()
    );

COMMIT;
