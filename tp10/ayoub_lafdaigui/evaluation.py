"""Évaluer le modèle au-delà de l'exactitude : matrice de confusion, rappel, précision, F1, et coût de chaque seuil.

Usage : python -m maintai.evaluation
        python -m maintai.evaluation --cout-panne 10000 --cout-alerte 1500
"""
import argparse
import json
import sys

import joblib
import numpy as np

from maintai.config import get_settings
from maintai.data import load_data, split

SEUILS = [round(0.05 * i, 2) for i in range(1, 20)]      # 0,05 ; 0,10 ; ... ; 0,95


def matrice_confusion(y_vrai, proba, seuil: float) -> dict:
    """Les quatre cases : vrais positifs, faux positifs, faux négatifs, vrais négatifs."""
    panne = np.asarray(y_vrai) == 1
    alerte = np.asarray(proba) >= seuil          # >= : la même règle que Predictor.predict dans l'API
    # int() : json.dumps refuse les entiers de numpy
    return {
        "vp": int(np.sum(alerte & panne)),
        "fp": int(np.sum(alerte & ~panne)),
        "fn": int(np.sum(~alerte & panne)),
        "vn": int(np.sum(~alerte & ~panne)),
    }


def _ratio(numerateur: float, denominateur: float) -> float:
    """Une division qui rend 0 quand elle est impossible (aucune alerte, aucune panne)."""
    return numerateur / denominateur if denominateur else 0.0


def metriques(m: dict) -> dict:
    """Rappel, précision et F1 à partir de la matrice ; 0 quand la division est impossible."""
    return {
        "rappel": round(_ratio(m["vp"], m["vp"] + m["fn"]), 3),
        "precision": round(_ratio(m["vp"], m["vp"] + m["fp"]), 3),
        # F1 écrit avec les cases : pas d'arrondi intermédiaire du rappel et de la précision
        "f1": round(_ratio(2 * m["vp"], 2 * m["vp"] + m["fp"] + m["fn"]), 3),
    }


def cout(m: dict, cout_panne: float, cout_alerte: float) -> float:
    """Une panne ratée coûte cout_panne ; une fausse alerte coûte cout_alerte."""
    return cout_panne * m["fn"] + cout_alerte * m["fp"]


def balayer(y_vrai, proba, cout_panne: float, cout_alerte: float, seuils=SEUILS) -> list[dict]:
    """Une ligne par seuil : la matrice, les métriques et le coût."""
    lignes = []
    for s in seuils:
        m = matrice_confusion(y_vrai, proba, s)
        lignes.append({"seuil": s, **m, **metriques(m), "cout": cout(m, cout_panne, cout_alerte)})
    return lignes


def meilleur_seuil(lignes: list[dict]) -> dict:
    """Le seuil de plus faible coût ; à coût égal, le plus haut (moins d'alertes)."""
    cout_min = min(ligne["cout"] for ligne in lignes)
    return max((ligne for ligne in lignes if ligne["cout"] == cout_min), key=lambda ligne: ligne["seuil"])


def seuil_theorique(cout_panne: float, cout_alerte: float) -> float:
    """Le seuil qui minimise le coût si les probabilités du modèle sont justes (bien calibrées)."""
    # Alerter coûte (1 - p) × cout_alerte en moyenne, se taire coûte p × cout_panne : on alerte dès que
    # le second dépasse le premier, donc à partir de p = cout_alerte / (cout_alerte + cout_panne)
    return cout_alerte / (cout_alerte + cout_panne)


def main(argv: list[str] | None = None) -> dict:
    p = argparse.ArgumentParser(prog="python -m maintai.evaluation")
    p.add_argument("--cout-panne", type=float, default=10000, help="coût d'une panne ratée (dirhams)")
    p.add_argument("--cout-alerte", type=float, default=1500, help="coût d'une fausse alerte (dirhams)")
    args = p.parse_args(sys.argv[1:] if argv is None else argv)
    s = get_settings()
    model = joblib.load(s.model_path)
    _, X_test, _, y_test = split(load_data(s.data_path))
    proba = model.predict_proba(X_test)[:, 1]
    lignes = balayer(list(y_test), list(proba), args.cout_panne, args.cout_alerte)
    meilleur = meilleur_seuil(lignes)
    print(f"{'seuil':>6} {'VP':>4} {'FP':>4} {'FN':>4} {'VN':>4} {'rappel':>7} {'précision':>9} {'F1':>6} {'coût (DH)':>11}")
    for ligne in lignes:
        marque = "  <- le moins cher" if ligne is meilleur else ""
        print(f"{ligne['seuil']:6.2f} {ligne['vp']:4d} {ligne['fp']:4d} {ligne['fn']:4d} {ligne['vn']:4d} "
              f"{ligne['rappel']:7.3f} {ligne['precision']:9.3f} {ligne['f1']:6.3f} {ligne['cout']:11,.0f}{marque}")
    theorie = seuil_theorique(args.cout_panne, args.cout_alerte)
    print(f"Seuil théorique : {theorie:.3f} ; seuil mesuré le moins cher : {meilleur['seuil']:.2f}")
    print(f"Pour l'adopter : python -m maintai.train --threshold {meilleur['seuil']}")
    resultat = {"cout_panne": args.cout_panne, "cout_alerte": args.cout_alerte, "seuil_theorique": round(theorie, 3),
                "meilleur": meilleur, "lignes": lignes}
    (s.models_dir / "evaluation.json").write_text(json.dumps(resultat, indent=2), encoding="utf-8")
    return resultat


if __name__ == "__main__":
    main()
