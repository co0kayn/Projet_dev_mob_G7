"""Évalue le modèle entraîné (et la baseline) sur un CSV annoté — en particulier le jeu de test humain.

Usage : python scripts/evaluate.py [--data data/test/test.csv]
Colonnes requises : text, category, priority. Colonnes optionnelles : style, auteur (tests de biais).

⚠️ Le jeu de test ne sert QU'À mesurer. Ne jamais ré-entraîner ni régler de seuil en le regardant.
"""
import argparse
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from healthtri.classify import load_model  # noqa: E402
from healthtri.evaluation import breakdown, evaluate, format_metrics, per_class_report, save_confusions  # noqa: E402
from healthtri.rules import baseline_predict  # noqa: E402
from healthtri.schema import CATEGORIES, PRIORITES  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(ROOT / "data" / "test" / "test.csv"))
    args = ap.parse_args()

    path = Path(args.data)
    if not path.exists():
        sys.exit(f"Fichier introuvable : {path}\nCopiez data/test/test_template.csv vers data/test/test.csv et remplissez-le.")
    df = pd.read_csv(path, keep_default_na=False)
    bad = df[~df.category.isin(CATEGORIES) | ~df.priority.isin(PRIORITES)]
    if len(bad):
        sys.exit(f"{len(bad)} ligne(s) avec une catégorie/priorité invalide, ex. id={bad.iloc[0].get('id', '?')}")

    name = path.stem
    base = df.text.apply(baseline_predict)
    m_base = evaluate(df.category, [b[0] for b in base], df.priority, [b[1] for b in base])
    print(format_metrics(m_base, f"Baseline mots-clés – {name}") + "\n")

    preds = load_model().predict_many(df.text)
    df["cat_pred"] = [p["category"] for p in preds]
    df["prio_pred"] = [p["priority"] for p in preds]
    df["confidence"] = [p["confidence"] for p in preds]
    df["status"] = [p["status"] for p in preds]
    df["rules_fired"] = [";".join(p["rules_fired"]) for p in preds]
    m = evaluate(df.category, df.cat_pred, df.priority, df.prio_pred)
    print(format_metrics(m, f"HealthTri – {name}"))
    print(f"Envoyées en tri manuel : {(df.status == 'tri_manuel').mean():.1%}\n")
    print(per_class_report(df.category, df.cat_pred, df.priority, df.prio_pred))

    for by in ["style", "auteur"]:
        if by in df.columns and df[by].ne("").any():
            print(f"Par {by} :\n{breakdown(df, by).to_string(index=False)}\n")

    out = ROOT / "reports"
    save_confusions(df.category, df.cat_pred, df.priority, df.prio_pred, out / f"confusion_{name}.png", name)
    df.to_csv(out / f"predictions_{name}.csv", index=False, encoding="utf-8")
    print(f"Prédictions -> reports/predictions_{name}.csv | matrices -> reports/confusion_{name}.png")


if __name__ == "__main__":
    main()
