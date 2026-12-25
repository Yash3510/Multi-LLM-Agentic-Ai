"""What differs between the model servers 4CE supports (design D18, D29, §6b): one profile per
server kind, as data, and how the kind is found when FOURCE_MODEL_SERVER_KIND is auto."""

from collections.abc import Mapping
from dataclasses import dataclass

from fource.models.types import ServerKind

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
