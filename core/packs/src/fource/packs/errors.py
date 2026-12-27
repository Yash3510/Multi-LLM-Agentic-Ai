from collections.abc import Sequence

from fource.common import FourceError


class PackUnreadable(FourceError):
    """A pack file that can't be read safely, with every problem on its own line."""

    code = "pack_unreadable"
    status = 422

    def __init__(self, problems: Sequence[str]) -> None:
        super().__init__("\n".join(problems))
        self.problems = tuple(problems)
