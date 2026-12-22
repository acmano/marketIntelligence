import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import core.provedores_ia as pia  # noqa: E402

_VARS = ["MI_IA_PROVEDORES", "MI_IA_MODELO", "MI_IA_INTERVALO_MIN_MS", "MI_IA_TIMEOUT_MS",
         "MI_IA_MAX_TOKENS", "GROQ_API_KEY", "OPENROUTER_API_KEY", "ANTHROPIC_API_KEY",
         "ANTHROPIC_MODEL", "ANTHROPIC_MAX_TOKENS", "MI_EMBEDDING_MODELO"]


@pytest.fixture(autouse=True)
def ambiente_limpo(monkeypatch):
    """Isola o ambiente: nenhuma variável de IA herdada; sem espera entre chamadas."""
    for v in _VARS:
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setenv("MI_IA_INTERVALO_MIN_MS", "0")
    monkeypatch.setattr(pia, "_ultima_chamada", 0.0)
