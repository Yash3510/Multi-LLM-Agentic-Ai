"""A reading child that never answers: it starts a process of its own, and each would leave a
file a second after the caller's deadline, unless it was killed first."""

import json
import subprocess
import sys
import time
from pathlib import Path


def survive(mark: Path) -> None:
    time.sleep(3)
    mark.write_text("", encoding="utf-8")


if len(sys.argv) > 1:  # the process it starts
    survive(Path(sys.argv[1]))
else:
    out = Path(json.load(sys.stdin)["out"])
    subprocess.Popen([sys.executable, "-I", __file__, str(out / "grandchild-survived")])
    (out / "started").write_text("", encoding="utf-8")
    survive(out / "child-survived")
