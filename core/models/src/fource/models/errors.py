"""The errors of a model call (design D21). Each carries a `reason` for logs and retries; its
message is fixed for that reason and never quotes the server, whose text can echo the prompt
(§8.2 rule 9), nor names the model, the URL or the key."""

from typing import Literal

from fource.common import FourceError

Reason = Literal[
    "off",
    "unreachable",
    "auth",
    "loading",
    "busy",
    "pool_full",
    "unavailable",
    "timeout",
    "failed",
    "unreadable",
    "broken",
    "error_event",
    "ended",
    "too_large",
    "context",
    "cut",
    "shifted",
    "not_served",
    "unnamed",
    "remote",
    "no_vision",
    "image_type",
    "no_embeddings",
    "no_chat",
]

_MESSAGES: dict[Reason, str] = {
    "off": "No model server is configured: set FOURCE_MODEL_SERVER_URL.",
    "unreachable": "The model server can't be reached.",
    "auth": "The model server refused the key: check FOURCE_MODEL_SERVER_API_KEY.",
    "loading": "The model server is still loading its model; try again shortly.",
    "busy": "The model server is busy; try again shortly.",
    "pool_full": "The model server ran out of room for the requests it was running; try again.",
    "unavailable": "The model server can't answer right now.",
    "timeout": "The model server took too long to answer.",
    "failed": "The model server answered with an error.",
    "unreadable": "The model server's answer could not be read.",
    "broken": "The connection to the model server broke.",
    "error_event": "The model server reported an error in its answer.",
    "ended": "The model server's answer ended before it was finished.",
    "too_large": "The model server's answer is too large.",
    "context": "The input doesn't fit the model's context.",
    "cut": "The model server cut the input to fit its context, so the answer was dropped.",
    "shifted": "The model server ran past its context while answering, so the answer was dropped.",
    "not_served": "The model server doesn't serve that model.",
    "unnamed": (
        "The model server names a model by its file path: start llama.cpp's server with "
        "--alias, or vLLM with --served-model-name."
    ),
    "remote": "The model server would send this model's requests to another host.",
    "no_vision": "The model doesn't read images.",
    "image_type": "The model server doesn't read that image type.",
    "no_embeddings": "The model doesn't give embeddings.",
    "no_chat": "The model gives embeddings only.",
}


class ModelError(FourceError):
    """A model call that gave no answer."""

    def __init__(self, reason: Reason) -> None:
        super().__init__(_MESSAGES[reason])
        self.reason: Reason = reason
