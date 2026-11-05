# Dummy Twilio client for testing
class DummyMessage:
    def create(self, body: str, from_: str, to: str):
        # No-op; pretend SMS sent
        return None

class Client:
    def __init__(self, *args, **kwargs):
        self.messages = DummyMessage()
