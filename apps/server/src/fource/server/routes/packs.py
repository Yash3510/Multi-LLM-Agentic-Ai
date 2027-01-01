"""Installed packs: every approved account reads them. Installing is the command line's."""

from typing import Literal

from fastapi import APIRouter, Request
from pydantic import BaseModel

from fource.identity import Role
from fource.packs import list_packs
from fource.server.deps import Approved, database_of
from fource.server.errors import declared
from fource.server.routes.auth import migrated

router = APIRouter(prefix="/api/packs", tags=["packs"])

# Who may turn a pack on or off, as the owner decided on 2026-12-27.
MAY_ACTIVATE = (Role.ADMIN, Role.PACK_APPROVER)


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
