"""The model gateway: one interface for every model call, whichever server answers (ADR-0045)."""

from fource.models.types import (
    ChatRequest,
    EmbedRequest,
    Image,
    Message,
    Role,
    looks_like_a_path,
)

__all__ = ["ChatRequest", "EmbedRequest", "Image", "Message", "Role", "looks_like_a_path"]
