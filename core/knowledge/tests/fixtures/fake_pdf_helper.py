"""A PDF reading program that does what its argument says, for the plumbing around one."""

import json
import sys
import time
from pathlib import Path

PAGE: dict[str, object] = {
    "width": 612,
    "height": 792,
    "blocks": [],
    "textless": True,
    "image": None,
}

does = sys.argv[1]
request = json.load(sys.stdin)
answer = Path(request["out"]) / "result.json"
if does == "sleep":
    time.sleep(30)
if does == "slow-crash":
    time.sleep(0.5)
if does == "unreadable":
    answer.write_text(json.dumps({"unreadable": "The helper says no."}), encoding="utf-8")
    sys.exit(3)
if does == "bad-json":
    answer.write_text("{", encoding="utf-8")
if does in ("good", "image", "too-long", "answer-then-crash"):
    count = request["max_pages"] + 1 if does == "too-long" else 1
    pages = [PAGE | {"number": number + 1} for number in range(count)]
    if does == "image":  # nothing is rendered when reading
        pages[0]["image"] = "page-1.png"
    result = {"reader": "fake", "version": "1", "pages": pages}
    answer.write_text(json.dumps(result), encoding="utf-8")
if does in ("escape", "missing", "not-png", "other-page"):  # answers to a render request
    number = 2 if does == "other-page" else 1
    image = "../x.png" if does == "escape" else "page.png"
    if does in ("not-png", "other-page"):
        data = b"GIF89a" if does == "not-png" else b"\x89PNG\r\n\x1a\n"
        (answer.parent / image).write_bytes(data)
    pages = [PAGE | {"number": number, "image": image}]
    result = {"reader": "fake", "version": "1", "pages": pages}
    answer.write_text(json.dumps(result), encoding="utf-8")
if does.endswith("crash"):
    sys.exit(1)
