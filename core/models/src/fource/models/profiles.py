"""What differs between the model servers 4CE supports (design D18, D29, §6b): one profile per
server kind, as data, and how the kind is found when FOURCE_MODEL_SERVER_KIND is auto."""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import cast

from fource.models.errors import ModelFailed
from fource.models.link import Link
from fource.models.streams import JsonObject, parse_object
from fource.models.types import ChatRequest, ModelInfo, ServerKind

PNG_JPEG = frozenset({"image/png", "image/jpeg"})
# llama.cpp's server and vLLM take both switches (design D33).
_THINKING_OFF = (("chat_template_kwargs", {"enable_thinking": False}), ("reasoning_effort", "none"))


@dataclass(frozen=True)
class Profile:
    """One kind's row of §6b. A field name of None means the server is not known to apply that
    setting: it is not sent, and the answer names it as not applied. `floor` and `shift` say
    which checks run after an answer (design D31): only where the server can cut a prompt or
    shift its context without refusing."""

    kind: ServerKind
    top_k: str | None = None
    min_p: str | None = None
    repetition_penalty: str | None = None
    thinking_off: tuple[tuple[str, object], ...] = ()
    image_types: frozenset[str] = PNG_JPEG
    floor: bool = False
    shift: bool = False


@dataclass(frozen=True)
class Catalogue:
    """What the server serves, as it reports it (design D31): its models, and the ids it lists
    but would send to another host (Ollama's cloud and remote models), which are refused."""

    models: tuple[ModelInfo, ...]
    remote: frozenset[str] = frozenset()


PROFILES: Mapping[ServerKind, Profile] = {
    "llamacpp": Profile(
        "llamacpp",
        "top_k",
        "min_p",
        "repeat_penalty",
        _THINKING_OFF,
        PNG_JPEG | {"image/webp", "image/gif"},
        shift=True,  # when started with --context-shift
    ),
    "ollama": Profile(  # its own API: the settings go in `options`
        "ollama",
        "top_k",
        "min_p",
        "repeat_penalty",
        (("think", False),),
        PNG_JPEG | {"image/webp"},
        shift=True,  # its runners shift by default; 4CE doesn't send `shift` (design D30)
    ),
    "vllm": Profile("vllm", "top_k", "min_p", "repetition_penalty", _THINKING_OFF),
    "lmstudio": Profile(
        "lmstudio",
        "top_k",
        None,
        "repeat_penalty",
        (("reasoning_effort", "none"),),
        floor=True,
        shift=True,
    ),
    "generic": Profile("generic", floor=True, shift=True),
}


def settings(request: ChatRequest, profile: Profile) -> tuple[JsonObject, tuple[str, ...]]:
    """The sampling settings the request set, under the names `profile`'s server applies, and
    the names of those it isn't known to apply, which are not sent (design D32)."""
    sent: JsonObject = {}
    for name, value in (
        ("temperature", request.temperature),
        ("top_p", request.top_p),
        ("seed", request.seed),
    ):
        if value is not None:
            sent[name] = value
    if request.stop:
        sent["stop"] = list(request.stop)
    unapplied: list[str] = []
    for name, value, field in (
        ("top_k", request.top_k, profile.top_k),
        ("min_p", request.min_p, profile.min_p),
        ("repetition_penalty", request.repetition_penalty, profile.repetition_penalty),
    ):
        if value is not None:
            if field is None:
                unapplied.append(name)
            else:
                sent[field] = value
    return sent, tuple(unapplied)


def thinking_off(
    request: ChatRequest, info: ModelInfo, profile: Profile
) -> tuple[JsonObject, bool]:
    """The fields that switch the model's thinking off when the request asks for that, and
    whether it can't be switched off: this kind has no switch, or the server's own list says
    the model's thinking can't be off (design D33). A model known not to think needs neither."""
    if request.allow_thinking or info.thinking is False:
        return {}, False
    if not profile.thinking_off or info.thinking_off is False:
        return {}, True
    return dict(profile.thinking_off), False


def _json(status: int, body: bytes) -> JsonObject | None:
    if status != 200:
        return None
    try:
        return parse_object(body)
    except ModelFailed:
        return None


def _items(found: JsonObject | None, key: str) -> list[JsonObject]:
    """The list under `key`, or none at all unless every item is an object: an empty list, or
    `null` as Ollama sends with nothing pulled, fits every shape and so proves nothing."""
    items = None if found is None else found.get(key)
    if not isinstance(items, list):
        return []
    listed = cast(list[object], items)
    if not all(isinstance(item, dict) for item in listed):
        return []
    return [cast(JsonObject, item) for item in listed]


async def _version(link: Link, url: str, deadline: float) -> bool:
    found = _json(*await link.get(url, deadline=deadline))
    return found is not None and isinstance(found.get("version"), str)


async def detect(link: Link, *, deadline: float) -> tuple[ServerKind, bool]:
    """The kind of the server behind `link`, from GET requests only (design D29), and whether to
    keep it: a kind its two signals identified, or generic after every probe answered on a list
    that names at least one model. A refused key, no server or a server error raises
    ModelUnavailable; llama.cpp loading its model is waited out until `deadline`."""
    listed = _json(*await link.get(f"{link.base}/models", deadline=deadline))
    items = _items(listed, "data")
    named = [item.get("owned_by") for item in items]
    # A server can send a list or an object here, which no set can hold.
    owners = {owner if isinstance(owner, str) else None for owner in named}
    if owners == {"llamacpp"}:
        single = listed is not None and isinstance(listed.get("models"), list)
        if single or all("status" in item for item in items):  # an instance, or the router
            return "llamacpp", True
    if owners == {"vllm"} and all("max_model_len" in item for item in items):
        if await _version(link, f"{link.root}/version", deadline):
            return "vllm", True
    if await _version(link, f"{link.root}/api/version", deadline):
        status, said = await link.get(f"{link.root}/", deadline=deadline)
        if status == 200 and said == b"Ollama is running":
            return "ollama", True
    models = _items(
        _json(*await link.get(f"{link.root}/api/v1/models", deadline=deadline)), "models"
    )
    if models and all("key" in model and "loaded_instances" in model for model in models):
        return "lmstudio", True  # LM Studio, or Bionic, which serves its API
    return "generic", bool(items)
