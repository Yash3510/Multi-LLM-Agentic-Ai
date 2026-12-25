"""What 4CE asks a model (ADR-0045): checked when built, and free of any one server's wire
format. Text and images are left out of every repr, so a request printed into a log never
carries content."""

from dataclasses import dataclass, field
from typing import Literal

Role = Literal["system", "user", "assistant"]
ROLES = frozenset({"system", "user", "assistant"})
MAX_IMAGE_BYTES = 20 * 1024 * 1024
# What each image type starts with; WebP is RIFF, a size, then WEBP (design D35).
_MAGIC = {
    "image/png": (b"\x89PNG\r\n\x1a\n",),
    "image/jpeg": (b"\xff\xd8\xff",),
    "image/gif": (b"GIF87a", b"GIF89a"),
    "image/webp": (b"RIFF",),
}


@dataclass(frozen=True)
class Image:
    media_type: str
    data: bytes = field(repr=False)

    def __post_init__(self) -> None:
        starts = _MAGIC.get(self.media_type)
        if starts is None:
            raise ValueError("an image is image/png, image/jpeg, image/webp or image/gif")
        if not 0 < len(self.data) <= MAX_IMAGE_BYTES:
            raise ValueError("an image is 1 byte to 20 MiB")
        webp = self.media_type != "image/webp" or self.data[8:12] == b"WEBP"
        if not self.data.startswith(starts) or not webp:
            raise ValueError("the image's bytes are not of its type")


@dataclass(frozen=True)
class Message:
    role: Role
    text: str = field(repr=False)
    images: tuple[Image, ...] = field(default=(), repr=False)

    def __post_init__(self) -> None:
        if self.role not in ROLES:
            raise ValueError("a message's role is system, user or assistant")
        if self.images and self.role != "user":
            raise ValueError("only a user message carries images")
        if not self.text and not self.images:
            raise ValueError("a message has text or images")
