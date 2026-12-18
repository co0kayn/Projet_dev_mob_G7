"""Dérive des données : les relevés reçus par l'API ressemblent-ils encore aux données d'entraînement ?

Pour chaque variable, on compare la moyenne des relevés reçus à celle de l'entraînement,
en nombre d'écarts-types de l'entraînement. Au-delà de la limite, on signale une dérive.

Usage : python -m maintai.drift                 (lit data/sensors.csv et logs/predictions.jsonl)
        python -m maintai.drift --limit 0.3
Code de sortie : 0 si tout va bien, 1 si une variable dérive (utilisable dans un script ou la CI).
"""
import argparse
import sys
from pathlib import Path

import pandas as pd

from maintai.config import FEATURES, get_settings
from maintai.data import load_data

LIMIT = 0.5      # écart des moyennes, en écarts-types de l'entraînement
MIN_ROWS = 30    # en dessous, la moyenne des relevés reçus n'est pas fiable


def mean_shift(reference: pd.Series, current: pd.Series) -> float:
    """Écart entre les deux moyennes, en écarts-types de la référence (0 = identiques)."""
    std = reference.std(ddof=1)
    if pd.isna(std) or std == 0:
        return 0.0 if current.mean() == reference.mean() else float("inf")
    return abs(float(current.mean() - reference.mean())) / float(std)


def drift_report(reference: pd.DataFrame, current: pd.DataFrame, limit: float = LIMIT) -> dict:
    report = {}
    for feature in FEATURES:
        shift = mean_shift(reference[feature], current[feature])
        report[feature] = {"shift": round(shift, 2), "drift": shift > limit}
    return report


def load_predictions(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame(columns=FEATURES)
    return pd.read_json(path, lines=True)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m maintai.drift")
    p.add_argument("--limit", type=float, default=LIMIT, help="écart toléré, en écarts-types")
    args = p.parse_args(argv)
    settings = get_settings()
    reference = load_data(settings.data_path)
    current = load_predictions(settings.predictions_log)
    if len(current) < MIN_ROWS:
        print(f"{len(current)} relevés reçus : il en faut au moins {MIN_ROWS} pour juger.")
        return 0
    report = drift_report(reference, current, args.limit)
    print(f"{len(current)} relevés reçus, comparés à {len(reference)} relevés d'entraînement")
    for feature, r in report.items():
        print(f"  {feature:<16} écart {r['shift']:>5.2f}   {'DÉRIVE' if r['drift'] else 'ok'}")
    drifting = [f for f, r in report.items() if r["drift"]]
    if drifting:
        print(f"Dérive sur : {', '.join(drifting)}. Vérifiez les capteurs, puis réentraînez si besoin.")
        return 1
    print("Pas de dérive.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
