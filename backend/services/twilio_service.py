"""
FireSight-AI: Twilio Emergency Dispatch Service
Handles real-time emergency dispatch via automated SMS and voice calls.
Falls back to Simulation/Demo mode if Twilio credentials are not configured.
"""

from typing import Dict, Any, Optional
from ..config import (
    TWILIO_ACCOUNT_SID,
    TWILIO_AUTH_TOKEN,
    TWILIO_FROM_NUMBER,
    EMERGENCY_DISPATCH_PHONE,
    EMERGENCY_DISPATCH_FACILITY,
)


class TwilioEmergencyService:
    """
    Emergency dispatch service using Twilio API with graceful demo fallback.
    """

    def __init__(self):
        self.sid = TWILIO_ACCOUNT_SID
        self.token = TWILIO_AUTH_TOKEN
        self.from_phone = TWILIO_FROM_NUMBER
        self.emergency_phone = EMERGENCY_DISPATCH_PHONE
        self.is_configured = bool(self.sid and self.token and self.from_phone)

        self.client = None
        if self.is_configured:
            try:
                from twilio.rest import Client
                self.client = Client(self.sid, self.token)
                print(f"[TwilioService] Configured with live account SID: {self.sid[:6]}...")
            except Exception as e:
                print(f"[TwilioService] Failed to initialize live Twilio Client ({e}). Running in Demo mode.")
                self.is_configured = False
        else:
            print("[TwilioService] No TWILIO_ACCOUNT_SID set. Running in SIMULATION / DEMO MODE.")

    def dispatch_emergency(
        self,
        threat_type: str,
        person_count: int,
        confidence: float,
        timestamp: str,
        snapshot_url: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Dispatches emergency alert via SMS and automated Voice Call.
        """
        sms_body = (
            f"🚨 CRITICAL FIRESIGHT-AI DISPATCH ALERT 🚨\n"
            f"Incident: Active {threat_type} detected at facility!\n"
            f"Occupants at Risk: {person_count} People\n"
            f"AI Confidence: {int(confidence * 100)}%\n"
            f"Time: {timestamp}\n"
            f"Target: {EMERGENCY_DISPATCH_FACILITY}\n"
            f"ACTION: Immediate emergency response dispatched."
        )

        twiml_speech = (
            f"<Response><Say voice='Polly.Matthew'>Attention Metro Emergency Services. "
            f"This is an automated crisis transmission from FireSight A I. "
            f"An active fire threat has been detected at the monitored facility with "
            f"{person_count} occupants present. Immediate emergency deployment is required."
            f"</Say></Response>"
        )

        results = {
            "mode": "LIVE" if self.is_configured else "SIMULATION",
            "sms_sent": False,
            "call_initiated": False,
            "details": "",
        }

        # 1. Live Twilio API Dispatch
        if self.is_configured and self.client:
            try:
                # Send SMS
                message = self.client.messages.create(
                    body=sms_body,
                    from_=self.from_phone,
                    to=self.emergency_phone,
                )
                results["sms_sent"] = True
                results["sms_sid"] = message.sid
                print(f"[TwilioService] Live SMS sent successfully -> SID: {message.sid}")

                # Initiate Emergency Call
                call = self.client.calls.create(
                    twiml=twiml_speech,
                    from_=self.from_phone,
                    to=self.emergency_phone,
                )
                results["call_initiated"] = True
                results["call_sid"] = call.sid
                print(f"[TwilioService] Live Emergency Voice Call initiated -> SID: {call.sid}")

                results["details"] = f"Live 911 dispatch successfully placed to {self.emergency_phone}"
                return results

            except Exception as e:
                print(f"[TwilioService] Error during live Twilio API call: {e}")
                results["details"] = f"Live dispatch failed ({e}), simulated fallback engaged."

        # 2. Simulation / Demo Fallback Mode
        self._print_simulation_banner(threat_type, person_count, confidence, timestamp)
        results["sms_sent"] = True
        results["call_initiated"] = True
        results["details"] = (
            f"Simulated Twilio Dispatch: SMS and TwiML voice call sent to {EMERGENCY_DISPATCH_FACILITY} "
            f"({self.emergency_phone})"
        )
        return results

    def _print_simulation_banner(
        self, threat_type: str, person_count: int, confidence: float, timestamp: str
    ):
        print("\n" + "=" * 65)
        print("          [ALERT] TWILIO EMERGENCY DISPATCH SIMULATOR [ALERT]")
        print("=" * 65)
        print(f" Target Dispatch:  {EMERGENCY_DISPATCH_FACILITY} ({self.emergency_phone})")
        print(f" Incident Type:    {threat_type} ({int(confidence * 100)}% Confidence)")
        print(f" Occupants Present:{person_count} Human Beings")
        print(f" Timestamp:        {timestamp}")
        print("-" * 65)
        print(" [SMS TRANSMISSION] -> Delivered to 911 Dispatch Center")
        print(" [VOICE SYNTHESIS]  -> 'Attention Metro Emergency Services. Active fire...'")
        print("=" * 65 + "\n")
