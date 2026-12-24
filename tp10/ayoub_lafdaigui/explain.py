"""Expliquer le modèle : quelles variables comptent en général, et pourquoi telle alerte.

Le modèle est une régression logistique sur des variables standardisées. Pour un tel modèle, les valeurs
SHAP se calculent exactement : la contribution d'une variable est son coefficient multiplié par sa valeur
standardisée. Base + somme des contributions = le logit, et sigmoïde(logit) = la probabilité du modèle.

Usage : python -m maintai.explain
        python -m maintai.explain --temperature 72.5 --vibration 6.1 --charge 85 --heures 15000
"""
import argparse
import math
import sys

import joblib
import pandas as pd
from sklearn.inspection import permutation_importance

from maintai.config import FEATURES, SEED, get_settings
from maintai.data import load_data, split


def importance_globale(model) -> dict:
    """Le coefficient de chaque variable standardisée : l'effet d'un écart-type sur le logit."""
    coefficients = model.named_steps["clf"].coef_[0].tolist()
    return {variable: round(c, 3) for variable, c in zip(FEATURES, coefficients, strict=True)}


def importance_permutation(model, X, y, n_repeats: int = 10) -> dict:
    """La baisse de précision moyenne (average precision) quand on mélange une variable."""
    r = permutation_importance(model, X, y, scoring="average_precision", n_repeats=n_repeats, random_state=SEED)
    return {f: round(float(v), 3) for f, v in zip(FEATURES, r.importances_mean)}


def contributions(model, releve: dict) -> dict:
    """Valeurs SHAP exactes d'un relevé, sur l'échelle du logit."""
    clf = model.named_steps["clf"]
    # [FEATURES] remet les colonnes dans l'ordre de l'entraînement, quel que soit l'ordre des champs reçus
    standardise = model.named_steps["scale"].transform(pd.DataFrame([releve])[FEATURES])[0]
    parts = dict(zip(FEATURES, (clf.coef_[0] * standardise).tolist(), strict=True))
    base = float(clf.intercept_[0])
    logit = base + sum(parts.values())          # on additionne avant d'arrondir
    ordre = sorted(parts, key=lambda variable: abs(parts[variable]), reverse=True)
    return {
        "base": round(base, 3),
        "contributions": {variable: round(parts[variable], 3) for variable in ordre},
        "logit": round(logit, 3),
        "probabilite": round(1 / (1 + math.exp(-logit)), 4),
    }


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="python -m maintai.explain")
    p.add_argument("--temperature", type=float, default=72.5)
    p.add_argument("--vibration", type=float, default=6.1)
    p.add_argument("--charge", type=float, default=85.0)
    p.add_argument("--heures", type=float, default=15000)
    a = p.parse_args(sys.argv[1:] if argv is None else argv)
    s = get_settings()
    model = joblib.load(s.model_path)
    _, X_test, _, y_test = split(load_data(s.data_path))
    print("Coefficients (effet d'un écart-type sur le logit) :", importance_globale(model))
    print("Importance par permutation (baisse de l'average precision) :", importance_permutation(model, X_test, y_test))
    releve = {"temperature_c": a.temperature, "vibration_mm_s": a.vibration, "load_pct": a.charge,
              "runtime_hours": a.heures}
    e = contributions(model, releve)
    print(f"Relevé : {releve}")
    print(f"  base (relevé moyen) : {e['base']:+.3f}")
    for f, v in e["contributions"].items():
        print(f"  {f:16s} {v:+.3f}")
    print(f"  logit = {e['logit']:+.3f}  ->  probabilité {e['probabilite']:.4f}")
    print(f"  le modèle donne : {model.predict_proba(pd.DataFrame([releve])[FEATURES])[0, 1]:.4f}")


if __name__ == "__main__":
    main()
