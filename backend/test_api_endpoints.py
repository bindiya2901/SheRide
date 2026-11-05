import sys
import os
sys.path.append(os.path.dirname(__file__))

import unittest
from fastapi.testclient import TestClient
from main import app

client = TestClient(app)

class TestSheRideBackend(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # 1. Admin Login
        login_res = client.post("/api/v1/auth/login", json={
            "email": "admin@sheride.app",
            "password": "AdminSecurePass!123"
        })
        assert login_res.status_code == 200, f"Admin login failed: {login_res.text}"
        cls.admin_token = login_res.json()["access_token"]
        cls.admin_headers = {"Authorization": f"Bearer {cls.admin_token}"}

    def test_01_rider_registration_and_login(self):
        import uuid
        unique_email = f"rider_{uuid.uuid4().hex[:6]}@sheride.app"
        reg_res = client.post("/api/v1/auth/register", json={
            "full_name": "Kavya Menon",
            "email": unique_email,
            "phone": "+919876543299",
            "password": "SecurePassword123!",
            "role": "rider",
            "emergency_contact_phone": "+919876543290"
        })
        self.assertEqual(reg_res.status_code, 201)
        data = reg_res.json()
        self.assertIn("access_token", data)
        self.assertEqual(data["user"]["role"], "rider")

        # Test Login
        login_res = client.post("/api/v1/auth/login", json={
            "email": unique_email,
            "password": "SecurePassword123!"
        })
        self.assertEqual(login_res.status_code, 200)

    def test_02_driver_application_and_admin_approval(self):
        import uuid
        d_email = f"driver_{uuid.uuid4().hex[:6]}@sheride.app"
        reg = client.post("/api/v1/auth/register", json={
            "full_name": "Meera Nair",
            "email": d_email,
            "phone": "+919876543298",
            "password": "DriverSecurePass123!",
            "role": "driver"
        })
        self.assertEqual(reg.status_code, 201)
        token = reg.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # Apply
        apply_res = client.post("/api/v1/drivers/apply", json={
            "vehicle_type": "auto",
            "vehicle_number": "KA-05-AB-9988",
            "license_number": "DL-1420110012345",
            "document_url": "https://storage.sheride.app/docs/dl_sample.pdf"
        }, headers=headers)
        self.assertEqual(apply_res.status_code, 200)
        app_id = apply_res.json()["application_id"]

        # Admin reviews and approves
        rev_res = client.post(f"/api/v1/drivers/applications/{app_id}/review", json={
            "status": "approved",
            "rejection_reason": None
        }, headers=self.admin_headers)
        self.assertEqual(rev_res.status_code, 200)
        self.assertEqual(rev_res.json()["status"], "approved")

        # Driver toggles online
        online_res = client.post("/api/v1/drivers/toggle-online", json={
            "is_online": True,
            "latitude": 12.9716,
            "longitude": 77.5946
        }, headers=headers)
        self.assertEqual(online_res.status_code, 200)
        self.assertTrue(online_res.json()["is_online"])

    def test_03_fare_calculation(self):
        res = client.post("/api/v1/rides/estimate-fare", json={
            "vehicle_type": "auto",
            "pickup_latitude": 12.9716,
            "pickup_longitude": 77.5946,
            "destination_latitude": 13.0100,
            "destination_longitude": 77.6200
        })
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertGreater(data["estimated_fare"], 30.0)
        self.assertGreater(data["estimated_distance_km"], 0.0)

    def test_04_atomic_ride_lifecycle_and_otp(self):
        # 1. Login existing demo rider and driver
        rider_login = client.post("/api/v1/auth/login", json={
            "email": "ananya.rider@sheride.app",
            "password": "RiderPass123!456"
        })
        r_headers = {"Authorization": f"Bearer {rider_login.json()['access_token']}"}

        driver_login = client.post("/api/v1/auth/login", json={
            "email": "priya.driver@sheride.app",
            "password": "DriverPass123!456"
        })
        d_headers = {"Authorization": f"Bearer {driver_login.json()['access_token']}"}

        # Ensure driver is online
        client.post("/api/v1/drivers/toggle-online", json={"is_online": True, "latitude": 12.9716, "longitude": 77.5946}, headers=d_headers)

        # 2. Create Ride Request
        req_res = client.post("/api/v1/rides/", json={
            "pickup_address": "Indiranagar 100ft Road, Bangalore",
            "destination_address": "Koramangala Sony World Signal, Bangalore",
            "pickup_latitude": 12.9716,
            "pickup_longitude": 77.5946,
            "destination_latitude": 12.9352,
            "destination_longitude": 77.6245,
            "vehicle_type": "auto"
        }, headers=r_headers)
        self.assertEqual(req_res.status_code, 201)
        ride_id = req_res.json()["ride_id"]

        # 3. Available rides check for driver
        avail = client.get("/api/v1/rides/available", headers=d_headers)
        self.assertEqual(avail.status_code, 200)
        self.assertTrue(any(r["ride_id"] == ride_id for r in avail.json()))

        # 4. Driver accepts ride
        accept_res = client.post(f"/api/v1/rides/{ride_id}/accept", headers=d_headers)
        self.assertEqual(accept_res.status_code, 200)
        self.assertEqual(accept_res.json()["status"], "DRIVER_ASSIGNED")

        # 5. Concurrency Race Condition Test: second driver cannot accept same ride
        second_accept = client.post(f"/api/v1/rides/{ride_id}/accept", headers=d_headers)
        self.assertEqual(second_accept.status_code, 409)

        # 6. Rider fetches ride details to inspect secure 4-digit OTP
        rider_view = client.get(f"/api/v1/rides/{ride_id}", headers=r_headers)
        self.assertEqual(rider_view.status_code, 200)
        otp = rider_view.json()["otp_code"]
        self.assertIsNotNone(otp)
        self.assertEqual(len(otp), 4)

        # 7. Driver marks arrival
        arrived_res = client.post(f"/api/v1/rides/{ride_id}/arrived", headers=d_headers)
        self.assertEqual(arrived_res.status_code, 200)
        self.assertEqual(arrived_res.json()["status"], "DRIVER_ARRIVED")

        # 8. Driver attempts invalid OTP -> 400
        bad_otp = client.post(f"/api/v1/rides/{ride_id}/verify-otp", json={"otp_code": "0000"}, headers=d_headers)
        self.assertEqual(bad_otp.status_code, 400)

        # 9. Driver submits correct OTP -> IN_PROGRESS
        good_otp = client.post(f"/api/v1/rides/{ride_id}/verify-otp", json={"otp_code": otp}, headers=d_headers)
        self.assertEqual(good_otp.status_code, 200)
        self.assertEqual(good_otp.json()["status"], "IN_PROGRESS")

        # 10. Driver posts location update
        loc_res = client.post(f"/api/v1/rides/{ride_id}/location", json={
            "latitude": 12.9500,
            "longitude": 77.6100,
            "speed": 32.5,
            "heading": 180.0
        }, headers=d_headers)
        self.assertEqual(loc_res.status_code, 200)

        # 11. Complete ride
        comp_res = client.post(f"/api/v1/rides/{ride_id}/complete", headers=d_headers)
        self.assertEqual(comp_res.status_code, 200)
        self.assertEqual(comp_res.json()["status"], "COMPLETED")

    def test_05_trip_guardian_heuristic(self):
        # Heuristic Formula: R = 0.5*Dn + 0.3*Sn + 0.2*Tn
        # With deviation 1.2km (Dn=0.6), stop 300s (Sn=0.5), excess 450s (Tn=0.5):
        # R = 0.5*(0.6) + 0.3*(0.5) + 0.2*(0.5) = 0.30 + 0.15 + 0.10 = 0.55
        res = client.post("/api/v1/safety/trip-guardian/evaluate", json={
            "ride_id": 1,
            "route_deviation_km": 1.2,
            "stop_duration_seconds": 300,
            "excess_duration_seconds": 450
        }, headers=self.admin_headers)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["monitoring_score"], 0.55)
        self.assertTrue(data["checkin_required"])

        # Check-in response: "IM_SAFE"
        event_id = data["event_id"]
        resp_res = client.post(f"/api/v1/safety/trip-guardian/{event_id}/respond", json={
            "response": "IM_SAFE"
        }, headers=self.admin_headers)
        self.assertEqual(resp_res.status_code, 200)
        self.assertEqual(resp_res.json()["user_response"], "IM_SAFE")

    def test_06_sos_and_emergency_contacts(self):
        # Add emergency contact
        contact_res = client.post("/api/v1/safety/emergency-contacts", json={
            "name": "Sister Asha",
            "relationship": "Sister",
            "phone_number": "+919876500112"
        }, headers=self.admin_headers)
        self.assertEqual(contact_res.status_code, 201)

        # Trigger SOS
        sos_res = client.post("/api/v1/safety/sos", json={
            "ride_id": 1,
            "latitude": 12.9716,
            "longitude": 77.5946,
            "notes": "Test emergency trigger"
        }, headers=self.admin_headers)
        self.assertEqual(sos_res.status_code, 201)
        sos_data = sos_res.json()
        self.assertEqual(sos_data["status"], "TRIGGERED")
        self.assertIn("WARNING", sos_data["warning"])

    def test_07_identity_verification_score(self):
        # V = 0.5*F + 0.3*D + 0.2*G = 0.5*0.92 + 0.3*0.95 + 0.2*1.0 = 0.945 (94.5%)
        sub_res = client.post("/api/v1/verification/submit", json={
            "document_type": "driving_license",
            "document_url": "https://storage.sheride.app/docs/dl_sample.pdf",
            "consent_given": True
        }, headers=self.admin_headers)
        self.assertEqual(sub_res.status_code, 201)
        data = sub_res.json()
        self.assertEqual(data["experimental_score"]["composite_score"], 0.945)
        self.assertEqual(data["status"], "manual_review")

    def test_08_ai_helpdesk(self):
        ai_res = client.post("/api/v1/ai/chat", json={
            "message": "Explain how Trip Guardian calculates my ride safety score"
        }, headers=self.admin_headers)
        self.assertEqual(ai_res.status_code, 200)
        self.assertIn("Trip Guardian", ai_res.json()["reply"])

    def test_09_learn_driving_and_shefix(self):
        lessons_res = client.get("/api/v1/education/lessons", headers=self.admin_headers)
        self.assertEqual(lessons_res.status_code, 200)
        self.assertGreater(len(lessons_res.json()), 0)

        shefix_res = client.get("/api/v1/education/shefix/articles")
        self.assertEqual(shefix_res.status_code, 200)
        self.assertGreater(len(shefix_res.json()), 0)

    def test_10_admin_metrics_and_formulas(self):
        res = client.get("/api/v1/admin/metrics", headers=self.admin_headers)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertIn("performance_formulas", data)
        self.assertIn("ride_completion_rate", data["performance_formulas"])
        self.assertIn("synchronization_efficiency", data["performance_formulas"])
        self.assertIn("average_response_time", data["performance_formulas"])


if __name__ == "__main__":
    unittest.main()
