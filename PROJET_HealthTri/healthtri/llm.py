"""Accès à Ollama (embeddings et LLM locaux), avec la bibliothèque standard uniquement.

Les messages des patients restent sur la machine : aucune API externe n'est appelée.
Réglages par variables d'environnement : HEALTHTRI_OLLAMA_URL, HEALTHTRI_EMBED_MODEL, HEALTHTRI_LLM_MODEL.
"""
import json
import os
import urllib.error
import urllib.request

import numpy as np

URL = os.getenv("HEALTHTRI_OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
MODELE_EMBED = os.getenv("HEALTHTRI_EMBED_MODEL", "qwen3-embedding:0.6b")
MODELE_LLM = os.getenv("HEALTHTRI_LLM_MODEL", "qwen2.5:1.5b")

# Sans proxy : une demande de patient ne doit pas transiter par un serveur intermédiaire
_OUVREUR = urllib.request.build_opener(urllib.request.ProxyHandler({}))


class OllamaIndisponible(RuntimeError):
    """Serveur arrêté, modèle absent, délai dépassé… : l'appelant passe au mode de secours."""


def _post(chemin: str, corps: dict, timeout: float) -> dict:
    requete = urllib.request.Request(URL + chemin, data=json.dumps(corps).encode("utf-8"),
                                     headers={"Content-Type": "application/json"})
    try:
        with _OUVREUR.open(requete, timeout=timeout) as reponse:
            return json.load(reponse)
    except urllib.error.HTTPError as err:
        detail = err.read().decode("utf-8", "replace")[:200]
        raise OllamaIndisponible(f"Ollama répond {err.code} : {detail}") from err
    except (OSError, ValueError) as err:      # connexion refusée, délai dépassé, JSON illisible
        raise OllamaIndisponible(f"Ollama injoignable sur {URL} : {err}") from err


def embed(textes: list, timeout: float = 300) -> np.ndarray:
    """Un vecteur par texte (une ligne par texte)."""
    r = _post("/api/embed", {"model": MODELE_EMBED, "input": list(textes)}, timeout)
    return np.array(r["embeddings"], dtype=np.float32)


def generer(messages: list, timeout: float = 60) -> str:
    """Réponse du LLM, une phrase au plus. Température 0 : même demande, même texte."""
    r = _post("/api/chat", {"model": MODELE_LLM, "stream": False, "messages": messages,
                            "options": {"temperature": 0, "num_predict": 80}}, timeout)
    return r["message"]["content"]
