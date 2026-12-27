"""Writes a small PDF with the standard library: runs of text at known places, in Helvetica."""

from collections.abc import Sequence
from pathlib import Path

SIZE = 12  # points, the text's
WIDTH, HEIGHT = 612, 792


def make_pdf(
    path: Path, pages: Sequence[Sequence[tuple[float, float, str]] | None], *, rotate: int = 0
) -> None:
    """Each run is `(x, y, text)`, `y` its baseline from the foot of the page. A page given as
    None holds a drawn rectangle and no text."""
    streams = [_content(runs) for runs in pages]
    numbers = [4 + 2 * index for index in range(len(streams))]  # each page, then its content
    kids = " ".join(f"{number} 0 R" for number in numbers)
    bodies = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        f"<< /Type /Pages /Kids [{kids}] /Count {len(streams)} >>".encode(),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
    ]
    for number, stream in zip(numbers, streams, strict=True):
        page = (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {WIDTH} {HEIGHT}] /Rotate {rotate} "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {number + 1} 0 R >>"
        )
        head = f"<< /Length {len(stream)} >>\nstream\n".encode()
        bodies += [page.encode(), head + stream + b"\nendstream"]
    out = bytearray(b"%PDF-1.7\n")
    offsets: list[int] = []
    for number, body in enumerate(bodies, start=1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n".encode() + body + b"\nendobj\n"
    table = len(out)
    out += f"xref\n0 {len(bodies) + 1}\n0000000000 65535 f \n".encode()
    out += "".join(f"{offset:010} 00000 n \n" for offset in offsets).encode()
    out += f"trailer\n<< /Size {len(bodies) + 1} /Root 1 0 R >>\n".encode()
    out += f"startxref\n{table}\n%%EOF\n".encode()
    path.write_bytes(bytes(out))


def _content(runs: Sequence[tuple[float, float, str]] | None) -> bytes:
    if runs is None:
        return b"100 100 200 200 re f"
    return b"\n".join(
        f"BT /F1 {SIZE} Tf {x} {y} Td (".encode()
        + text.encode("cp1252").replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")
        + b") Tj ET"
        for x, y, text in runs
    )
