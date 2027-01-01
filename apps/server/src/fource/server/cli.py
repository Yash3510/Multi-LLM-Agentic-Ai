"""The fource-server command: serve, worker, migrate, create-user, approve-user, setup-code,
ledger, models, packs."""

import argparse
import asyncio
import getpass
import ipaddress
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

import uvicorn
from sqlalchemy.exc import OperationalError, ProgrammingError
from sqlalchemy.ext.asyncio import AsyncSession

from fource.common import FourceError, Settings
from fource.db import Database, column_missing, table_missing
from fource.identity import Role, UserNotFound, add_user, set_roles, user_by_email
from fource.live import check_redis_url
from fource.models import ModelInfo, open_gateway
from fource.packs import install_pack, installed_versions, load_pack
from fource.server import ledger_commands
from fource.server.loops import asyncio_loop_factory, uvicorn_loop
from fource.server.migrate import migration_url, upgrade
from fource.server.setup_commands import print_setup_code, show_setup_code
from fource.server.worker import run_worker
from fource.storage import StorageUnavailable, open_storage


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="fource-server", description="Run and manage 4CE.")
    commands = parser.add_subparsers(dest="command", required=True)
    serve = commands.add_parser("serve", help="run the API server")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8000)
    serve.add_argument("--reload", action="store_true", help="restart when code changes")
    serve.add_argument(
        "--forwarded-allow-ips",
        metavar="IPS",
        help="comma-separated addresses of the proxies whose X-Forwarded-For is trusted "
        "(default: none, so every client shares one sign-in count); never * or 0.0.0.0/0",
    )
    work = commands.add_parser("worker", help="run queued jobs until stopped")
    work.add_argument(
        "--once",
        action="store_true",
        help="run the due jobs, then exit (1 if an attempt or an organisation's pass failed)",
    )
    commands.add_parser("migrate", help="bring the database schema up to date")
    commands.add_parser("models", help="show the model server's kind and the models it serves")
    create = commands.add_parser("create-user", help="add a user; asks for the password")
    create.add_argument("email")
    create.add_argument(
        "--role", action="append", required=True, choices=[role.value for role in Role]
    )
    create.add_argument("--name", default="")
    create.add_argument(
        "--replace-waiting",
        action="store_true",
        help="if the email's account is still waiting for approval (no role), give it this "
        "password, these roles and this name instead of refusing",
    )
    approve = commands.add_parser(
        "approve-user", help="set an account's roles: approve a sign-up or change anyone's"
    )
    approve.add_argument("email")
    approve.add_argument(
        "--role", action="append", required=True, choices=[role.value for role in Role]
    )
    commands.add_parser(
        "setup-code", help="print the setup code while the server has no account yet"
    )
    ledger = commands.add_parser("ledger", help="sign and check the evidence ledger")
    actions = ledger.add_subparsers(dest="action", required=True)
    actions.add_parser("keygen", help="create the installation's signing key")
    sign = actions.add_parser("checkpoint", help="sign the chain head and save the checkpoint")
    sign.add_argument("--org", help="organisation slug (default: FOURCE_ORG)")
    sign.add_argument("--out", type=Path, help="folder for the checkpoint file")
    check = actions.add_parser("verify", help="check the chain and its checkpoints")
    check.add_argument("--org", help="organisation slug (default: FOURCE_ORG)")
    check.add_argument("--public-key", type=Path, help="the installation's public key file")
    check.add_argument("--checkpoints", type=Path, help="folder of checkpoint files")
    packs = commands.add_parser("packs", help="install and list packs")
    packed = packs.add_subparsers(dest="action", required=True)
    install = packed.add_parser("install", help="install the pack in a folder on this machine")
    install.add_argument("folder", type=Path)
    packed.add_parser("list", help="show the installed versions and which are active")
    return parser


def _trusted_proxies(text: str) -> list[str] | None:
    """The addresses named after --forwarded-allow-ips, or None for a list that would let a
    client choose its own address: Uvicorn takes the left-most entry of X-Forwarded-For when
    every peer is trusted, and that entry is the one the client wrote. A network of prefix
    length 0 (0.0.0.0/0, ::/0) trusts every peer, just as * does."""
    proxies = [item.strip() for item in text.split(",")]
    if not all(proxies) or "*" in proxies or any(_every_address(item) for item in proxies):
        return None
    return proxies


def _every_address(item: str) -> bool:
    try:
        return ipaddress.ip_network(item, strict=False).prefixlen == 0
    except ValueError:
        return False  # an address, or a name Uvicorn compares as text


async def _ready_bucket(settings: Settings) -> str:
    """Creates the S3 bucket when it is missing (ADR-0044: only here, never at start-up)."""
    from fource.storage import S3Blobs  # imports boto3, so only with FOURCE_STORAGE=s3

    storage = open_storage(settings)
    try:
        if not isinstance(storage.blobs, S3Blobs):
            return ""
        created = await storage.blobs.create_bucket()
    finally:
        await storage.close()
    verb = "Created" if created else "Found"
    return f"{verb} the bucket {settings.s3_bucket}."


def _ledger(settings: Settings, args: argparse.Namespace) -> int:
    if args.action == "keygen":
        return ledger_commands.keygen(settings)
    slug: str = args.org or settings.org
    if args.action == "checkpoint":
        work = ledger_commands.make_checkpoint(settings, slug, args.out)
    else:
        work = ledger_commands.verify(settings, slug, args.public_key, args.checkpoints)
    return asyncio.run(work, loop_factory=asyncio_loop_factory())


_NOT_MIGRATED = "The database isn't set up yet: run `just migrate` first."


async def _in_org(settings: Settings, work: Callable[[AsyncSession], Awaitable[str]]) -> int:
    """Runs `work` in an organisation session of FOURCE_ORG and prints the line it returns once
    the session has committed. A refusal is one line printed and exit 1, and so is a database
    error: not migrated (a table or column missing), or else only the error's class, since its
    text can quote the statement or the connection."""
    database = Database(settings.database_url.get_secret_value())
    try:
        org_id = await database.org_id(settings.org)
        if org_id is None:
            print(_NOT_MIGRATED)
            return 1
        async with database.org_session(org_id) as session:
            done = await work(session)
        print(done)
        return 0
    except FourceError as error:
        print(error.message)
        return 1
    except (OperationalError, ProgrammingError) as error:
        missing = table_missing(error) or column_missing(error)
        print(_NOT_MIGRATED if missing else f"Could not read the database: {type(error).__name__}.")
        return 1
    finally:
        await database.dispose()


async def _create_user(
    settings: Settings, email: str, roles: list[str], name: str, replace_waiting: bool
) -> int:
    """Asks for the password twice, then adds the user or, with --replace-waiting, takes over
    the email's waiting account (ADR-0048, point 11)."""
    first = getpass.getpass("Password: ")
    if getpass.getpass("Again: ") != first:
        print("The passwords don't match; nothing was created.")
        return 1

    async def create(session: AsyncSession) -> str:
        user, taken_over = await add_user(
            session,
            email=email,
            password=first,
            roles=roles,
            display_name=name,
            replace_waiting=replace_waiting,
        )
        done = "Took over the waiting account" if taken_over else "Created"
        return f"{done} {user.email} ({', '.join(user.roles)})."

    return await _in_org(settings, create)


async def _approve_user(settings: Settings, email: str, roles: list[str]) -> int:
    """Sets the roles of the account with this email, as the system: the command line has no
    acting Admin (ADR-0048, point 9)."""

    async def approve(session: AsyncSession) -> str:
        user = await user_by_email(session, email)
        if user is None:
            raise UserNotFound("No account has that email.")
        changed, _ = await set_roles(session, user.id, roles, by=None)
        return f"{changed.email} now has the roles {', '.join(changed.roles)}."

    return await _in_org(settings, approve)


async def _install_pack(settings: Settings, folder: Path) -> int:
    """Installs the pack in `folder` in FOURCE_ORG, as the system. The folder is read and
    checked first, so a bad one is refused without waiting on the database."""
    try:
        pack = load_pack(folder)
    except FourceError as error:  # one line for each problem
        print(error.message)
        return 1

    async def install(session: AsyncSession) -> str:
        done = await install_pack(session, pack, by=None)
        named = f"{done.version.pack_id} {done.version.version}"
        if done.change == "new":
            return f"Installed {named} (sha256 {done.version.sha256[:12]})."
        if done.change == "signatures":
            whose = " and ".join(f"{role}'s" for role in done.added)
            plural = "s" if len(done.added) > 1 else ""
            return f"Added the {whose} signature{plural} to {named}."
        return f"{named} is already installed."

    return await _in_org(settings, install)


async def _list_packs(settings: Settings) -> int:
    async def listed(session: AsyncSession) -> str:
        lines = [
            "  ".join(
                [
                    row.pack_id,
                    row.version,
                    "active" if row.active else "inactive",
                    row.sha256[:12],
                ]
            )
            for row in await installed_versions(session)
        ]
        return "\n".join(lines) or "No pack is installed."

    return await _in_org(settings, listed)


def _described(info: ModelInfo) -> str:
    """One served model on one line: its id, the context a request gets, and what the server
    says it can do."""
    context = "unknown" if info.context_tokens is None else str(info.context_tokens)
    said = (
        ("vision", info.vision),
        ("embeddings", info.embedding),
        ("thinking", info.thinking),
        ("not loaded", info.loaded is False),
    )
    return "  ".join([info.id, f"context {context}", *(name for name, yes in said if yes)])


async def _models(settings: Settings) -> int:
    gateway = open_gateway(settings)
    try:
        if not gateway.configured:
            print(
                "No model server is configured: set FOURCE_MODEL_SERVER_URL "
                "(Bionic: http://localhost:1234/v1)."
            )
            return 1
        try:
            served = await gateway.models()
        except FourceError as error:  # the message never carries the URL, the key or an id
            print(error.message)
            return 1
        if gateway.kind is not None:
            print(f"Server kind: {gateway.kind}")
        for info in served:
            print(_described(info))
        if not served:
            print("The model server serves no models yet.")
        return 0
    finally:
        await gateway.close()


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    settings = Settings()
    if args.command == "serve":
        if settings.redis_url is not None:
            try:
                check_redis_url(settings.redis_url.get_secret_value())
            except ValueError as error:  # the message never quotes the URL
                print(error)
                return 1
        trust: dict[str, Any] = {"proxy_headers": False}
        if args.forwarded_allow_ips is not None:
            proxies = _trusted_proxies(args.forwarded_allow_ips)
            if proxies is None:
                print(
                    "--forwarded-allow-ips takes the addresses of your proxies, separated by "
                    "commas, and never * or a network of every address (0.0.0.0/0, ::/0): with "
                    "those a client could choose its own address."
                )
                return 1
            trust = {"proxy_headers": True, "forwarded_allow_ips": proxies}
        # In the command's own process, so the restarts of --reload don't print it again.
        show_setup_code(settings)
        uvicorn.run(
            "fource.server.main:app_factory",
            factory=True,
            host=args.host,
            port=args.port,
            reload=args.reload,
            loop=uvicorn_loop(),
            **trust,
        )
        return 0
    if args.command == "worker":
        try:
            return asyncio.run(
                run_worker(settings, once=args.once), loop_factory=asyncio_loop_factory()
            )
        except (KeyboardInterrupt, asyncio.CancelledError):  # a second signal, or Windows
            print("Stopped.")
            return 130
    if args.command == "ledger":
        return _ledger(settings, args)
    if args.command == "packs":
        work = (
            _install_pack(settings, args.folder)
            if args.action == "install"
            else _list_packs(settings)
        )
        return asyncio.run(work, loop_factory=asyncio_loop_factory())
    if args.command == "setup-code":
        return print_setup_code(settings)
    if args.command == "models":
        return asyncio.run(_models(settings), loop_factory=asyncio_loop_factory())
    if args.command == "migrate":
        upgrade(migration_url(settings))
        print("The database is up to date.")
        if settings.storage == "s3":
            try:
                print(asyncio.run(_ready_bucket(settings), loop_factory=asyncio_loop_factory()))
            except StorageUnavailable as error:
                print(error.message)
                return 1
        return 0
    if args.command == "approve-user":
        return asyncio.run(
            _approve_user(settings, args.email, args.role), loop_factory=asyncio_loop_factory()
        )
    return asyncio.run(
        _create_user(settings, args.email, args.role, args.name, args.replace_waiting),
        loop_factory=asyncio_loop_factory(),
    )
