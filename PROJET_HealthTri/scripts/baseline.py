"""Baseline : tri par mots-clés uniquement (sans apprentissage).

Usage : python scripts/baseline.py [--data data/processed/synthetic.csv]
Le chiffre à mettre dans l'étude de conception est celui obtenu sur le jeu de test humain
(data/test/test.csv) une fois qu'il existe.
"""
import argparse
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from healthtri.evaluation import evaluate, format_metrics, save_confusions  # noqa: E402
from healthtri.rules import baseline_predict  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(ROOT / "data" / "processed" / "synthetic.csv"))
    args = ap.parse_args()

    df = pd.read_csv(args.data)
    preds = df["text"].apply(baseline_predict)
    df["cat_pred"] = [p[0] for p in preds]
    df["prio_pred"] = [p[1] for p in preds]

    m = evaluate(df.category, df.cat_pred, df.priority, df.prio_pred)
    name = Path(args.data).stem
    print(format_metrics(m, f"Baseline mots-clés – {name}"))
    save_confusions(df.category, df.cat_pred, df.priority, df.prio_pred,
                    ROOT / "reports" / f"confusion_baseline_{name}.png", f"baseline ({name})")


if __name__ == "__main__":
    main()
