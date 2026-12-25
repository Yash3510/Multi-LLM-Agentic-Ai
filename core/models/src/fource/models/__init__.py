"""The model gateway: one interface for every model call, whichever server answers (ADR-0045)."""

from fource.models.types import Image, Message, Role

__all__ = ["Image", "Message", "Role"]
