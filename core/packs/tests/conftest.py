from collections.abc import Callable, Mapping
from pathlib import Path

import pytest


@pytest.fixture
def write_pack() -> Callable[[Path, Mapping[str, str | bytes]], Path]:
    """Writes a pack folder: each file by its path inside the folder."""

    def write(root: Path, files: Mapping[str, str | bytes]) -> Path:
        for name, content in files.items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content.encode() if isinstance(content, str) else content)
        return root

    return write
