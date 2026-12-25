"""The model gateway: one interface for every model call, whichever server answers (ADR-0045)."""

from fource.models.errors import (
    ModelContextExceeded,
    ModelError,
    ModelFailed,
    ModelTimeout,
    ModelUnavailable,
    ModelUnsupported,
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
    ServerKind,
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
    "ModelContextExceeded",
    "ModelError",
    "ModelFailed",
    "ModelInfo",
    "ModelTimeout",
    "ModelUnavailable",
    "ModelUnsupported",
    "Reason",
    "Role",
    "ServerKind",
    "StreamChunk",
    "Usage",
    "looks_like_a_path",
]
