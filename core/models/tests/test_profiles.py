from fource.models.profiles import PROFILES


def test_each_kind_has_its_row() -> None:
    assert {kind: profile.kind for kind, profile in PROFILES.items()} == {
        kind: kind for kind in ("llamacpp", "ollama", "vllm", "lmstudio", "generic")
    }
    assert [kind for kind, profile in PROFILES.items() if profile.floor] == ["lmstudio", "generic"]
    assert [kind for kind, profile in PROFILES.items() if not profile.shift] == ["vllm"]
    assert PROFILES["vllm"].repetition_penalty == "repetition_penalty"
    assert PROFILES["lmstudio"].min_p is None and PROFILES["generic"].top_k is None
    assert "image/gif" in PROFILES["llamacpp"].image_types
    assert "image/webp" not in PROFILES["lmstudio"].image_types
