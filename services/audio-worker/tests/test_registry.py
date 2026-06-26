from __future__ import annotations

from kitsmith_worker.diagnostics import collect_diagnostics


def test_provider_registry_diagnostics_are_consistent() -> None:
    diagnostics = collect_diagnostics()
    providers = {provider.id: provider for provider in diagnostics.providers}

    assert diagnostics.activeProvider in providers
    assert "dsp-lite" in providers
    assert "external-ml" in providers

    dsp = providers["dsp-lite"]
    assert dsp.available is True
    assert dsp.device == ("cuda" if diagnostics.cudaAvailable else "cpu")
    assert {"vocals", "drums", "bass", "guitar", "piano", "other"}.issubset(set(dsp.supportedStems))
    assert any("deterministic" in note.lower() for note in dsp.notes)

    external = providers["external-ml"]
    assert {"vocals", "drums", "bass", "guitar", "piano", "other"}.issubset(set(external.supportedStems))
    if external.available:
        assert external.device in {"cuda", "cpu"}
    else:
        assert external.device == "unavailable"
        assert any("not bundled" in note.lower() for note in external.notes)
