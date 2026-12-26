from typing import cast

import pytest

from fource.models import Image, Message, Role

PROMPT = "a private prompt"
PNG = b"\x89PNG\r\n\x1a\n-private-pixels"


@pytest.mark.parametrize(
    ("role", "text", "images"),
    [
        ("tool", PROMPT, ()),
        ("system", PROMPT, (Image("image/png", PNG),)),
        ("assistant", "", ()),
    ],
)
def test_a_message_has_a_known_role_and_some_content(
    role: str, text: str, images: tuple[Image, ...]
) -> None:
    with pytest.raises(ValueError):
        Message(cast(Role, role), text, images)


def test_a_user_message_may_be_images_alone() -> None:
    image = Image("image/png", PNG)
    assert Message("user", "", (image,)).images == (image,)


@pytest.mark.parametrize(
    ("media_type", "data"),
    [
        ("image/bmp", b"BM-bitmap"),
        ("image/png", b""),
        ("image/png", b"\xff\xd8\xff-a-jpeg-labelled-png"),
        ("image/webp", b"RIFF\x00\x00\x00\x00WAVE-not-webp"),
        ("image/png", PNG + b"x" * (20 * 1024 * 1024)),
    ],
    # Named, or pytest puts the 20 MiB into an environment variable, which Windows refuses.
    ids=["unknown-type", "empty", "another-types-bytes", "riff-not-webp", "over-20-mib"],
)
def test_an_image_is_a_known_type_whose_bytes_match_it(media_type: str, data: bytes) -> None:
    with pytest.raises(ValueError):
        Image(media_type, data)


def test_every_image_type_that_matches_its_bytes_is_kept() -> None:
    for media_type, data in [
        ("image/png", PNG),
        ("image/jpeg", b"\xff\xd8\xff\xe0-jpeg"),
        ("image/gif", b"GIF89a-gif"),
        ("image/webp", b"RIFF\x10\x00\x00\x00WEBPVP8 "),
    ]:
        assert Image(media_type, data).media_type == media_type
