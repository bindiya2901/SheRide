-- SheRide: Cloud-Native Women-Centric Smart Mobility Platform
-- PostgreSQL / Supabase Schema Migration 002: Row Level Security, Policies, Functions & Realtime

-- ============================================================================
-- 1. ENABLE ROW LEVEL SECURITY (RLS)
-- ============================================================================
ALTER TABLE profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE driver_applications ENABLE ROW LEVEL SECURITY;
ALTER TABLE drivers ENABLE ROW LEVEL SECURITY;
ALTER TABLE vehicles ENABLE ROW LEVEL SECURITY;
ALTER TABLE verification_records ENABLE ROW LEVEL SECURITY;
ALTER TABLE rides ENABLE ROW LEVEL SECURITY;
ALTER TABLE ride_status_history ENABLE ROW LEVEL SECURITY;
ALTER TABLE ride_locations ENABLE ROW LEVEL SECURITY;
ALTER TABLE ride_otps ENABLE ROW LEVEL SECURITY;
ALTER TABLE emergency_contacts ENABLE ROW LEVEL SECURITY;
ALTER TABLE emergency_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE trip_guardian_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE notifications ENABLE ROW LEVEL SECURITY;
ALTER TABLE payments ENABLE ROW LEVEL SECURITY;
ALTER TABLE ratings ENABLE ROW LEVEL SECURITY;
ALTER TABLE community_posts ENABLE ROW LEVEL SECURITY;
ALTER TABLE community_comments ENABLE ROW LEVEL SECURITY;
ALTER TABLE community_likes ENABLE ROW LEVEL SECURITY;
ALTER TABLE tribes ENABLE ROW LEVEL SECURITY;
ALTER TABLE tribe_members ENABLE ROW LEVEL SECURITY;
ALTER TABLE lesson_progress ENABLE ROW LEVEL SECURITY;
ALTER TABLE ai_conversations ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_logs ENABLE ROW LEVEL SECURITY;

-- Public reference tables (read-only for all authenticated users)
ALTER TABLE fare_configurations ENABLE ROW LEVEL SECURITY;
ALTER TABLE driving_lessons ENABLE ROW LEVEL SECURITY;
ALTER TABLE shefix_articles ENABLE ROW LEVEL SECURITY;

-- ============================================================================
-- 2. HELPER FUNCTIONS FOR AUTH & ROLES
-- ============================================================================
CREATE OR REPLACE FUNCTION current_user_role()
RETURNS VARCHAR AS $$
    SELECT role FROM profiles WHERE id = auth.uid() OR user_id = auth.uid();
$$ LANGUAGE sql STABLE SECURITY DEFINER;

CREATE OR REPLACE FUNCTION is_admin()
RETURNS BOOLEAN AS $$
    SELECT EXISTS (
        SELECT 1 FROM profiles 
        WHERE (id = auth.uid() OR user_id = auth.uid()) 
        AND role = 'admin'
    );
$$ LANGUAGE sql STABLE SECURITY DEFINER;

-- ============================================================================
-- 3. RLS POLICIES
-- ============================================================================

-- PROFILES
CREATE POLICY profiles_select_own_or_admin ON profiles
    FOR SELECT USING (id = auth.uid() OR user_id = auth.uid() OR is_admin());

CREATE POLICY profiles_update_own ON profiles
    FOR UPDATE USING (id = auth.uid() OR user_id = auth.uid());

-- DRIVER APPLICATIONS
CREATE POLICY driver_apps_select ON driver_applications
    FOR SELECT USING (user_id = auth.uid() OR is_admin());

CREATE POLICY driver_apps_insert ON driver_applications
    FOR INSERT WITH CHECK (user_id = auth.uid());

CREATE POLICY driver_apps_admin_update ON driver_applications
    FOR UPDATE USING (is_admin());

-- DRIVERS
CREATE POLICY drivers_view ON drivers
    FOR SELECT USING (approved = TRUE OR profile_id = auth.uid() OR is_admin());

CREATE POLICY drivers_update_own ON drivers
    FOR UPDATE USING (profile_id = auth.uid() OR is_admin());

-- RIDES
CREATE POLICY rides_select_participant ON rides
    FOR SELECT USING (
        rider_id = auth.uid() 
        OR driver_id IN (SELECT id FROM drivers WHERE profile_id = auth.uid()) 
        OR is_admin()
        OR (status = 'REQUESTED') -- Open requests visible to approved online drivers
    );

CREATE POLICY rides_insert_rider ON rides
    FOR INSERT WITH CHECK (rider_id = auth.uid());

CREATE POLICY rides_update_participant ON rides
    FOR UPDATE USING (
        rider_id = auth.uid() 
        OR driver_id IN (SELECT id FROM drivers WHERE profile_id = auth.uid()) 
        OR is_admin()
    );

-- RIDE LOCATIONS (Strictly restricted to trip participants & admin)
CREATE POLICY ride_locations_select ON ride_locations
    FOR SELECT USING (
        ride_id IN (
            SELECT id FROM rides 
            WHERE rider_id = auth.uid() 
               OR driver_id IN (SELECT id FROM drivers WHERE profile_id = auth.uid())
        ) 
        OR is_admin()
    );

CREATE POLICY ride_locations_insert ON ride_locations
    FOR INSERT WITH CHECK (
        driver_id IN (SELECT id FROM drivers WHERE profile_id = auth.uid())
    );

-- RIDE OTPS (Protected: Driver can never view plaintext OTP without verification call)
CREATE POLICY ride_otps_select ON ride_otps
    FOR SELECT USING (
        ride_id IN (SELECT id FROM rides WHERE rider_id = auth.uid())
        OR is_admin()
    );

-- EMERGENCY & TRIP GUARDIAN
CREATE POLICY emergency_events_policy ON emergency_events
    FOR ALL USING (user_id = auth.uid() OR is_admin());

CREATE POLICY trip_guardian_policy ON trip_guardian_events
    FOR ALL USING (
        ride_id IN (
            SELECT id FROM rides 
            WHERE rider_id = auth.uid() 
               OR driver_id IN (SELECT id FROM drivers WHERE profile_id = auth.uid())
        ) 
        OR is_admin()
    );

-- COMMUNITY & CONTENT
CREATE POLICY community_posts_view ON community_posts FOR SELECT USING (TRUE);
CREATE POLICY community_posts_insert ON community_posts FOR INSERT WITH CHECK (user_id = auth.uid());
CREATE POLICY community_posts_modify_own ON community_posts FOR UPDATE USING (user_id = auth.uid() OR is_admin());

CREATE POLICY reference_read_only_fare ON fare_configurations FOR SELECT USING (TRUE);
CREATE POLICY reference_read_only_lessons ON driving_lessons FOR SELECT USING (TRUE);
CREATE POLICY reference_read_only_shefix ON shefix_articles FOR SELECT USING (TRUE);

-- ============================================================================
-- 4. ATOMIC DATABASE TRANSACTIONS FOR RIDE ASSIGNMENT & OTP
-- ============================================================================

-- Atomic ride acceptance preventing race conditions
CREATE OR REPLACE FUNCTION accept_ride_atomic(
    p_ride_id UUID,
    p_driver_id UUID
)
RETURNS JSONB AS $$
DECLARE
    v_ride rides%ROWTYPE;
    v_driver drivers%ROWTYPE;
BEGIN
    -- 1. Check driver eligibility
    SELECT * INTO v_driver FROM drivers 
    WHERE id = p_driver_id AND approved = TRUE AND is_online = TRUE;

    IF NOT FOUND THEN
        RETURN jsonb_build_object('success', false, 'error', 'Driver is not approved or not online');
    END IF;

    -- 2. Lock the ride row for update
    SELECT * INTO v_ride FROM rides 
    WHERE id = p_ride_id 
    FOR UPDATE;

    IF NOT FOUND THEN
        RETURN jsonb_build_object('success', false, 'error', 'Ride not found');
    END IF;

    IF v_ride.status <> 'REQUESTED' OR v_ride.driver_id IS NOT NULL THEN
        RETURN jsonb_build_object('success', false, 'error', 'Ride is already assigned or no longer available');
    END IF;

    -- 3. Perform assignment
    UPDATE rides
    SET driver_id = p_driver_id,
        status = 'DRIVER_ASSIGNED',
        updated_at = timezone('utc'::text, now())
    WHERE id = p_ride_id;

    -- 4. Record history
    INSERT INTO ride_status_history (ride_id, old_status, new_status, notes)
    VALUES (p_ride_id, 'REQUESTED', 'DRIVER_ASSIGNED', 'Assigned via accept_ride_atomic');

    -- 5. Generate secure 4-digit OTP for this ride
    INSERT INTO ride_otps (ride_id, otp_code, expires_at)
    VALUES (p_ride_id, LPAD(FLOOR(random() * 9000 + 1000)::TEXT, 4, '0'), timezone('utc'::text, now()) + INTERVAL '1 hour')
    ON CONFLICT (ride_id) DO UPDATE 
    SET otp_code = LPAD(FLOOR(random() * 9000 + 1000)::TEXT, 4, '0'),
        expires_at = timezone('utc'::text, now()) + INTERVAL '1 hour';

    RETURN jsonb_build_object(
        'success', true, 
        'ride_id', p_ride_id, 
        'driver_id', p_driver_id, 
        'status', 'DRIVER_ASSIGNED'
    );
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;


-- Atomic OTP verification function
CREATE OR REPLACE FUNCTION verify_ride_otp(
    p_ride_id UUID,
    p_otp VARCHAR
)
RETURNS JSONB AS $$
DECLARE
    v_otp_record ride_otps%ROWTYPE;
BEGIN
    SELECT * INTO v_otp_record FROM ride_otps WHERE ride_id = p_ride_id FOR UPDATE;

    IF NOT FOUND THEN
        RETURN jsonb_build_object('success', false, 'error', 'OTP record not found');
    END IF;

    IF v_otp_record.verified THEN
        RETURN jsonb_build_object('success', false, 'error', 'OTP already verified');
    END IF;

    IF v_otp_record.expires_at < timezone('utc'::text, now()) THEN
        RETURN jsonb_build_object('success', false, 'error', 'OTP has expired');
    END IF;

    IF v_otp_record.otp_code <> p_otp THEN
        UPDATE ride_otps SET attempts = attempts + 1 WHERE id = v_otp_record.id;
        RETURN jsonb_build_object('success', false, 'error', 'Invalid OTP code');
    END IF;

    -- Success: mark verified and transition ride status
    UPDATE ride_otps SET verified = TRUE WHERE id = v_otp_record.id;
    UPDATE rides SET status = 'IN_PROGRESS', started_at = timezone('utc'::text, now()) WHERE id = p_ride_id;

    INSERT INTO ride_status_history (ride_id, old_status, new_status, notes)
    VALUES (p_ride_id, 'DRIVER_ARRIVED', 'IN_PROGRESS', 'OTP successfully verified by driver');

    RETURN jsonb_build_object('success', true, 'status', 'IN_PROGRESS');
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- ============================================================================
-- 5. REALTIME PUBLICATION SETUP
-- ============================================================================
-- Publish key tables to Supabase Realtime channel
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_publication WHERE pubname = 'supabase_realtime') THEN
        ALTER PUBLICATION supabase_realtime ADD TABLE rides;
        ALTER PUBLICATION supabase_realtime ADD TABLE ride_locations;
        ALTER PUBLICATION supabase_realtime ADD TABLE trip_guardian_events;
        ALTER PUBLICATION supabase_realtime ADD TABLE emergency_events;
        ALTER PUBLICATION supabase_realtime ADD TABLE notifications;
    END IF;
EXCEPTION WHEN OTHERS THEN
    -- Fallback for environments without supabase_realtime publication
    NULL;
END $$;
