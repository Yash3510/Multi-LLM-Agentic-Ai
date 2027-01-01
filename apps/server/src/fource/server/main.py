from collections.abc import AsyncGenerator
from contextlib import AsyncExitStack, asynccontextmanager

from fastapi import FastAPI
from sqlalchemy import text

from fource.common import FourceError, Settings
from fource.db import APP_ROLE, Database
from fource.knowledge import Scanner, open_scanner
from fource.live import Live, open_live
from fource.models import Gateway, open_gateway
from fource.packs import PackChecks
from fource.server.errors import install_error_handlers
from fource.server.routes import admin, auth, first_run, health, knowledge
from fource.server.routes import models as model_list
from fource.server.routes import packs as pack_routes
from fource.storage import Storage, open_storage

VERSION = "0.1.0"


class UnsafeDatabaseRole(FourceError):
    code = "unsafe_database_role"
    status = 500


def refuse_a_bypassing_role(role: str, *, bypasses: bool) -> None:
    """A superuser or BYPASSRLS role ignores row-level security, so a server connected as one
    (the owner, through a wrong FOURCE_DATABASE_URL) would silently lose the isolation between
    organisations. The owner of any table under row-level security, or a member of the owning
    role (a NOINHERIT member too: it can SET ROLE to it), is refused as well, even when it is
    neither: as owner it could remove a table's forced row-level security or switch the
    ledger's trigger off. Refuse to start instead. The message names the role, never the URL."""
    if bypasses:
        raise UnsafeDatabaseRole(
            f"The database role '{role}' is a superuser, bypasses row-level security, or owns "
            "tables under row-level security (or is a member of a role that does), which would "
            "switch off the isolation between organisations and the ledger's protection. "
            f"Connect 4CE as {APP_ROLE} through FOURCE_DATABASE_URL."
        )


# MEMBER, not USAGE: a NOINHERIT member of the owner can still SET ROLE to it. Any table under
# row-level security counts, since its owner can switch the policy off; on an unmigrated
# database there is none, so the ownership part is then false.
_ROLE_QUERY = text(
    "SELECT current_user,"
    " rolsuper OR rolbypassrls OR EXISTS (SELECT 1 FROM pg_class"
    " WHERE relrowsecurity AND pg_has_role(current_user, relowner, 'MEMBER'))"
    " FROM pg_roles WHERE rolname = current_user"
)


async def check_database_role(database: Database) -> None:
    """On PostgreSQL, asks the server's own role whether it is a superuser, bypasses row-level
    security or owns (or is a member of the role that owns) a table under row-level security.
    SQLite has no roles. The worker runs the same check."""
    if database.engine.dialect.name != "postgresql":
        return
    async with database.engine.connect() as connection:
        row = (await connection.execute(_ROLE_QUERY)).one()
    refuse_a_bypassing_role(row[0], bypasses=row[1])


def create_app(
    settings: Settings,
    *,
    live: Live | None = None,
    storage: Storage | None = None,
    models: Gateway | None = None,
    scanner: Scanner | None = None,
    packs: PackChecks | None = None,
) -> FastAPI:
    """The 4CE API. The engine, the live store (Redis when FOURCE_REDIS_URL is set, else this
    process's own), the file store (FOURCE_STORAGE) and the model gateway
    (FOURCE_MODEL_SERVER_URL) are created here and closed on shutdown. So is the malware scanner
    (FOURCE_KNOWLEDGE_SCANNER), which holds nothing open. What activating a pack is checked
    with (`packs`) refuses every activation unless one is passed. Tests may pass their own `live`,
    `storage`, `models`, `scanner` and `packs`. On PostgreSQL the lifespan connects at start-up to
    check the role (not a superuser, not BYPASSRLS, not the owner of a table under row-level
    security), so an unreachable database fails start-up.

    The Swagger and ReDoc pages are off: they load assets from a CDN, and 4CE runs offline.
    """
    database = Database(settings.database_url.get_secret_value())
    redis_url = None if settings.redis_url is None else settings.redis_url.get_secret_value()
    store = live if live is not None else open_live(redis_url)
    files = storage if storage is not None else open_storage(settings)
    gateway = models if models is not None else open_gateway(settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
        # Closed in reverse order, each even if one before it fails: the engine last.
        async with AsyncExitStack() as closing:
            closing.push_async_callback(database.dispose)
            closing.push_async_callback(gateway.close)
            closing.push_async_callback(files.close)
            closing.push_async_callback(store.close)
            await check_database_role(database)
            yield

    app = FastAPI(
        title="4CE",
        version=VERSION,
        lifespan=lifespan,
        openapi_url="/api/openapi.json",
        docs_url=None,
        redoc_url=None,
    )
    app.state.settings = settings
    app.state.database = database
    app.state.live = store
    app.state.storage = files
    app.state.models = gateway
    app.state.scanner = scanner if scanner is not None else open_scanner(settings)
    app.state.packs = packs if packs is not None else PackChecks()
    install_error_handlers(app)
    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(first_run.router)
    app.include_router(admin.router)
    app.include_router(model_list.router)
    app.include_router(knowledge.router)
    app.include_router(pack_routes.router)
    return app


def app_factory() -> FastAPI:
    """What Uvicorn calls: settings from the environment and .env."""
    return create_app(Settings())
