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
    "no_chat_model",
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
    "no_chat_model": "No chat model is set: set FOURCE_CHAT_MODEL.",
}


class ModelError(FourceError):
    """A model call that gave no answer."""

    def __init__(self, reason: Reason) -> None:
        super().__init__(_MESSAGES[reason])
        self.reason: Reason = reason


class ModelUnavailable(ModelError):
    """Off, unreachable, the key refused, or still loading or busy after the waits."""

    code = "model_unavailable"
    status = 503


class ModelTimeout(ModelError):
    code = "model_timeout"
    status = 504

    def __init__(self, reason: Reason = "timeout") -> None:
        super().__init__(reason)


class ModelFailed(ModelError):
    """Any other answer than an answer: never retried."""

    code = "model_failed"
    status = 502


class ModelContextExceeded(ModelError):
    """The input doesn't fit the model's context, or the server cut it or ran past it: split
    or shorten the input, or use a model with a longer context. The counts come from the
    server's refusal or the answer's usage, when it gives them."""

    code = "model_context_exceeded"
    status = 413

    def __init__(
        self,
        reason: Reason = "context",
        *,
        prompt_tokens: int | None = None,
        context_tokens: int | None = None,
    ) -> None:
        super().__init__(reason)
        self.prompt_tokens = prompt_tokens
        self.context_tokens = context_tokens


class ModelUnsupported(ModelError):
    """The model is not served, has no name, would be served from elsewhere, or can't do what
    was asked: an administrator must act, so it is a 5xx (design D21), never retried."""

    code = "model_unsupported"
    status = 503
