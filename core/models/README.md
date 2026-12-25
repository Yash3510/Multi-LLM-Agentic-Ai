# fource-models

The model gateway: what is to be the one way 4CE calls a model (master plan §7.6). So far the package is empty: nothing in it connects to a model server.

**Owner:** R1 · **Decisions:** [ADR-0045](../../docs/adr/0045-model-gateway.md)

## Tests

```
uv run pytest core/models
```

No test calls a real model.
