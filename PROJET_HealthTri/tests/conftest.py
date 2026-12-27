import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def sans_verification_par_defaut(monkeypatch):
    """Les tests n'appellent jamais Ollama : la vérification par le LLM est testée avec un faux juge."""
    monkeypatch.setenv("HEALTHTRI_VERIFICATION", "0")
