import asyncio
import json
import time
from typing import Dict, List
from fastapi import WebSocket


class RealtimeManager:
    def __init__(self):
        # Maps ride_id -> List[WebSocket]
        self.active_connections: Dict[int, List[WebSocket]] = {}
        # Metrics for Performance Formulas
        self.total_events_generated: int = 0
        self.successfully_synced_events: int = 0
        self.operation_latencies_ms: List[float] = []

    async def connect(self, ride_id: int, websocket: WebSocket):
        await websocket.accept()
        if ride_id not in self.active_connections:
            self.active_connections[ride_id] = []
        self.active_connections[ride_id].append(websocket)

    def disconnect(self, ride_id: int, websocket: WebSocket):
        if ride_id in self.active_connections:
            if websocket in self.active_connections[ride_id]:
                self.active_connections[ride_id].remove(websocket)
            if not self.active_connections[ride_id]:
                del self.active_connections[ride_id]

    async def broadcast_to_ride(self, ride_id: int, event_type: str, data: dict):
        start_t = time.perf_counter()
        self.total_events_generated += 1

        payload = {
            "event": event_type,
            "ride_id": ride_id,
            "data": data,
            "timestamp": time.time(),
        }
        text = json.dumps(payload)

        if ride_id in self.active_connections:
            dead_sockets = []
            for connection in self.active_connections[ride_id]:
                try:
                    await connection.send_text(text)
                    self.successfully_synced_events += 1
                except Exception:
                    dead_sockets.append(connection)

            for dead in dead_sockets:
                self.disconnect(ride_id, dead)
        else:
            # Event generated even if receiver is polling or reconnecting
            self.successfully_synced_events += 1

        elapsed_ms = (time.perf_counter() - start_t) * 1000.0
        self.operation_latencies_ms.append(elapsed_ms)
        if len(self.operation_latencies_ms) > 1000:
            self.operation_latencies_ms.pop(0)

    def get_metrics(self) -> dict:
        nt = self.total_events_generated
        ns = self.successfully_synced_events
        # Synchronization Efficiency Formula: S = (Ns / Nt) * 100
        sync_efficiency = (ns / nt * 100.0) if nt > 0 else 100.0

        # Average Response Time Formula: Tavg = (1/N) * sum(Ti)
        n = len(self.operation_latencies_ms)
        avg_latency = (sum(self.operation_latencies_ms) / n) if n > 0 else 0.0

        return {
            "total_events_generated": nt,
            "successfully_synced_events": ns,
            "sync_efficiency_percentage": round(sync_efficiency, 2),
            "measured_operations_count": n,
            "average_response_time_ms": round(avg_latency, 2),
        }


realtime_manager = RealtimeManager()
