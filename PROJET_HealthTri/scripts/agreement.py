"""Accord entre annotateurs sur le jeu de test (Partie 1, guide d'annotation § 3).

Usage : python scripts/agreement.py [--test data/test/test.csv]

Chaque membre ré-annote 50 demandes d'un autre membre sans voir ses étiquettes, dans
data/test/reannotation_<initiale>.csv (colonnes : id, category, priority ; modèle : data/test/reannotation_template.csv).
Le script joint ces fichiers au jeu de test sur `id`, calcule le taux d'accord et le kappa de Cohen pour la catégorie
et la priorité, et écrit les désaccords dans reports/accord_desaccords.csv pour en discuter.
Règle du guide : en dessous de 80 % d'accord, on précise le guide et on corrige les étiquettes du test.
"""
import argparse
import sys
from pathlib import Path

import pandas as pd
from sklearn.metrics import cohen_kappa_score

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from healthtri.schema import CATEGORIES, PRIORITES  # noqa: E402

SEUIL = 0.80


def charger_reannotations(dossier: Path) -> pd.DataFrame:
    fichiers = sorted(f for f in dossier.glob("reannotation_*.csv") if f.stem != "reannotation_template")
    if not fichiers:
        sys.exit(f"Aucun fichier reannotation_<initiale>.csv dans {dossier}")
    parts = []
    for f in fichiers:
        df = pd.read_csv(f, keep_default_na=False, encoding="utf-8-sig")
        manque = {"id", "category", "priority"} - set(df.columns)
        if manque:
            sys.exit(f"{f.name} : colonnes manquantes {sorted(manque)}")
        df["annotateur"] = f.stem.split("_", 1)[1]
        parts.append(df[["id", "category", "priority", "annotateur"]])
    return pd.concat(parts, ignore_index=True)


def verifier_valeurs(df: pd.DataFrame, nom: str):
    for col, permis in [("category", CATEGORIES), ("priority", PRIORITES)]:
        mauvais = sorted(set(df[col]) - set(permis))
        if mauvais:
            sys.exit(f"{nom} : valeurs inconnues dans « {col} » : {mauvais} (permises : {permis})")


def accord(a: pd.Series, b: pd.Series) -> dict:
    return {"n": len(a), "accord": round(float((a.values == b.values).mean()), 3),
            "kappa": round(float(cohen_kappa_score(a, b)), 3) if len(set(a) | set(b)) > 1 else float("nan")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", default=str(ROOT / "data" / "test" / "test.csv"))
    args = ap.parse_args()
    test = pd.read_csv(args.test, keep_default_na=False, encoding="utf-8-sig")
    re_ = charger_reannotations(Path(args.test).parent)
    verifier_valeurs(test, Path(args.test).name)
    verifier_valeurs(re_, "réannotations")
    inconnus = sorted(set(re_.id) - set(test.id))
    if inconnus:
        sys.exit(f"Identifiants absents du jeu de test : {inconnus[:10]}")

    df = re_.merge(test[["id", "text", "category", "priority", "auteur"]], on="id", suffixes=("_2", ""))
    lignes = []
    for (annot, groupe) in [("tous", df)] + list(df.groupby("annotateur")):
        for col in ["category", "priority"]:
            lignes.append({"réannoté par": annot, "étiquette": col, **accord(groupe[col], groupe[f"{col}_2"])})
    res = pd.DataFrame(lignes)
    print(res.to_string(index=False))

    urg = df[(df.priority == "urgente") | (df.priority_2 == "urgente")]
    print(f"\nDemandes jugées urgentes par au moins un annotateur : {len(urg)}, "
          f"dont {int((urg.priority != urg.priority_2).sum())} en désaccord (à discuter en premier).")
    desaccords = df[(df.category != df.category_2) | (df.priority != df.priority_2)]
    sortie = ROOT / "reports" / "accord_desaccords.csv"
    desaccords[["id", "auteur", "annotateur", "text", "category", "category_2", "priority", "priority_2"]].to_csv(
        sortie, index=False, encoding="utf-8-sig")
    print(f"{len(desaccords)} désaccords -> reports/{sortie.name}")

    tous = res[res["réannoté par"] == "tous"].set_index("étiquette")["accord"]
    if (tous < SEUIL).any():
        print(f"\n⚠️ Accord < {SEUIL:.0%} : discuter des désaccords, préciser le guide, corriger les étiquettes du test.")
    else:
        print(f"\nAccord ≥ {SEUIL:.0%} pour la catégorie et la priorité : le guide est assez clair.")


if __name__ == "__main__":
    main()
