"""The setup code on the console (ADR-0048, point 2): `fource-server setup-code` prints it
alone, and `serve` prints it once before it starts, while setup is open. Neither writes a row: the
code is derived from the organisation's id and FOURCE_SECRET_KEY, and never stored."""

import asyncio
import sys

from sqlalchemy.exc import DBAPIError, SQLAlchemyError

from fource.common import Settings
from fource.db import Database, column_missing, table_missing
from fource.identity import SetupDone, setup_code, setup_open
from fource.server.errors import SetupIncomplete
from fource.server.loops import asyncio_loop_factory

_NOT_MIGRATED = "The database isn't set up yet: run `just migrate` first."
# How long serve waits for the code before it starts without it: far longer than a database that
# answers needs, and short beside a driver's connect timeout.
_SERVE_WAIT_SECONDS = 5.0


async def _open_setup_code(settings: Settings) -> str:
    """FOURCE_ORG's setup code while the organisation has no user at all. SetupDone once setup
    is closed, and SetupIncomplete without the organisation."""
    database = Database(settings.database_url.get_secret_value())
    try:
        org_id = await database.org_id(settings.org)
        if org_id is None:
            raise SetupIncomplete(_NOT_MIGRATED)
        async with database.org_session(org_id) as session:
            if not await setup_open(session):
                raise SetupDone("Setup is closed: this server already has an account.")
    finally:
        await database.dispose()
    return setup_code(settings.secret_key.get_secret_value(), org_id)


def print_setup_code(settings: Settings) -> int:
    """The code alone on stdout, so a script can capture it. Otherwise one line on stderr
    saying why, and exit 1."""
    try:
        code = asyncio.run(_open_setup_code(settings), loop_factory=asyncio_loop_factory())
    except (SetupDone, SetupIncomplete) as refusal:
        print(refusal.message, file=sys.stderr)
        return 1
    except (SQLAlchemyError, OSError) as error:  # OSError: a SQLite folder it may not create
        # Not migrated (a table or column missing), or else only the error's class: its text
        # can quote the statement or the connection.
        missing = isinstance(error, DBAPIError) and (table_missing(error) or column_missing(error))
        problem = f"Could not read the database: {type(error).__name__}."
        print(_NOT_MIGRATED if missing else problem, file=sys.stderr)
        return 1
    print(code)
    return 0


def show_setup_code(settings: Settings) -> None:
    """For `serve`, before Uvicorn starts: one line on stdout with the code while setup is open,
    and nothing otherwise. Never through logging, which may be shipped elsewhere. A database it
    can't read, or that doesn't answer in time, stops nothing: the server reports its database
    itself once it starts."""
    work = asyncio.wait_for(_open_setup_code(settings), _SERVE_WAIT_SECONDS)
    try:
        code = asyncio.run(work, loop_factory=asyncio_loop_factory())
    except (SetupDone, SetupIncomplete, SQLAlchemyError, OSError):  # TimeoutError is an OSError
        return
    # Flushed: stdout piped to a journal or `docker logs` holds a line until its buffer fills.
    print(
        f"This server has no account yet. Open it in a browser and enter this setup code: {code}",
        flush=True,
    )
