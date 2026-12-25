"""The setup code on the console (ADR-0048, point 2): `fource-server setup-code` prints it
alone, while setup is open. It only reads: the code is derived from the organisation's id and
FOURCE_SECRET_KEY, and never stored."""

import asyncio
import sys

from sqlalchemy.exc import OperationalError, ProgrammingError

from fource.common import Settings
from fource.db import Database, column_missing, table_missing
from fource.identity import SetupDone, setup_code, setup_open
from fource.server.errors import SetupIncomplete
from fource.server.loops import asyncio_loop_factory

_NOT_MIGRATED = "The database isn't set up yet: run `just migrate` first."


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
    except (OperationalError, ProgrammingError) as error:
        # Not migrated (a table or column missing), or else only the error's class: its text
        # can quote the statement or the connection.
        missing = table_missing(error) or column_missing(error)
        problem = f"Could not read the database: {type(error).__name__}."
        print(_NOT_MIGRATED if missing else problem, file=sys.stderr)
        return 1
    print(code)
    return 0
