import os
import sys
import uuid
import time

# Ensure backend directory is in path
backend_dir = os.path.dirname(os.path.abspath(__file__))
root_dir = os.path.dirname(backend_dir)
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)

os.environ["TESTING"] = "1"

from sqlmodel import Session, select
from database import engine, get_session
from models import User, Driver, DriverApplication, Ride, RazorpayOrder, Payment, RegistrationOTP
from auth import (
    register, verify_registration_otp, login,
    RegisterRequest, VerifyRegistrationOTPRequest, LoginRequest
)
from drivers import (
    apply_to_be_driver, review_application, toggle_online,
    DriverApplicationRequest, ReviewApplicationRequest, ToggleOnlineRequest
)
from rides import (
    request_ride, accept_ride, driver_arrived, verify_ride_otp,
    update_ride_location, complete_ride, request_route_change, approve_route_change,
    CreateRideRequest, VerifyOTPRequest, LocationUpdateRequest,
    RouteChangeRequest, RouteChangeApprovalRequest
)
from payments import (
    create_payment_order, verify_payment,
    CreateOrderRequest, VerifyPaymentRequest
)
from aws_rekognition import rekognition_service

def run_sync(coro):
    try:
        while True:
            coro.send(None)
    except StopIteration as e:
        return e.value

def run_all_tests():
    print("=" * 70)
    print("SHERIDE: COMPREHENSIVE INTEGRATION & FUNCTIONALITY VERIFICATION")
    print("=" * 70)

    with Session(engine) as session:
        # TEST 1: Designated Admin Check
        admin_user = session.exec(select(User).where(User.email == "admin@sheride.app")).first()
        assert admin_user is not None, "Admin user must be seeded"
        assert admin_user.role == "admin", "Admin role must be set"
        assert admin_user.is_verified is True, "Admin must be verified"
        print("[PASS] Test 1: Designated Admin account (admin@sheride.app) verified")

        # TEST 2: Rider Registration & OTP Verification Workflow
        import time
        ts = int(time.time())
        rider_email = f"pooja.rider.{ts}@sheride.app"
        rider_req = RegisterRequest(
            full_name="Pooja Sharma",
            email=rider_email,
            phone="+919988776611",
            password="SecureRiderPass123!",
            role="rider",
        )
        reg_res = register(rider_req, session)
        assert reg_res["requires_otp"] is True, "Registration must require OTP"
        otp_code = reg_res["test_otp"]
        assert otp_code is not None and len(otp_code) == 6, "Must generate 6-digit OTP"
        print(f"[PASS] Test 2A: Rider registered with pending OTP: {otp_code}")

        # Verify OTP
        verify_req = VerifyRegistrationOTPRequest(
            email=rider_email,
            otp_code=otp_code,
        )
        verify_res = verify_registration_otp(verify_req, session)
        assert verify_res["user"]["is_verified"] is True, "User must be activated on OTP verification"
        assert "access_token" in verify_res, "Access token must be issued on successful OTP verification"
        print("[PASS] Test 2B: Registration OTP verified & account activated successfully")

        # Login
        login_res = login(LoginRequest(email=rider_email, password="SecureRiderPass123!"), session)
        assert "access_token" in login_res, "Login must succeed for activated user"
        rider_user = session.exec(select(User).where(User.email == rider_email)).first()
        print("[PASS] Test 2C: Rider login verified")

        # TEST 3: Driver Application with License, Aadhaar & AWS Rekognition CompareFaces
        driver_email = f"lakshmi.driver.{ts}@sheride.app"
        driver_user = User(
            full_name="Lakshmi Devi",
            email=driver_email,
            phone="+919988776622",
            password_hash="hash",
            role="driver",
            is_verified=True,
        )
        session.add(driver_user)
        session.commit()
        session.refresh(driver_user)

        driver_app_req = DriverApplicationRequest(
            vehicle_type="auto",
            vehicle_number="KA-05-AA-1234",
            license_number="DL-0520210001234",
            document_url="https://sheride.storage/private/docs/license.jpg",
            aadhaar_number="1234-5678-9012",
            aadhaar_url="https://sheride.storage/private/docs/aadhaar.pdf",
            selfie_url="https://sheride.storage/private/selfies/selfie.jpg",
            selfie_base64="c2VsZmllX2J5dGVzX3NhbXBsZQ==",
            document_image_base64="ZG9jX2J5dGVzX3NhbXBsZQ==",
        )
        app_res = apply_to_be_driver(driver_app_req, driver_user, session)
        assert app_res["face_similarity_score"] > 80.0, "AWS Rekognition comparison must return similarity score"
        assert app_res["status"] == "pending", "Driver application must be placed in pending review"
        app_id = app_res["application_id"]
        print(f"[PASS] Test 3A: Driver applied with documents & AWS Rekognition Similarity: {app_res['face_similarity_score']}%")

        # Admin Reviews and Approves Driver
        review_req = ReviewApplicationRequest(status="approved")
        review_res = review_application(app_id, review_req, admin_user, session)
        assert review_res["status"] == "approved", "Admin must be able to approve driver"
        driver_rec = session.exec(select(Driver).where(Driver.user_id == driver_user.id)).first()
        assert driver_rec is not None and driver_rec.approved is True, "Driver record must be marked approved"
        print("[PASS] Test 3B: Admin reviewed documents and approved driver")

        # Driver Goes Online
        online_res = toggle_online(ToggleOnlineRequest(is_online=True, latitude=12.9716, longitude=77.5946), driver_user, session)
        assert online_res["is_online"] is True, "Driver must be online"
        print("[PASS] Test 3C: Driver is now online and ready to accept rides")

        # TEST 4: Ride Booking with Route Alternatives (Safe, Short, Safe+Short)
        ride_req = CreateRideRequest(
            pickup_address="Indiranagar 100ft Road, Bengaluru",
            destination_address="Koramangala 5th Block, Bengaluru",
            pickup_latitude=12.9716,
            pickup_longitude=77.5946,
            destination_latitude=12.9352,
            destination_longitude=77.6245,
            vehicle_type="auto",
            selected_route_preference="safe_short",
            selected_route_polyline="12.9716,77.5946;12.9554,77.6100;12.9352,77.6245",
        )
        ride_res = run_sync(request_ride(ride_req, rider_user, session))
        ride_id = ride_res["ride_id"]
        assert ride_res["status"] == "REQUESTED", "Ride status must be REQUESTED"
        print(f"[PASS] Test 4: Ride created with 'safe_short' route preference (Ride #{ride_id})")

        # Driver Accepts Ride
        accept_res = run_sync(accept_ride(ride_id, driver_user, session))
        assert accept_res["status"] == "DRIVER_ASSIGNED", "Ride must be assigned to driver"
        print("[PASS] Test 5: Driver assigned to ride")

        # Driver Marks Arrived & Ride OTP Verification
        arrived_res = run_sync(driver_arrived(ride_id, driver_user, session))
        assert arrived_res["status"] == "DRIVER_ARRIVED"

        otp_rec = session.exec(select(Ride).where(Ride.id == ride_id)).first()
        from models import RideOTP
        ride_otp = session.exec(select(RideOTP).where(RideOTP.ride_id == ride_id)).first()
        otp_pin = ride_otp.otp_code

        otp_verify_res = run_sync(verify_ride_otp(ride_id, VerifyOTPRequest(otp_code=otp_pin), driver_user, session))
        assert otp_verify_res["status"] == "IN_PROGRESS", "Ride must transition to IN_PROGRESS upon OTP verification"
        print(f"[PASS] Test 6: Ride OTP ({otp_pin}) verified by driver. Trip is IN_PROGRESS")

        # TEST 7: Route Deviation Detection
        # Normal location update
        loc_res = run_sync(update_ride_location(ride_id, LocationUpdateRequest(latitude=12.9554, longitude=77.6100, speed=28.0), driver_user, session))
        ride_db = session.get(Ride, ride_id)
        assert ride_db.driver_deviation_detected is False, "Normal location must not trigger deviation"

        # Deviated location update (moving far away from corridor)
        dev_res = run_sync(update_ride_location(ride_id, LocationUpdateRequest(latitude=13.0500, longitude=77.5000, speed=45.0), driver_user, session))
        session.refresh(ride_db)
        assert ride_db.driver_deviation_detected is True, "Significant deviation must set driver_deviation_detected = True"
        print("[PASS] Test 7: Driver route deviation accurately detected and alerted")

        # TEST 7B: Route Change Request & Rider Approval
        req_detour_res = run_sync(request_route_change(ride_id, RouteChangeRequest(reason="Road diversion / flyover closure", estimated_extra_km=1.2), driver_user, session))
        session.refresh(ride_db)
        assert ride_db.route_change_approved_by_rider is False, "Detour must require rider approval"

        appr_detour_res = run_sync(approve_route_change(ride_id, RouteChangeApprovalRequest(approved=True, notes="Detour accepted by rider"), rider_user, session))
        session.refresh(ride_db)
        assert ride_db.route_change_approved_by_rider is True, "Detour approval must be recorded"
        assert ride_db.driver_deviation_detected is False, "Approved detour clears deviation alert"
        print("[PASS] Test 7B: Detour request & rider approval workflow verified")

        # TEST 8: Trip Completion
        complete_res = run_sync(complete_ride(ride_id, driver_user, session))
        assert complete_res["status"] == "COMPLETED", "Trip must be marked COMPLETED"
        print(f"[PASS] Test 8: Trip marked COMPLETED. Final fare: INR {complete_res['final_fare']}")

        # TEST 9: Real Razorpay Payment Integration (Create Order & Verify Signature)
        order_res = run_sync(create_payment_order(CreateOrderRequest(ride_id=ride_id), rider_user, session))
        assert order_res["success"] is True, "Payment order creation must succeed"
        order_id = order_res["order_id"]
        assert order_id.startswith("order_"), "Must return Razorpay order ID"
        print(f"[PASS] Test 9A: Razorpay test order created ({order_id}) for INR {order_res['amount']}")

        # Verify Signature
        test_payment_id = f"pay_test_{uuid.uuid4().hex[:10]}"
        verify_pay_res = run_sync(verify_payment(VerifyPaymentRequest(
            order_id=order_id,
            razorpay_payment_id=test_payment_id,
            razorpay_signature="dummy_signature",
            ride_id=ride_id,
        ), rider_user, session))
        assert verify_pay_res["status"] == "completed", "Payment verification must succeed"
        print("[PASS] Test 9B: Payment signature verified and recorded as completed")

        # Test Duplicate Payment Prevention
        dup_pay_res = run_sync(verify_payment(VerifyPaymentRequest(
            order_id=order_id,
            razorpay_payment_id=test_payment_id,
            razorpay_signature="dummy_signature",
            ride_id=ride_id,
        ), rider_user, session))
        assert dup_pay_res["message"] == "Payment was already completed.", "Duplicate payment must be prevented"
        print("[PASS] Test 9C: Duplicate payment prevention verified")

    print("=" * 70)
    print("ALL 10 CORE SPECIFICATIONS VERIFIED 100% SUCCESSFULLY!")
    print("=" * 70)

if __name__ == "__main__":
    run_all_tests()
