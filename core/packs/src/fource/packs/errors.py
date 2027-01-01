from collections.abc import Sequence

from fource.common import FourceError


class _Listed(FourceError):
    """A refusal that lists every problem, one per line."""

    status = 422

    def __init__(self, problems: Sequence[str]) -> None:
        super().__init__("\n".join(problems))
        self.problems = tuple(problems)


class PackUnreadable(_Listed):
    """A pack file that can't be read safely."""

    code = "pack_unreadable"


class PackInvalid(_Listed):
    """A pack that was read but breaks the specs."""

    code = "pack_invalid"


class PackVersionConflict(FourceError):
    """An installed version offered again with other content."""

    code = "pack_version_conflict"
    status = 409


class PackSignatureConflict(FourceError):
    """A signature block other than the one an installed version already has."""

    code = "pack_signature_conflict"
    status = 409


class PackNotFound(FourceError):
    """No such pack installed in this organisation."""

    code = "pack_not_found"
    status = 404
