"""Two-voice personality definitions for ULTRON.

Voices use configurable browser/OS speech synthesis profiles without imitating
any copyrighted actor's exact voice.
"""

from __future__ import annotations

VOICE_PROFILES: dict[str, dict] = {
    "professional": {
        "id": "professional",
        "name": "Professional",
        "tagline": "Calm, clear, analytical & conversational",
        "best_for": ["Daily conversations", "Explanations & teaching", "General assistance"],
        "pitch": 1.0,
        "rate": 1.0,
        "volume": 0.92,
        "preferred_gender": "neutral",
        "preview_text": (
            "Good day, Aditya. ULTRON Professional voice online. "
            "Ready to assist with your studies, coding, and projects."
        ),
        "plasma_energy": 0.68,
    },
    "command": {
        "id": "command",
        "name": "Command",
        "tagline": "Deep, confident, measured & futuristic",
        "best_for": ["System announcements", "Task confirmations", "Status reports"],
        "pitch": 0.78,
        "rate": 0.88,
        "volume": 1.0,
        "preferred_gender": "male_deep",
        "preview_text": (
            "ULTRON Command protocol active. Core systems nominal. "
            "Awaiting your instruction, Aditya."
        ),
        "plasma_energy": 0.92,
    },
}


def get_voice_profiles() -> list[dict]:
    return list(VOICE_PROFILES.values())


def get_voice_profile(profile_id: str) -> dict:
    return VOICE_PROFILES.get(profile_id, VOICE_PROFILES["professional"])
