class _RealtimeManager:
    """Simple stub for realtime manager used in production.
    All methods are async no‑ops to satisfy imports during testing.
    """
    async def broadcast_to_ride(self, ride_id: int, event_type: str, data: dict):
        # No operation – in tests we just need the call to succeed.
        return None

    async def connect(self, ride_id: int, websocket):
        # Placeholder for establishing a websocket connection.
        return None

    def disconnect(self, ride_id: int, websocket):
        # Placeholder for cleaning up a connection.
        return None

# Export a singleton instance expected by the code.
realtime_manager = _RealtimeManager()
