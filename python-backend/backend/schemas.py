"""Pydantic schemas with strict validation and size caps."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class PassphraseSetupRequest(BaseModel):
    passphrase: str = Field(..., min_length=8, max_length=128)


class PassphraseLoginRequest(BaseModel):
    passphrase: str = Field(..., min_length=1, max_length=128)


class ConversationCreateRequest(BaseModel):
    title: str = Field(default="New Conversation", min_length=1, max_length=120)
    language: str = Field(default="en", min_length=2, max_length=10)


class ConversationUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=120)
    pinned: bool | None = None
    language: str | None = Field(default=None, min_length=2, max_length=10)


class ChatSendRequest(BaseModel):
    conversation_id: str | None = None
    message: str = Field(..., min_length=1, max_length=8000)
    language: str | None = Field(default=None, max_length=10)
    provider: str | None = Field(default=None, max_length=32)
    model: str | None = Field(default=None, max_length=80)


class ModelSelectionRequest(BaseModel):
    selected_provider: Literal["auto", "local_core", "gemini", "openai", "anthropic"]
    selected_model: str = Field(default="", max_length=80)
    fallback_provider: Literal["local_core", "gemini", "openai", "anthropic"] = "local_core"


class ModelTestRequest(BaseModel):
    provider: Literal["local_core", "gemini", "openai", "anthropic"]
    model: str | None = Field(default=None, max_length=80)


class MemoryCreateRequest(BaseModel):
    layer: Literal["profile", "long_term", "knowledge"] = "long_term"
    category: str = Field(default="General", min_length=1, max_length=60)
    memory_key: str = Field(default="", max_length=60)
    title: str = Field(..., min_length=2, max_length=120)
    content: str = Field(..., min_length=2, max_length=4000)
    tags: list[str] = Field(default_factory=list, max_length=15)
    confidence: Literal["confirmed", "inferred", "needs_verification"] = "confirmed"
    pinned: bool = False


class MemoryUpdateRequest(BaseModel):
    layer: Literal["profile", "long_term", "knowledge"] | None = None
    category: str | None = Field(default=None, min_length=1, max_length=60)
    memory_key: str | None = Field(default=None, max_length=60)
    title: str | None = Field(default=None, min_length=2, max_length=120)
    content: str | None = Field(default=None, min_length=2, max_length=4000)
    tags: list[str] | None = Field(default=None, max_length=15)
    confidence: Literal["confirmed", "inferred", "needs_verification"] | None = None
    pinned: bool | None = None


class ProjectCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    category: str = Field(default="Software", min_length=1, max_length=60)
    status: str = Field(default="Active", min_length=1, max_length=60)
    description: str = Field(..., min_length=2, max_length=1000)
    tech_stack: list[str] = Field(default_factory=list, max_length=20)
    features: list[str] = Field(default_factory=list, max_length=25)
    planned_improvements: list[str] = Field(default_factory=list, max_length=25)
    inspection_note: str = Field(default="", max_length=500)
    progress: int = Field(default=0, ge=0, le=100)


class ProjectUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=100)
    category: str | None = Field(default=None, min_length=1, max_length=60)
    status: str | None = Field(default=None, min_length=1, max_length=60)
    description: str | None = Field(default=None, min_length=2, max_length=1000)
    tech_stack: list[str] | None = Field(default=None, max_length=20)
    features: list[str] | None = Field(default=None, max_length=25)
    planned_improvements: list[str] | None = Field(default=None, max_length=25)
    inspection_note: str | None = Field(default=None, max_length=500)
    progress: int | None = Field(default=None, ge=0, le=100)


class TaskCreateRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    notes: str = Field(default="", max_length=1000)
    category: str = Field(default="General", max_length=50)
    priority: Literal["low", "normal", "high"] = "normal"
    due_date: str | None = Field(default=None, max_length=40)
    project_id: str | None = None


class TaskQuickAddRequest(BaseModel):
    command: str = Field(..., min_length=2, max_length=300)


class TaskUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    notes: str | None = Field(default=None, max_length=1000)
    category: str | None = Field(default=None, max_length=50)
    priority: Literal["low", "normal", "high"] | None = None
    due_date: str | None = Field(default=None, max_length=40)
    completed: bool | None = None


class SettingsUpdateRequest(BaseModel):
    low_perf_mode: bool | None = None
    plasma_static_mode: bool | None = None
    auto_speak: bool | None = None
    teaching_mode: bool | None = None
    preferred_language: Literal["en", "hi", "mr", "de", "kn"] | None = None
    voice_profile: Literal["professional", "command"] | None = None
    voice_rate: float | None = Field(default=None, ge=0.6, le=1.6)
    voice_volume: float | None = Field(default=None, ge=0.0, le=1.0)
    voice_muted: bool | None = None
    voice_name: str | None = Field(default=None, max_length=120)
    plasma_intensity: float | None = Field(default=None, ge=0.3, le=1.4)


class EmergencyStopRequest(BaseModel):
    active: bool
