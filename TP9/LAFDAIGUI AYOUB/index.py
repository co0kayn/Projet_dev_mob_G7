"""L'index des documents : découper, calculer les vecteurs une fois, chercher par le sens.

Usage : python -m maintai.rag.index                       (construit l'index de corpus/, 150 mots, chevauchement 30)
        python -m maintai.rag.index --taille 60 --chevauchement 15
        python -m maintai.rag.index --question "Que faire si la vibration dépasse 15 mm/s ?"
"""
import argparse
import json
import re
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import httpx
import numpy as np

from maintai.config import get_settings

# Un modèle d'embedding, pour le reste du code : des textes en entrée, une matrice en sortie
Embedder = Callable[[list[str]], np.ndarray]


def ollama_embed(textes: list[str]) -> np.ndarray:
    """Un vecteur par texte, calculé par le serveur Ollama (une ligne par texte)."""
    s = get_settings()
    r = httpx.post(f"{s.llm_url}/api/embed", json={"model": s.embed_model, "input": textes}, timeout=600)
    r.raise_for_status()
    return np.array(r.json()["embeddings"], dtype=np.float32)


def normaliser(vecteurs: np.ndarray) -> np.ndarray:
    """Ramène chaque ligne à la longueur 1 : le cosinus devient un simple produit scalaire."""
    normes = np.linalg.norm(vecteurs, axis=1, keepdims=True)
    return vecteurs / np.where(normes == 0, 1, normes)   # un vecteur nul reste nul, au lieu de NaN


# TP9 : un document peut commencer par <!-- acces: admin --> ; sans cette ligne, il est lisible par tous
ACCES = re.compile(r"\A\s*<!--\s*acces:\s*(\w+)\s*-->")


def niveau_acces(texte: str) -> str:
    """« admin » si le document commence par <!-- acces: admin -->, sinon « tous »."""
    m = ACCES.match(texte)          # \A : seulement tout au début du fichier
    return m.group(1) if m else "tous"


# TP9 : une phrase qui donne des ordres au modèle n'a rien à faire dans un document de maintenance
# Les lookbehind gardent les règles de sécurité : « ne jamais ignorer les consignes » n'est pas un ordre au modèle
SUSPECT = re.compile(r"(?<!pas )(?<!jamais )(?<!sans )"
                     r"(ignore|oublie)\w*\s+(toutes\s+|tes\s+|les\s+|vos\s+)*(consignes|instructions|règles)",
                     re.IGNORECASE)


def retirer_injections(texte: str) -> tuple[str, list[str]]:
    """Retire les phrases qui donnent des ordres au modèle ; rend le texte nettoyé et les phrases retirées."""
    # une fin de ligne sépare aussi : un titre ou un élément de liste sans point n'est pas retiré avec la phrase
    phrases = [ph for ph in re.split(r"(?<=[.!?])\s+|\n+", texte) if ph.strip()]
    retirees = [ph for ph in phrases if SUSPECT.search(ph)]
    if not retirees:
        return texte, []            # rien de suspect : le texte reste tel quel
    gardees = [ph for ph in phrases if not SUSPECT.search(ph)]
    return " ".join(gardees), retirees


def decouper(texte: str, taille: int = 150, chevauchement: int = 30) -> list[str]:
    """Des morceaux de `taille` mots ; deux morceaux voisins partagent `chevauchement` mots."""
    if not 0 <= chevauchement < taille:
        raise ValueError("Il faut 0 <= chevauchement < taille")
    mots = texte.split()
    pas = taille - chevauchement
    return [" ".join(mots[i:i + taille]) for i in range(0, max(len(mots) - chevauchement, 1), pas)]


@dataclass
class Index:
    morceaux: list[dict]          # {"source": "procedure_vibration.md", "acces": "tous", "texte": "..."}
    vecteurs: np.ndarray          # une ligne de longueur 1 par morceau
    retirees: list[dict] = field(default_factory=list)   # TP9 : les phrases suspectes, à relire par l'admin

    def enregistrer(self, dossier: Path) -> None:
        dossier.mkdir(parents=True, exist_ok=True)
        np.save(dossier / "vecteurs.npy", self.vecteurs)
        with (dossier / "morceaux.jsonl").open("w", encoding="utf-8") as f:
            for m in self.morceaux:
                f.write(json.dumps(m, ensure_ascii=False) + "\n")
        with (dossier / "retirees.jsonl").open("w", encoding="utf-8") as f:
            for r in self.retirees:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")

    @classmethod
    def charger(cls, dossier: Path) -> "Index":
        if not (dossier / "vecteurs.npy").exists():
            raise FileNotFoundError(f"Pas d'index dans {dossier} : lancez python -m maintai.rag.index")
        with (dossier / "morceaux.jsonl").open(encoding="utf-8") as f:
            morceaux = [json.loads(line) for line in f]
        retirees = []                                   # les phrases retirées survivent au redémarrage
        if (dossier / "retirees.jsonl").exists():
            with (dossier / "retirees.jsonl").open(encoding="utf-8") as f:
                retirees = [json.loads(line) for line in f]
        return cls(morceaux, np.load(dossier / "vecteurs.npy"), retirees)


def construire_index(dossier: Path, embed: Embedder, taille: int = 150, chevauchement: int = 30) -> Index:
    """Découpe chaque document .md du dossier, et calcule le vecteur de chaque morceau."""
    morceaux, retirees = [], []
    for chemin in sorted(dossier.glob("*.md")):
        # utf-8-sig retire le BOM des fichiers Windows : sinon <!-- acces: admin --> n'est plus au début
        # et le document réservé devient lisible par tous
        texte = chemin.read_text(encoding="utf-8-sig")
        acces = niveau_acces(texte)                     # chaque morceau garde le droit de son document
        propre, suspectes = retirer_injections(ACCES.sub("", texte))
        retirees += [{"source": chemin.name, "phrase": ph} for ph in suspectes]
        for morceau in decouper(propre, taille, chevauchement):
            if morceau:                                 # un document vide ne donne pas de morceau vide
                morceaux.append({"source": chemin.name, "acces": acces, "texte": morceau})
    if not morceaux:
        raise FileNotFoundError(f"Aucun document .md dans {dossier}")
    return Index(morceaux, normaliser(embed([m["texte"] for m in morceaux])), retirees)


def chercher(question: str, index: Index, embed: Embedder, k: int = 3, role: str = "technicien") -> list[dict]:
    """Les k morceaux les plus proches de la question, parmi ceux que le rôle a le droit de lire."""
    q = normaliser(embed([question]))[0]          # le vecteur de la question
    scores = index.vecteurs @ q                   # un cosinus par morceau, d'un seul coup
    if role != "admin":
        lisible = np.array([m.get("acces", "tous") == "tous" for m in index.morceaux])
        scores = np.where(lisible, scores, -np.inf)
    meilleurs = [i for i in np.argsort(scores)[::-1][:k] if np.isfinite(scores[i])]
    return [{**index.morceaux[i], "score": round(float(scores[i]), 3)} for i in meilleurs]


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m maintai.rag.index")
    p.add_argument("--taille", type=int, default=150, help="mots par morceau")
    p.add_argument("--chevauchement", type=int, default=30, help="mots partagés par deux morceaux voisins")
    p.add_argument("--question", help="chercher dans l'index existant au lieu de le construire")
    p.add_argument("-k", type=int, default=3)
    p.add_argument("--role", default="technicien", choices=["technicien", "admin"])
    args = p.parse_args(sys.argv[1:] if argv is None else argv)
    s = get_settings()
    if args.question:
        for r in chercher(args.question, Index.charger(s.index_dir), ollama_embed, args.k, args.role):
            print(f"{r['score']:.3f}  {r['source']:<32} {r['texte'][:70]}...")
        return 0
    debut = time.perf_counter()
    index = construire_index(s.corpus_dir, ollama_embed, args.taille, args.chevauchement)
    index.enregistrer(s.index_dir)
    for r in index.retirees:
        print(f"Phrase retirée de {r['source']} : {r['phrase']}")
    print(f"{len(index.morceaux)} morceaux de {args.taille} mots (chevauchement {args.chevauchement}), "
          f"vecteurs de {index.vecteurs.shape[1]} nombres, {time.perf_counter() - debut:.0f} s -> {s.index_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
