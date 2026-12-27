import re
from ipaddress import AddressValueError, IPv6Address
from pathlib import Path
from typing import Literal, Self
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

MIN_SECRET_LENGTH = 32
_BUCKET = re.compile(r"[a-z0-9][a-z0-9-]{1,61}[a-z0-9]")
# A host label that is not all digits, as botocore requires of a region (validate_region_name).
_REGION = re.compile(r"(?![0-9]+$)[a-z0-9](?:[a-z0-9-]{0,30}[a-z0-9])?")
_HOST = re.compile(r"((?!-)[a-z0-9-]{1,63}(?<!-)\.)*(?!-)[a-z0-9-]{1,63}(?<!-)\.?")


def _plain_http_url(value: str, *, path_allowed: bool) -> bool:
    """http:// or https:// with a host and an optional port (and path, if allowed); never a
    user, password, query or fragment, which would hide credentials or change the request.
    Only printable ASCII with no space: urlsplit strips control characters and leading spaces
    and folds look-alike letters, so the value it parses would not be the value that was set."""
    if not (value.isascii() and value.isprintable()) or any(c in value for c in " ?#"):
        return False
    try:
        parts = urlsplit(value)
        port = parts.port  # raises ValueError when it isn't a number from 0 to 65535
    except ValueError:
        return False
    if parts.scheme not in ("http", "https") or not parts.hostname or port == 0:
        return False
    if parts.username is not None or parts.password is not None:
        return False
    if parts.query or parts.fragment:
        return False
    return path_allowed or parts.path in ("", "/")


def _s3_host(url: str) -> bool:
    """Whether botocore takes the URL's host: letters, digits and hyphens between dots, or an
    IPv6 address (utils.is_valid_endpoint_url). It refuses any other host only when the client
    is made, with a message that holds the URL. A bracketed host must be a plain IPv6 address:
    botocore also refuses a zone id (`%`) with unusual characters and the IPvFuture form."""
    host = urlsplit(url).hostname or ""
    if ":" in host:
        try:
            IPv6Address(host)
        except AddressValueError:
            return False
        return "%" not in host
    return len(host) <= 255 and _HOST.fullmatch(host) is not None


class Settings(BaseSettings):
    """4CE's configuration, read from `FOURCE_*` environment variables or a local `.env`.

    Anything that holds a credential is a `SecretStr`, so it never shows up in logs or reprs.
    `Field(default=...)` marks a value as required, but set by the environment, not the caller.
    """

    model_config = SettingsConfigDict(
        env_prefix="FOURCE_", env_file=".env", extra="ignore", hide_input_in_errors=True
    )

    secret_key: SecretStr = Field(default=...)
    database_url: SecretStr = SecretStr("sqlite+aiosqlite:///data/fource.db")
    database_admin_url: SecretStr | None = None
    org: str = "default"
    token_ttl_minutes: int = Field(default=480, gt=0)
    redis_url: SecretStr | None = None
    storage: Literal["local", "s3"] = "local"
    storage_max_file_mb: int = Field(default=512, gt=0, le=65_536)
    knowledge_max_file_mb: int = Field(default=50, gt=0, le=65_536)  # one document
    knowledge_max_pages: int = Field(default=2000, ge=1, le=100_000)  # one document
    knowledge_parse_seconds: int = Field(default=600, ge=10, le=3600)  # to read one document
    # The other PDF reader is the fallback, where it is set up: PyMuPDF's is a program apart.
    knowledge_pdf_reader: Literal["pypdfium2", "pymupdf"] = "pypdfium2"
    knowledge_pdf_helper: Path | None = None  # that program, for pymupdf
    # The vision model that reads a page with no text (OCR); unset, such a document fails.
    knowledge_ocr_model: str | None = None
    knowledge_ocr_max_pages: int = Field(default=200, ge=0, le=100_000)  # one document; 0: no cap
    knowledge_ocr_page_seconds: int = Field(default=120, ge=10, le=600)  # one page's model call
    knowledge_ocr_image_px: int = Field(default=1600, ge=256, le=2048)  # a page image's long side
    knowledge_scanner: Literal["clamav", "none"] = "clamav"  # none: files are not scanned
    clamav_host: str = "localhost"
    clamav_port: int = Field(default=3310, gt=0, le=65_535)
    clamav_timeout_seconds: int = Field(default=120, ge=90, le=3600)  # above clamd's MaxScanTime
    clamav_max_mb: int = Field(default=100, gt=0, le=65_536)  # clamd's StreamMaxLength
    s3_endpoint: str | None = None
    s3_access_key: str | None = None
    s3_secret_key: SecretStr | None = None
    s3_bucket: str = "fource"
    s3_region: str = "us-east-1"
    data_dir: Path = Path("data")
    ledger_key_file: Path | None = None
    ledger_checkpoint_minutes: int | None = Field(default=None, gt=0, le=525_600)  # a year
    signin_attempts_per_minute: int = Field(default=30, gt=0)
    signup: Literal["approval", "off"] = "approval"
    model_server_url: str | None = None
    model_server_api_key: SecretStr | None = None
    model_timeout_seconds: int = Field(default=300, gt=0, le=3600)
    model_server_kind: Literal["auto", "llamacpp", "ollama", "vllm", "lmstudio", "generic"] = "auto"
    model_concurrency: int = Field(default=4, ge=1, le=64)
    offline: bool = True

    @field_validator("secret_key")
    @classmethod
    def _long_enough(cls, value: SecretStr) -> SecretStr:
        if len(value.get_secret_value()) < MIN_SECRET_LENGTH:
            raise ValueError(f"FOURCE_SECRET_KEY must be at least {MIN_SECRET_LENGTH} characters")
        return value

    # What looks like a file path is refused by the worker, with the gateway's own rule: this
    # package imports no other of 4CE's.
    @field_validator("knowledge_ocr_model")
    @classmethod
    def _a_plain_model_id(cls, value: str | None) -> str | None:
        if value is not None and not (
            0 < len(value) <= 200 and value.isprintable() and value == value.strip()
        ):
            raise ValueError(
                "FOURCE_KNOWLEDGE_OCR_MODEL is 1 to 200 printable characters with no space at "
                "either end; leave it unset for no OCR"
            )
        return value

    @field_validator("clamav_host")
    @classmethod
    def _host_name(cls, value: str) -> str:
        if len(value) > 255 or not _HOST.fullmatch(value):
            raise ValueError(
                "FOURCE_CLAMAV_HOST is a host name or an IPv4 address: lower-case letters, "
                "digits and hyphens between dots"
            )
        return value

    @field_validator("s3_endpoint")
    @classmethod
    def _plain_endpoint(cls, value: str | None) -> str | None:
        if value is not None and not (
            _plain_http_url(value, path_allowed=False) and _s3_host(value)
        ):
            raise ValueError(
                "FOURCE_S3_ENDPOINT is http:// or https://, a host and an optional port, "
                "with no path, user, query or fragment; the host is letters, digits and "
                "hyphens between dots, or an IPv6 address"
            )
        return value

    @field_validator("s3_bucket")
    @classmethod
    def _bucket_name(cls, value: str) -> str:
        if not _BUCKET.fullmatch(value):
            raise ValueError(
                "FOURCE_S3_BUCKET is 3 to 63 lower-case letters, digits and hyphens, "
                "starting and ending with a letter or digit"
            )
        return value

    @field_validator("s3_region")
    @classmethod
    def _region_name(cls, value: str) -> str:
        if not _REGION.fullmatch(value):
            raise ValueError(
                "FOURCE_S3_REGION is 1 to 32 lower-case letters, digits and hyphens, starting "
                "and ending with a letter or digit, and not all digits"
            )
        return value

    @field_validator("model_server_url")
    @classmethod
    def _plain_model_url(cls, value: str | None) -> str | None:
        if value is not None and not _plain_http_url(value, path_allowed=True):
            raise ValueError(
                "FOURCE_MODEL_SERVER_URL is http:// or https://, a host, an optional port and "
                "path (such as http://localhost:1234/v1), with no user, query or fragment"
            )
        return value

    @field_validator("model_server_api_key")
    @classmethod
    def _sendable_key(cls, value: SecretStr | None) -> SecretStr | None:
        # A key with a line break or a control character can't go into a header: every request
        # would fail with an httpx error whose text quotes the header, key included.
        key = None if value is None else value.get_secret_value()
        if key is not None and not (
            0 < len(key) <= 4096 and key.isascii() and key.isprintable() and key == key.strip()
        ):
            raise ValueError(
                "FOURCE_MODEL_SERVER_API_KEY is 1 to 4096 printable ASCII characters with no "
                "space at either end; leave it unset for a server without a key"
            )
        return value

    @model_validator(mode="after")
    def _a_document_fits(self) -> Self:
        caps = {"FOURCE_STORAGE_MAX_FILE_MB": self.storage_max_file_mb}
        if self.knowledge_scanner == "clamav":
            caps["FOURCE_CLAMAV_MAX_MB"] = self.clamav_max_mb
        if "knowledge_max_file_mb" not in self.model_fields_set:
            # The default follows a smaller cap, so a server that capped its files before
            # documents had a limit of their own still starts.
            self.knowledge_max_file_mb = min(self.knowledge_max_file_mb, *caps.values())
            return self
        for name, cap in caps.items():
            if self.knowledge_max_file_mb > cap:
                raise ValueError(f"FOURCE_KNOWLEDGE_MAX_FILE_MB may not be above {name}")
        return self

    @model_validator(mode="after")
    def _the_pdf_helper_is_there(self) -> Self:
        helper = self.knowledge_pdf_helper
        if helper is not None and not helper.is_file():
            raise ValueError("FOURCE_KNOWLEDGE_PDF_HELPER names no file")
        if self.knowledge_pdf_reader == "pymupdf" and helper is None:
            raise ValueError(
                "FOURCE_KNOWLEDGE_PDF_READER=pymupdf needs FOURCE_KNOWLEDGE_PDF_HELPER"
            )
        return self

    @model_validator(mode="after")
    def _s3_is_complete(self) -> Self:
        if self.storage == "s3":
            secret = self.s3_secret_key.get_secret_value() if self.s3_secret_key else None
            given = {
                "FOURCE_S3_ENDPOINT": self.s3_endpoint,
                "FOURCE_S3_ACCESS_KEY": self.s3_access_key,
                "FOURCE_S3_SECRET_KEY": secret,
            }
            # A blank value, as a container environment can leave one, is a missing key.
            missing = [name for name, value in given.items() if not value or not value.strip()]
            if missing:
                raise ValueError(f"FOURCE_STORAGE=s3 needs {', '.join(missing)}")
        return self
