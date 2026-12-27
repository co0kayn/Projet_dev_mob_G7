"""Mesure l'extraction (Partie 4) sur les champs connus des demandes synthétiques (colonnes gold_*).

Usage : python scripts/evaluate_extraction.py [--split validation|train|tout]
Pour chaque champ : rappel (valeur attendue retrouvée) et précision (valeur proposée juste), par style d'écriture.
"""
import argparse
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from healthtri.extract import extract  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="validation", choices=["validation", "train", "tout"])
    split = ap.parse_args().split
    df = pd.read_csv(ROOT / "data" / "processed" / "synthetic.csv", keep_default_na=False)
    if split != "tout":
        df = df[df.split == split]
    ex = [extract(t) for t in df.text]
    lignes = []
    for champ in ["date", "dossier", "nom"]:
        gold = df[f"gold_{champ}"].str.lower().str.strip()
        pred = pd.Series([(getattr(e, champ) or "").lower().strip() for e in ex], index=df.index)
        for style, idx in [("tous", df.index)] + list(df.groupby("style").groups.items()):
            g, p = gold[idx], pred[idx]
            attendu, propose = g != "", p != ""
            lignes.append({"champ": champ, "style": style, "n_attendus": int(attendu.sum()),
                           "rappel": round(float((p[attendu] == g[attendu]).mean()), 3) if attendu.any() else None,
                           "précision": round(float((p[propose & attendu] == g[propose & attendu]).sum()
                                                    / max(1, propose.sum())), 3)})
    print(f"Extraction sur les demandes synthétiques ({split}, n={len(df)})")
    print(pd.DataFrame(lignes).to_string(index=False))
    print("\nLa précision compte comme fausse une valeur proposée quand le générateur n'en attendait pas "
          "(ex. une date écrite dans un contexte) : elle est donc pessimiste.")


if __name__ == "__main__":
    main()
