"""Installed packs: every approved account reads them, and an Admin or a Pack Approver turns
one on or off. Installing is the command line's."""

from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from fource.identity import Role
from fource.packs import MAY_ACTIVATE, activate_pack, list_packs, pack_detail, retire_pack
from fource.server.deps import Approved, Auth, database_of, pack_checks_of, requires_any
from fource.server.errors import declared
from fource.server.routes.auth import migrated

router = APIRouter(prefix="/api/packs", tags=["packs"])
Activator = Annotated[Auth, Depends(requires_any(*MAY_ACTIVATE))]


class PackDependencyOut(BaseModel):
    id: str
    version: str  # a range


class PackSubjectOut(BaseModel):
    id: str
    label: str


class PackRoleOut(BaseModel):
    id: str
    label: str
    core_role: Role


class PackSignatureOut(BaseModel):
    key: str
    signed_at: str


class PackSignaturesOut(BaseModel):
    author: PackSignatureOut | None
    approver: PackSignatureOut | None


class PackTestsOut(BaseModel):
    total: int  # the rule packs' tests
    state: Literal["none", "not_run", "passed"]


class PackOut(BaseModel):
    """One installed pack, as its active version says it, or its newest when none is active."""

    id: str
    title: str
    summary: str
    kind: Literal["sector", "cross"]
    risk_tier: int
    version: str
    active: bool
    versions_installed: int
    depends: list[PackDependencyOut]
    locale: str  # the language of the labels
    subjects: list[PackSubjectOut]
    roles: list[PackRoleOut]
    signatures: PackSignaturesOut
    verified: bool  # whether the signatures were checked
    tests: PackTestsOut


class PackList(BaseModel):
    packs: list[PackOut]
    may_activate: bool


class PackRuleOut(BaseModel):
    id: str  # local to its rule pack
    type: str
    parameter: str
    clauses: list[str]  # every clause its outcomes name


class RulePackOut(BaseModel):
    id: str  # namespaced
    title: str
    effective_from: str
    approved: bool  # whether it names an approver
    missing_reading: str
    tests: int
    rules: list[PackRuleOut]


class PackVersionOut(BaseModel):
    version: str
    sha256: str
    installed_at: datetime
    ledger: int | None  # the number of the entry that installed it
    active: bool


class PackDetailOut(PackOut):
    """One pack in full."""

    locales: list[str]
    min_profile: str | None
    sha256: str
    rule_packs: list[RulePackOut]
    versions: list[PackVersionOut]  # newest first


class SetActiveIn(BaseModel):
    active: bool
    # Which installed version to turn on, the newest when null. Turning a pack off takes none.
    version: str | None = Field(
        default=None, pattern=r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$"
    )


class SetActiveOut(BaseModel):
    """The pack after the change, and the number of the ledger entry it wrote: null when it
    already was as asked, so nothing was written."""

    pack: PackOut
    ledger: int | None


@router.get("", response_model=PackList, responses=declared(401, 403, 503))
async def list_packs_route(auth: Approved, request: Request) -> PackList:
    """The organisation's installed packs, by id."""
    with migrated():
        async with database_of(request).org_session(auth.payload.org_id) as session:
            found = await list_packs(session)
    return PackList(
        packs=[PackOut.model_validate(each, from_attributes=True) for each in found],
        may_activate=any(role in auth.user.roles for role in MAY_ACTIVATE),
    )


@router.get("/{pack_id}", response_model=PackDetailOut, responses=declared(401, 403, 404, 422, 503))
async def view_pack_route(pack_id: str, auth: Approved, request: Request) -> PackDetailOut:
    """One installed pack, with its rule packs and versions."""
    with migrated():
        async with database_of(request).org_session(auth.payload.org_id) as session:
            found = await pack_detail(session, pack_id)
    return PackDetailOut.model_validate(found, from_attributes=True)


@router.patch(
    "/{pack_id}",
    response_model=SetActiveOut,
    responses=declared(401, 403, 404, 409, 422, 503),
)
async def set_active_route(
    pack_id: str, body: SetActiveIn, auth: Activator, request: Request
) -> SetActiveOut:
    """Turns a pack on or off for the organisation (`core/packs` says what is checked)."""
    database, org_id = database_of(request), auth.payload.org_id
    with migrated():
        async with database.org_session(org_id) as session:
            if body.active:
                checks = pack_checks_of(request)
                changed = await activate_pack(
                    session, pack_id, version=body.version, by=auth.user.id, checks=checks
                )
            else:
                changed = await retire_pack(session, pack_id, by=auth.user.id)
        # Read once the change is committed, so that a failure to show the pack never undoes it.
        async with database.org_session(org_id) as session:
            found = await pack_detail(session, pack_id)
    pack = PackOut.model_validate(found, from_attributes=True)
    return SetActiveOut(pack=pack, ledger=changed.ledger)
