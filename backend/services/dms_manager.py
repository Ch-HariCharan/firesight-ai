"""
FireSight-AI: Dead Man's Switch (DMS) State Machine Manager
Manages the critical 60-second escalation countdown upon fire detection,
handling automated Twilio emergency dispatch, manual override, and false-alarm disarming.
"""

import asyncio
from datetime import datetime
import time
from typing import Callable, Dict, List, Optional
import uuid

from ..config import DEAD_MAN_SWITCH_TIMEOUT
from ..models import IncidentRecord, SystemStatusResponse
from .twilio_service import TwilioEmergencyService


class DeadManSwitchManager:
    """
    Central state engine for emergency escalation and Dead Man's Switch.
    """

    def __init__(self, twilio_service: Optional[TwilioEmergencyService] = None):
        self.twilio = twilio_service or TwilioEmergencyService()
        self.lock = asyncio.Lock()

        # State Variables
        self.status: str = "SAFE"  # "SAFE", "ESCALATING", "DISARMED", "DISPATCHED"
        self.countdown_seconds: int = DEAD_MAN_SWITCH_TIMEOUT
        self.active_threat: bool = False
        self.threat_type: Optional[str] = None
        self.confidence: float = 0.0
        self.person_count: int = 0
        self.latest_snapshot_url: Optional[str] = None
        self.last_alert_time: Optional[str] = None
        self.dispatch_status: str = "IDLE"
        self.dispatch_message: Optional[str] = None

        # Background task handle
        self._countdown_task: Optional[asyncio.Task] = None

        # Incident history log (persists last 50 incidents)
        self.incidents: List[IncidentRecord] = []

        # Broadcast listener callbacks for WebSockets
        self.listeners: List[Callable] = []

    def register_listener(self, callback: Callable) -> None:
        """Registers a callback function to receive status updates on every tick/event."""
        if callback not in self.listeners:
            self.listeners.append(callback)

    def unregister_listener(self, callback: Callable) -> None:
        if callback in self.listeners:
            self.listeners.remove(callback)

    async def _notify_listeners(self) -> None:
        """Pushes current state snapshot to all registered WebSocket connections."""
        status_payload = self.get_status().model_dump()
        for cb in list(self.listeners):
            try:
                await cb(status_payload)
            except Exception:
                pass

    def get_status(self) -> SystemStatusResponse:
        """Returns the current state formatted as a Pydantic response."""
        return SystemStatusResponse(
            status=self.status,
            countdown_seconds=self.countdown_seconds,
            active_threat=self.active_threat,
            threat_type=self.threat_type,
            confidence=self.confidence,
            person_count=self.person_count,
            latest_snapshot_url=self.latest_snapshot_url,
            last_alert_time=self.last_alert_time,
            dispatch_status=self.dispatch_status,
            dispatch_message=self.dispatch_message,
        )

    async def trigger_fire_alert(
        self,
        threat_type: str,
        person_count: int,
        confidence: float,
        snapshot_url: Optional[str] = None,
    ) -> bool:
        """
        Receives alert from Vision Node.
        Starts the 60-second Dead Man's Switch if not already escalating or dispatched.
        """
        async with self.lock:
            now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            self.active_threat = True
            self.threat_type = threat_type
            self.person_count = person_count
            self.confidence = confidence
            self.latest_snapshot_url = snapshot_url
            self.last_alert_time = now_str

            if self.status in ("ESCALATING", "DISPATCHED"):
                # Already in escalation or already dispatched; update metrics and return
                await self._notify_listeners()
                return False

            # Engage Dead Man's Switch!
            self.status = "ESCALATING"
            self.countdown_seconds = DEAD_MAN_SWITCH_TIMEOUT
            self.dispatch_status = "PENDING"
            self.dispatch_message = f"Dead Man's Switch engaged. Auto-dispatch in {DEAD_MAN_SWITCH_TIMEOUT}s unless disarmed."

            # Cancel any leftover timer task
            if self._countdown_task and not self._countdown_task.done():
                self._countdown_task.cancel()

            # Start new countdown worker
            self._countdown_task = asyncio.create_task(self._run_countdown())
            print(f"\n[DMS] [ALERT] CRITICAL FIRE DETECTED! 60-Second Dead Man's Switch ENGAGED!")

        await self._notify_listeners()
        return True

    async def _run_countdown(self) -> None:
        """Background coroutine decrementing countdown each second."""
        try:
            while self.countdown_seconds > 0 and self.status == "ESCALATING":
                await asyncio.sleep(1.0)
                async with self.lock:
                    if self.status != "ESCALATING":
                        break
                    self.countdown_seconds -= 1

                await self._notify_listeners()

            # If countdown reached zero without user disarming: AUTOMATIC EMERGENCY DISPATCH!
            async with self.lock:
                if self.status == "ESCALATING" and self.countdown_seconds <= 0:
                    print("[DMS] [EXPIRED] DEAD MAN'S SWITCH EXPIRED! Triggering Autonomous Emergency Dispatch...")
                    await self._execute_dispatch(is_automated=True)

        except asyncio.CancelledError:
            pass

    async def cancel_switch(self, reason: str = "Operator False Alarm Override") -> bool:
        """
        Disarms the Dead Man's Switch (operator declared false alarm).
        Resets state to SAFE.
        """
        async with self.lock:
            if self._countdown_task and not self._countdown_task.done():
                self._countdown_task.cancel()

            prev_status = self.status
            self.status = "DISARMED"
            self.active_threat = False
            self.dispatch_status = "DISARMED"
            self.dispatch_message = f"Alert disarmed by operator ({reason})."
            self.countdown_seconds = DEAD_MAN_SWITCH_TIMEOUT

            # Record in incidents history
            self._record_incident(dispatch_status="DISARMED", details=reason)
            print(f"[DMS] [DISARMED] Dead Man's Switch CANCELLED: {reason}. Returning to SAFE.")

        await self._notify_listeners()

        # Briefly show DISARMED, then transition to SAFE
        await asyncio.sleep(2.0)
        async with self.lock:
            if self.status == "DISARMED":
                self.status = "SAFE"
                self.dispatch_status = "IDLE"
        await self._notify_listeners()
        return True

    async def manual_dispatch_override(self) -> bool:
        """
        Operator presses 'DISPATCH NOW' button.
        Bypasses remaining countdown and triggers immediate Twilio dispatch.
        """
        async with self.lock:
            if self._countdown_task and not self._countdown_task.done():
                self._countdown_task.cancel()

            print("[DMS] [DISPATCH] MANUAL DISPATCH OVERRIDE TRIGGERED!")
            await self._execute_dispatch(is_automated=False)

        await self._notify_listeners()
        return True

    async def _execute_dispatch(self, is_automated: bool) -> None:
        """Executes Twilio emergency call and SMS, updates logs and status."""
        self.status = "DISPATCHED"
        self.countdown_seconds = 0
        self.dispatch_status = "DISPATCHED"

        dispatch_type = "Autonomous Escalation (Timer Expired)" if is_automated else "Manual Operator Override"

        # Call Twilio service
        result = self.twilio.dispatch_emergency(
            threat_type=self.threat_type or "Fire",
            person_count=self.person_count,
            confidence=self.confidence,
            timestamp=self.last_alert_time or datetime.now().isoformat(),
            snapshot_url=self.latest_snapshot_url,
        )

        self.dispatch_message = f"911 Emergency Services Dispatched via {dispatch_type}. Details: {result['details']}"
        self._record_incident(dispatch_status="DISPATCHED", details=self.dispatch_message)

    def _record_incident(self, dispatch_status: str, details: str) -> None:
        """Logs incident into chronological history."""
        record = IncidentRecord(
            id=str(uuid.uuid4())[:8],
            timestamp=self.last_alert_time or datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            threat_type=self.threat_type or "FIRE",
            confidence=self.confidence,
            person_count=self.person_count,
            snapshot_url=self.latest_snapshot_url,
            dispatch_status=dispatch_status,
            dispatch_details=details,
        )
        self.incidents.insert(0, record)
        if len(self.incidents) > 50:
            self.incidents.pop()
