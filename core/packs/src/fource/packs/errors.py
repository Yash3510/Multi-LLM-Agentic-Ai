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


class PackVersionNotFound(FourceError):
    """The pack is installed, but not that version of it."""

    code = "pack_version_not_found"
    status = 404


class PackNotSigned(FourceError):
    """Signatures that are missing or can't be checked."""

    code = "pack_not_signed"
    status = 409


class PackVersionActive(FourceError):
    """Another version of the pack is the active one."""

    code = "pack_version_active"
    status = 409


class PackAltered(FourceError):
    """Stored files or columns that are no longer what was installed."""

    code = "pack_altered"
    status = 409


class PackRulesNotApproved(FourceError):
    """A rule pack that names no approver."""

    code = "pack_rules_not_approved"
    status = 409


class PackTestsCannotRun(FourceError):
    """Content whose tests nothing can run, or that gave no result. Never a pass."""

    code = "pack_tests_cannot_run"
    status = 409


class PackTestsFailed(FourceError):
    code = "pack_tests_failed"
    status = 409


class PackNeeds(FourceError):
    """A dependency that isn't active at a version in its range."""

    code = "pack_needs"
    status = 409


class PackNeededBy(FourceError):
    """A pack that an active pack depends on, so it can't be turned off."""

    code = "pack_needed_by"
    status = 409
