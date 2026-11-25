import os
import logging
from typing import Dict, Any, List, Optional
import httpx
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))
load_dotenv()

logger = logging.getLogger("sheride.twilio")

TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID")
TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN")
TWILIO_PHONE_NUMBER = os.getenv("TWILIO_PHONE_NUMBER")


class TwilioSMSService:
    """
    Authoritative SMS notification service for SheRide OTP verification & Emergency SOS dispatch.
    Invokes Twilio REST API directly and records verifiable delivery status receipts.
    """

    def __init__(self):
        self.account_sid = os.getenv("TWILIO_ACCOUNT_SID")
        self.auth_token = os.getenv("TWILIO_AUTH_TOKEN")
        self.from_phone = os.getenv("TWILIO_PHONE_NUMBER")

    @property
    def is_configured(self) -> bool:
        return bool(self.account_sid and self.auth_token and self.from_phone)

    def send_sms(self, to_phone: str, message: str) -> Dict[str, Any]:
        """
        Sends an authoritative SMS message to the given destination phone number.
        Returns a structured dictionary with delivery confirmation and provider SID.
        """
        cleaned_phone = to_phone.strip() if to_phone else ""
        if not cleaned_phone:
            return {
                "success": False,
                "delivery_status": "FAILED_INVALID_PHONE",
                "error": "Recipient phone number is required.",
                "sid": None,
            }

        if not self.is_configured:
            logger.warning("Twilio credentials not configured in environment.")
            return {
                "success": False,
                "delivery_status": "PROVIDER_NOT_CONFIGURED",
                "error": "Twilio account credentials (SID/Token) not configured.",
                "sid": None,
            }

        url = f"https://api.twilio.com/2010-04-01/Accounts/{self.account_sid}/Messages.json"
        data = {
            "From": self.from_phone,
            "To": cleaned_phone,
            "Body": message,
        }

        try:
            with httpx.Client(timeout=10.0) as client:
                response = client.post(
                    url,
                    auth=(self.account_sid, self.auth_token),
                    data=data,
                )

            res_json = response.json() if response.content else {}

            if response.status_code in (200, 201):
                sid = res_json.get("sid")
                status = res_json.get("status", "queued")
                logger.info(f"Twilio SMS sent to {cleaned_phone}: SID {sid}, Status: {status}")
                return {
                    "success": True,
                    "delivery_status": f"DELIVERED_TWILIO ({status.upper()})",
                    "sid": sid,
                    "status": status,
                    "error": None,
                }
            else:
                err_code = res_json.get("code")
                err_msg = res_json.get("message", response.text)
                logger.error(f"Twilio SMS failed to {cleaned_phone}: HTTP {response.status_code} - Code {err_code}: {err_msg}")
                return {
                    "success": False,
                    "delivery_status": f"FAILED_PROVIDER (Code {err_code or response.status_code})",
                    "error": err_msg,
                    "sid": None,
                }
        except Exception as e:
            logger.error(f"Exception during Twilio SMS dispatch: {e}")
            return {
                "success": False,
                "delivery_status": "FAILED_NETWORK_EXCEPTION",
                "error": str(e),
                "sid": None,
            }

    def dispatch_sos_alert(
        self,
        rider_name: str,
        contacts: List[str],
        ride_id: Optional[int] = None,
        latitude: Optional[float] = None,
        longitude: Optional[float] = None,
    ) -> List[Dict[str, Any]]:
        """
        Dispatches emergency SMS alerts to all active emergency contacts for a rider.
        """
        location_str = f"Lat: {latitude:.5f}, Lng: {longitude:.5f}" if (latitude and longitude) else "Location unknown"
        maps_link = f"https://maps.google.com/?q={latitude},{longitude}" if (latitude and longitude) else "N/A"
        ride_info = f"Ride #{ride_id}" if ride_id else "Unscheduled Trip"

        message = (
            f"🚨 SHERIDE EMERGENCY SOS ALERT 🚨\n"
            f"Rider {rider_name} activated emergency SOS on SheRide ({ride_info}).\n"
            f"Coordinates: {location_str}\n"
            f"Live Location Map: {maps_link}\n"
            f"Please verify their safety immediately or contact local emergency helpline 112."
        )

        results = []
        for contact_phone in contacts:
            res = self.send_sms(to_phone=contact_phone, message=message)
            results.append({
                "recipient": contact_phone,
                "status": res["delivery_status"],
                "sid": res.get("sid"),
                "error": res.get("error"),
            })
        return results


twilio_sms_service = TwilioSMSService()

