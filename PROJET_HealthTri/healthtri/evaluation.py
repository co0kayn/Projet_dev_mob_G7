"""Métriques communes à tout le projet (baseline, modèles, jeu de test humain).

Critères d'acceptation (étude de conception, section 5) :
  - rappel « urgente » >= 95 %
  - F1 macro catégories >= 85 %
  - 0 demande urgente classée « basse »
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.metrics import (accuracy_score, classification_report, confusion_matrix,  # noqa: E402
                             ConfusionMatrixDisplay, f1_score, precision_score, recall_score)

from .schema import CATEGORIES, PRIORITES  # noqa: E402

SEUIL_RAPPEL_URGENT = 0.95
SEUIL_F1_MACRO = 0.85


def evaluate(cat_true, cat_pred, prio_true, prio_pred) -> dict:
    cat_true, cat_pred = list(cat_true), list(cat_pred)
    prio_true, prio_pred = list(prio_true), list(prio_pred)
    urg_true = [p == "urgente" for p in prio_true]
    urg_pred = [p == "urgente" for p in prio_pred]
    m = {
        "n": len(cat_true),
        "cat_accuracy": accuracy_score(cat_true, cat_pred),
        "cat_f1_macro": f1_score(cat_true, cat_pred, labels=CATEGORIES, average="macro", zero_division=0),
        "prio_accuracy": accuracy_score(prio_true, prio_pred),
        "prio_f1_macro": f1_score(prio_true, prio_pred, labels=PRIORITES, average="macro", zero_division=0),
        "urgent_recall": recall_score(urg_true, urg_pred, zero_division=0),
        "urgent_precision": precision_score(urg_true, urg_pred, zero_division=0),
        "n_urgent": sum(urg_true),
        "urgent_missed": sum(t and not p for t, p in zip(urg_true, urg_pred)),
        "urgent_as_basse": sum(t == "urgente" and p == "basse" for t, p in zip(prio_true, prio_pred)),
        "both_correct": sum(a == b and c == d for a, b, c, d in zip(cat_true, cat_pred, prio_true, prio_pred)) / max(len(cat_true), 1),
    }
    m["accepte"] = (m["urgent_recall"] >= SEUIL_RAPPEL_URGENT and m["cat_f1_macro"] >= SEUIL_F1_MACRO
                    and m["urgent_as_basse"] == 0)
    return m


def format_metrics(m: dict, title: str = "") -> str:
    ok = lambda b: "OK " if b else "NON"  # noqa: E731
    lines = [f"=== {title} (n={m['n']}) ===" if title else f"(n={m['n']})",
             f"Catégorie  : exactitude {m['cat_accuracy']:.1%} | F1 macro {m['cat_f1_macro']:.1%}  [{ok(m['cat_f1_macro'] >= SEUIL_F1_MACRO)} >= 85 %]",
             f"Priorité   : exactitude {m['prio_accuracy']:.1%} | F1 macro {m['prio_f1_macro']:.1%}",
             f"Urgent     : rappel {m['urgent_recall']:.1%} [{ok(m['urgent_recall'] >= SEUIL_RAPPEL_URGENT)} >= 95 %] | précision {m['urgent_precision']:.1%}"
             f" | ratées {m['urgent_missed']}/{m['n_urgent']} | urgente->basse : {m['urgent_as_basse']} [{ok(m['urgent_as_basse'] == 0)} = 0]",
             f"Catégorie ET priorité justes : {m['both_correct']:.1%}",
             f"Critères d'acceptation : {'ATTEINTS' if m['accepte'] else 'NON ATTEINTS'}"]
    return "\n".join(lines)


def per_class_report(cat_true, cat_pred, prio_true, prio_pred) -> str:
    return ("--- Catégories ---\n" + classification_report(cat_true, cat_pred, labels=CATEGORIES, zero_division=0, digits=3)
            + "\n--- Priorités ---\n" + classification_report(prio_true, prio_pred, labels=PRIORITES, zero_division=0, digits=3))


def breakdown(df: pd.DataFrame, by: str, cat_pred="cat_pred", prio_pred="prio_pred") -> pd.DataFrame:
    """Métriques par sous-groupe (style, longueur…) pour les tests de biais."""
    rows = []
    for value, g in df.groupby(by):
        m = evaluate(g["category"], g[cat_pred], g["priority"], g[prio_pred])
        rows.append({by: value, "n": m["n"], "cat_accuracy": round(m["cat_accuracy"], 3),
                     "cat_f1_macro": round(m["cat_f1_macro"], 3), "urgent_recall": round(m["urgent_recall"], 3),
                     "n_urgent": m["n_urgent"], "urgent_as_basse": m["urgent_as_basse"]})
    return pd.DataFrame(rows)


def save_confusions(cat_true, cat_pred, prio_true, prio_pred, path: Path, title: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(1, 2, figsize=(14, 5.5))
    for ax, (yt, yp, labels, name) in zip(axes, [(cat_true, cat_pred, CATEGORIES, "Catégorie"),
                                                 (prio_true, prio_pred, PRIORITES, "Priorité")]):
        cm = confusion_matrix(yt, yp, labels=labels)
        ConfusionMatrixDisplay(cm, display_labels=labels).plot(ax=ax, cmap="Blues", colorbar=False, xticks_rotation=35)
        ax.set_title(f"{name} – {title}")
        ax.set_xlabel("Prédit")
        ax.set_ylabel("Vrai")
    fig.tight_layout()
    fig.savefig(path, dpi=120)
    plt.close(fig)
