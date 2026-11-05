import os
from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlmodel import Session

from database import get_session
from models import User
from security import get_current_user

router = APIRouter(prefix="/api/v1/ai", tags=["AI Help Desk"])


class AIChatMessage(BaseModel):
    role: str = Field(description="'user' or 'assistant'")
    content: str


class AIChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    history: Optional[List[AIChatMessage]] = []


SYSTEM_PROMPT = """
You are the SheRide Safety & Mobility Assistant, an AI expert built into the SheRide platform.
SheRide is an empowering, women-centric smart mobility ecosystem providing:
1. Verified Women Riders and Approved Women Drivers.
2. Trip Guardian continuous safety monitoring heuristic (R = 0.5*Dn + 0.3*Sn + 0.2*Tn) monitoring route deviation and unexpected stops.
3. Rapid SOS Emergency dispatch system with emergency contacts and location sharing.
4. Learn Driving masterclasses covering traffic signs, night driving, and clutch control.
5. SheFix roadside assistance guides for flat tyres, battery jump-starts, and overheating.
6. Ride Tribes community for group commute planning and road safety alerts.

STRICT SAFETY CONSTRAINTS:
- You must NEVER claim you have dispatched external emergency services or 112/911. Direct users to the red in-app SOS button if they are in immediate danger.
- You must NEVER claim a user's identity is verified; identity verification requires official document review by the administrative team.
- Do not ask for or store passwords, credit card numbers, CVVs, or OTPs.
- Provide clear, empathetic, practical, and safety-focused guidance.
"""


def generate_contextual_response(user_query: str) -> str:
    query = user_query.lower()

    if any(k in query for k in ["sos", "danger", "emergency", "help me", "police", "attack"]):
        return (
            "🚨 **IMMEDIATE SAFETY NOTICE**: If you are in immediate danger, please press the **Red SOS Button** at the top of your screen immediately to trigger active ride location sharing and alert the SheRide safety team.\n\n"
            "You can also directly dial national emergency services (**112** in India). The AI Help Desk cannot contact local police directly on your behalf."
        )

    if any(k in query for k in ["guardian", "deviation", "stop", "heuristic", "safe score"]):
        return (
            "🛡️ **Trip Guardian Overview**:\n\n"
            "Trip Guardian continuously monitors active trips using an automated safety heuristic:\n"
            "$$R = 0.5 \\cdot D_n + 0.3 \\cdot S_n + 0.2 \\cdot T_n$$\n"
            "- **$D_n$**: Route deviation beyond the expected corridor.\n"
            "- **$S_n$**: Prolonged unexpected vehicle stoppage.\n"
            "- **$T_n$**: Excess trip duration.\n\n"
            "If $R \\ge 0.40$, a Safety Check-in appears asking *'Are you safe?'*. You can tap **'I'm Safe'** to dismiss or **'Need Help'** to escalate to SOS."
        )

    if any(k in query for k in ["otp", "pin", "start ride"]):
        return (
            "🔐 **Ride OTP Security**:\n\n"
            "Every ride booked on SheRide generates a unique 4-digit OTP. For your personal safety:\n"
            "1. Only share your 4-digit OTP once you have verified the driver's vehicle number matches the app.\n"
            "2. The driver cannot start the trip meter or billing until they enter your valid OTP."
        )

    if any(k in query for k in ["tyre", "puncture", "flat", "battery", "shefix"]):
        return (
            "🔧 **SheFix Roadside Guidance**:\n\n"
            "Open the **SheFix** tab in your app for step-by-step illustrated guides:\n"
            "- **Flat Tyre**: Safely park on firm shoulder, loosen wheel nuts slightly *before* jacking up.\n"
            "- **Battery Jump-Start**: Connect RED (+) to RED (+), then BLACK (-) to engine ground metal.\n"
            "- *Disclaimer*: SheFix guides provide basic assistance and do not replace a certified mechanic."
        )

    if any(k in query for k in ["driving", "learn", "license", "signs"]):
        return (
            "🚗 **Learn Driving Hub**:\n\n"
            "Check out our curated modules in the **Learn Driving** section:\n"
            "- **Essential Traffic Signs**: Mandatory (circular), Cautionary (triangular), and Informatory (rectangular).\n"
            "- **Night Driving**: Defensive headlight management and safe following distance.\n"
            "- Test your knowledge with interactive end-of-module quizzes!"
        )

    if any(k in query for k in ["fare", "price", "cost", "estimate"]):
        return (
            "💳 **SheRide Transparent Fare Formula**:\n\n"
            "$$\\text{Estimated Fare} = \\text{Base Fare} + (\\text{Distance} \\times \\text{Rate/km}) + (\\text{Duration} \\times \\text{Rate/min})$$\n"
            "- **Bike**: ₹15 base + ₹8/km + ₹1/min (Min ₹25)\n"
            "- **Auto**: ₹20 base + ₹10/km + ₹1/min (Min ₹30)\n"
            "- **Car**: ₹30 base + ₹14/km + ₹1.5/min (Min ₹50)\n"
            "Fares are calculated authoritatively on the secure server before ride confirmation."
        )

    if any(k in query for k in ["verify", "verification", "document", "id"]):
        return (
            "🪪 **Identity Verification Process**:\n\n"
            "To keep our community safe, all drivers and riders can submit government ID for verification:\n"
            "1. Navigate to your Profile > Identity Verification.\n"
            "2. Upload your Driving Licence or Government ID and take a selfie.\n"
            "3. Our automated check evaluates face similarity and document validity ($V = 0.5F + 0.3D + 0.2G$), followed by final manual reviewer approval."
        )

    return (
        f"Hello! I am your SheRide Safety & Mobility Assistant. "
        f"I can help guide you through booking rides, understanding Trip Guardian safety metrics, finding SheFix breakdown guides, or tracking your Learn Driving progress. How can I assist you today?"
    )


@router.post("/chat")
def chat_with_helpdesk(
    request: AIChatRequest,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    # Generates safe, verified responses without exposing external API keys to Flutter client
    reply_text = generate_contextual_response(request.message)

    return {
        "reply": reply_text,
        "role": "assistant",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "disclaimer": "AI Help Desk provides advisory platform guidance. For real-time physical emergencies, use the SOS button or call emergency services directly.",
    }
