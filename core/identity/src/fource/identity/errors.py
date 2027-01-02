from fource.common import FourceError


class InvalidCredentials(FourceError):
    code = "invalid_credentials"
    status = 401


class AccountLocked(FourceError):
    code = "account_locked"
    status = 423


class NotAuthenticated(FourceError):
    code = "not_authenticated"
    status = 401


class WeakPassword(FourceError):
    code = "weak_password"
    status = 422


class InvalidEmail(FourceError):
    code = "invalid_email"
    status = 422


class EmailTaken(FourceError):
    code = "email_taken"
    status = 409


class InvalidDisplayName(FourceError):
    code = "validation_failed"
    status = 422


class SetupDone(FourceError):
    code = "setup_done"
    status = 409


class SetupCodeWrong(FourceError):
    code = "setup_code_wrong"
    status = 403


class SetupNeeded(FourceError):
    code = "setup_needed"
    status = 409


class SignupClosed(FourceError):
    code = "signup_closed"
    status = 403


class Forbidden(FourceError):
    """Signed in, but without a role the request accepts; the answer names each that would do."""

    code = "forbidden"
    status = 403

    def __init__(self, message: str, *, role: str) -> None:
        super().__init__(message)
        self.role = role


class LastAdmin(FourceError):
    code = "last_admin"
    status = 409


class UserNotFound(FourceError):
    code = "not_found"
    status = 404
