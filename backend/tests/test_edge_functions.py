import pytest
from httpx import AsyncClient
import os
import json
import hmac
import hashlib

# Assuming supabase functions are served locally on port 54321 (default for `supabase functions serve`)
BASE_URL = os.getenv("SUPABASE_FUNCTIONS_URL", "http://127.0.0.1:54321")

@pytest.mark.asyncio
async def test_create_razorpay_order_success():
    payload = {"ride_id": 1, "amount": 150.0, "currency": "INR"}
    async with AsyncClient(base_url=BASE_URL) as client:
        resp = await client.post("/create-razorpay-order", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data.get("success") is True
    assert "order_id" in data
    assert data["amount"] == 15000  # paise
    assert "key_id" in data

@pytest.mark.asyncio
async def test_razorpay_webhook_signature_verification(monkeypatch):
    secret = "test_secret"
    monkeypatch.setenv("RAZORPAY_WEBHOOK_SECRET", secret)
    payload = {
        "event": "payment.captured",
        "payload": {"payment": {"entity": {"id": "pay_123", "order_id": "order_test_001", "amount": 20000, "currency": "INR", "status": "captured"}}},
    }
    body = json.dumps(payload).encode()
    signature = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    async with AsyncClient(base_url=BASE_URL) as client:
        resp = await client.post("/webhook", content=body, headers={"X-Razorpay-Signature": signature})
    assert resp.status_code == 200
    assert resp.json()["message"] == "Payment status updated"
