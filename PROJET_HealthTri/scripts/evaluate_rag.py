"""Évalue la recherche dans la FAQ (Partie 3) sur data/test/rag_questions.csv.

Usage : python scripts/evaluate_rag.py [--split test|reglage]

- « reglage » sert à choisir le seuil et le bonus (healthtri/rag.py) ; « test » sert seulement à mesurer.
- Catégorie utilisée, comme dans la vraie vie : celle du classifieur s'il est confiant (a_valider),
  sinon celle corrigée par la secrétaire (tri_manuel -> vraie catégorie).
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from healthtri.classify import load_model  # noqa: E402
from healthtri.llm import OllamaIndisponible  # noqa: E402
from healthtri.rag import charger_faq, charger_index  # noqa: E402


def charger_questions(split: str) -> pd.DataFrame:
    df = pd.read_csv(ROOT / "data" / "test" / "rag_questions.csv", keep_default_na=False)
    inconnus = {i for a in df.attendus for i in a.split(";") if i} - {p.id for p in charger_faq()}
    if inconnus:
        sys.exit(f"Identifiants absents de la FAQ : {', '.join(sorted(inconnus))}")
    df = df[df.split == split].reset_index(drop=True)
    if df.empty:
        sys.exit(f"Aucune question pour split={split}")
    df["attendus"] = df.attendus.apply(lambda a: set(filter(None, a.split(";"))))
    preds = load_model().predict_many(df.question)
    df["cat_pred"] = [p["category"] for p in preds]
    df["status"] = [p["status"] for p in preds]
    df["cat_pipeline"] = np.where(df.status == "a_valider", df.cat_pred, df.category)
    return df


def mesurer(df: pd.DataFrame, index, scores: list, categorie: str = None) -> dict:
    """hit@1, hit@3, MRR sans seuil ; puis effet du seuil sur les questions dans la FAQ et hors FAQ."""
    rangs, gardees, refusees = [], [], []
    ids = np.array([p.id for p in index.passages])
    cats = np.array([p.category for p in index.passages])
    for s, (_, q) in zip(scores, df.iterrows()):
        bonus = index.bonus * (cats == q[categorie]) if categorie else 0
        ordre = np.argsort(-(s + bonus), kind="stable")
        passe = bool((s[ordre[:3]] >= index.seuil).any())
        if q.attendus:
            rangs.append(next(r for r, i in enumerate(ordre, 1) if ids[i] in q.attendus))
            gardees.append(passe)
        else:
            refusees.append(not passe)
    rangs = np.array(rangs)
    return {"n": len(rangs), "hit@1": np.mean(rangs == 1), "hit@3": np.mean(rangs <= 3), "MRR": np.mean(1 / rangs),
            "faq_gardees": np.mean(gardees), "n_hors_faq": len(refusees), "hors_faq_refusees": np.mean(refusees)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=["test", "reglage"], default="test")
    split = ap.parse_args().split
    df = charger_questions(split)
    faq = df[df.attendus.map(bool)]
    sures = faq[faq.status == "a_valider"]
    classifieur = {"n": len(faq), "exactitude": (faq.cat_pred == faq.category).mean(),
                   "tri_manuel": (faq.status == "tri_manuel").mean(), "n_confiantes": len(sures),
                   "exactitude_confiantes": (sures.cat_pred == sures.category).mean()}
    print(f"=== {split} : {len(faq)} questions dans la FAQ, {len(df) - len(faq)} hors FAQ ===")
    print(f"Classifieur : exactitude catégorie {classifieur['exactitude']:.0%} | tri manuel {classifieur['tri_manuel']:.0%}"
          f" | exactitude quand il est confiant {classifieur['exactitude_confiantes']:.0%} (n={len(sures)})\n")

    lignes = []
    for moteur in ["tfidf", "embeddings"]:
        try:
            index = charger_index(moteur)
            scores = [np.asarray(index.scores(q), dtype=float) for q in df.question]
            for nom, colonne in [("sans catégorie", None), ("avec catégorie", "cat_pipeline")]:
                lignes.append({"moteur": moteur, "catégorie": nom, **mesurer(df, index, scores, colonne)})
        except OllamaIndisponible as err:
            print(f"Moteur « {moteur} » non mesuré : {err}")
    print(pd.DataFrame(lignes).round(2).to_string(index=False))

    sortie = ROOT / "reports" / f"rag_recherche_{split}.json"
    arrondi = [{k: round(float(v), 3) if isinstance(v, (float, np.floating)) else v for k, v in r.items()} for r in lignes]
    sortie.write_text(json.dumps({"split": split, "classifieur": {k: round(float(v), 3) for k, v in classifieur.items()},
                                  "recherche": arrondi}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\n-> reports/{sortie.name}")


if __name__ == "__main__":
    main()
