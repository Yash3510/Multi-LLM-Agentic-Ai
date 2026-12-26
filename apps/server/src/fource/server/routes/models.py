"""The models a signed-in, approved account can pick from."""

from fastapi import APIRouter, Request
from pydantic import BaseModel

from fource.models import ModelError
from fource.server.deps import Approved, models_of
from fource.server.errors import declared

router = APIRouter(prefix="/api", tags=["models"])


class ModelOut(BaseModel):
    id: str
    context_length: int | None


class ModelsOut(BaseModel):
    reachable: bool
    kind: str | None
    models: list[ModelOut]


@router.get("/models", response_model=ModelsOut, responses=declared(401, 403, 503))
async def list_models(_: Approved, request: Request) -> ModelsOut:
    """The configured model server's chat models, from the list the gateway holds. With no
    server, or one that can't be used, the answer says only that: never why, since a client
    must learn nothing of where the server is or what it said. Reading it writes no entry."""
    gateway = models_of(request)
    try:
        served = await gateway.models(cached=True)
    except ModelError:
        return ModelsOut(reachable=False, kind=None, models=[])
    chat = [
        ModelOut(id=model.id, context_length=model.context_tokens)
        for model in served
        if model.embedding is not True  # None: the server doesn't say, so it stays listed
    ]
    return ModelsOut(reachable=True, kind=gateway.kind, models=chat)
