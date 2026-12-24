"""Recherche dans la FAQ de la clinique (Partie 3 – RAG).

    from healthtri.rag import charger_index
    charger_index().chercher("comment décaler mon rdv ?", category="rdv")
    -> [{"id": "rdv-02", "category": "rdv", "titre": ..., "texte": ..., "score": 0.71}, ...]

- Une entrée de FAQ (data/faq/<catégorie>.md) = un passage. Chaque entrée répond déjà à une seule question :
  on ne la découpe pas en morceaux de taille fixe.
- Deux moteurs : « embeddings » (recherche par le sens, Ollama) et « tfidf » (mots communs, sans serveur).
  Le second sert de baseline, et de secours quand Ollama est arrêté : trop peu fiable pour écrire une réponse,
  il propose seulement des passages à vérifier.
- La catégorie donne un bonus au classement, elle ne filtre pas : si le classifieur se trompe,
  le bon passage reste trouvable.

En ligne de commande :  python -m healthtri.rag "texte de la demande"
"""
import hashlib
import re
import sys
from dataclasses import asdict, dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

from . import llm
from .model import preprocess
from .schema import CATEGORIES

ROOT = Path(__file__).resolve().parents[1]
FAQ_DIR = ROOT / "data" / "faq"
CACHE = FAQ_DIR / ".index" / "embeddings.npz"

# Réglés sur les questions « reglage » de data/test/rag_questions.csv (voir reports/RESULTATS_RAG.md).
# seuil : sous ce score, le passage est trop loin de la demande pour être utilisé.
# bonus : ajouté aux passages de la catégorie de la demande, pour le classement seulement.
REGLAGES = {
    "embeddings": {"seuil": 0.45, "bonus": 0.08},
    "tfidf": {"seuil": 0.08, "bonus": 0.2},
}

# Format conseillé pour qwen3-embedding : la tâche en anglais, devant la question seulement (pas devant la FAQ)
CONSIGNE_RECHERCHE = "Instruct: Given a patient message to a clinic, retrieve the FAQ entry that answers it\nQuery: "

ENTREE = re.compile(r"^## (?P<id>[a-z]+-\d{2}) · (?P<titre>.+)$", re.M)


@dataclass(frozen=True)
class Passage:
    id: str
    category: str
    titre: str
    texte: str


def charger_faq(dossier: Path = FAQ_DIR) -> list:
    """Lit un fichier par catégorie. Une entrée = « ## id-00 · Titre » suivi de son texte."""
    passages = []
    for category in CATEGORIES:
        chemin = Path(dossier) / f"{category}.md"
        contenu = chemin.read_text(encoding="utf-8")
        entrees = list(ENTREE.finditer(contenu))
        if len(entrees) != len(re.findall(r"^## ", contenu, re.M)):
            raise ValueError(f"{chemin.name} : un titre d'entrée n'a pas la forme « ## id-00 · Titre »")
        for m, suivante in zip(entrees, entrees[1:] + [None]):
            texte = " ".join(contenu[m.end():suivante.start() if suivante else None].split())
            if not texte:
                raise ValueError(f"{chemin.name} : l'entrée {m['id']} est vide")
            passages.append(Passage(m["id"], category, m["titre"].strip(), texte))
    ids = [p.id for p in passages]
    doublons = sorted({i for i in ids if ids.count(i) > 1})
    if doublons:
        raise ValueError(f"Identifiants de FAQ en double : {', '.join(doublons)}")
    return passages


class Index:
    """Passages + une fonction qui donne le score de chaque passage pour un message."""

    def __init__(self, passages: list, scores, moteur: str, seuil: float = 0.0, bonus: float = 0.0):
        self.passages = passages
        self.scores = scores
        self.moteur = moteur
        self.seuil = seuil
        self.bonus = bonus

    def chercher(self, message: str, category: str = None, k: int = 3) -> list:
        """Les k meilleurs passages dont le score atteint le seuil (liste vide si aucun)."""
        scores = np.asarray(self.scores(message), dtype=float)
        classement = scores + self.bonus * np.array([p.category == category for p in self.passages])
        return [{**asdict(self.passages[i]), "score": round(float(scores[i]), 3)}
                for i in np.argsort(-classement, kind="stable")[:k] if scores[i] >= self.seuil]


def index_tfidf(passages: list) -> Index:
    vec = TfidfVectorizer(preprocessor=preprocess, analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True)
    matrice = vec.fit_transform([f"{p.titre} {p.texte}" for p in passages])
    return Index(passages, lambda message: (matrice @ vec.transform([message]).T).toarray().ravel(),
                 "tfidf", **REGLAGES["tfidf"])


def _normaliser(vecteurs: np.ndarray) -> np.ndarray:
    return vecteurs / np.linalg.norm(vecteurs, axis=1, keepdims=True)


def index_embeddings(passages: list, embed=llm.embed, cache: Path = CACHE) -> Index:
    """Les vecteurs de la FAQ sont gardés sur le disque et recalculés dès que la FAQ ou le modèle change."""
    textes = [f"{p.titre}\n{p.texte}" for p in passages]
    cle = hashlib.sha256("\0".join([llm.MODELE_EMBED, *textes]).encode("utf-8")).hexdigest()
    vecteurs = None
    if cache and cache.exists():
        with np.load(cache) as f:
            if str(f["cle"]) == cle:
                vecteurs = f["vecteurs"]
    if vecteurs is None:
        vecteurs = _normaliser(embed(textes))
        if cache:
            cache.parent.mkdir(parents=True, exist_ok=True)
            np.savez(cache, cle=cle, vecteurs=vecteurs)
    return Index(passages, lambda message: vecteurs @ _normaliser(embed([CONSIGNE_RECHERCHE + message]))[0],
                 "embeddings", **REGLAGES["embeddings"])


@lru_cache(maxsize=2)
def charger_index(moteur: str = "embeddings") -> Index:
    passages = charger_faq()
    return index_embeddings(passages) if moteur == "embeddings" else index_tfidf(passages)


def chercher(message: str, category: str = None, k: int = 3) -> tuple:
    """(passages, moteur utilisé) : par le sens si Ollama répond, sinon par mots communs."""
    try:
        return charger_index("embeddings").chercher(message, category, k), "embeddings"
    except llm.OllamaIndisponible:
        return charger_index("tfidf").chercher(message, category, k), "tfidf"


if __name__ == "__main__":
    trouves, moteur = chercher(" ".join(sys.argv[1:]) or "Bonjour, comment décaler mon rendez-vous ?")
    print(f"Moteur : {moteur}")
    for p in trouves:
        print(f"{p['score']:.3f}  {p['id']:<16} {p['titre']}")
    if not trouves:
        print("Aucun passage assez proche dans la FAQ.")
