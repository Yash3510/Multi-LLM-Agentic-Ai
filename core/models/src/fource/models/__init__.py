"""The model gateway: one interface for every model call, whichever server answers (ADR-0045)."""

from fource.models.errors import (
    ModelError,
    Reason,
)
from fource.models.types import (
    ChatRequest,
    ChatResult,
    EmbedRequest,
    EmbedResult,
    FinishReason,
    Image,
    Message,
    ModelInfo,
    Role,
    StreamChunk,
    Usage,
    looks_like_a_path,
)

__all__ = [
    "ChatRequest",
    "ChatResult",
    "EmbedRequest",
    "EmbedResult",
    "FinishReason",
    "Image",
    "Message",
    "ModelError",
    "ModelInfo",
    "Reason",
    "Role",
    "StreamChunk",
    "Usage",
    "looks_like_a_path",
]
