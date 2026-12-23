"""Entraînement HealthTri (Partie 2) + validation et tests de biais (Partie 1).

Usage : python scripts/train.py

Étapes :
 1. Séparation entraînement / validation fixée par le générateur (colonne `split`) : la validation
    n'utilise que des phrases jamais vues, pour mesurer la généralisation à de nouvelles formulations.
 2. Choix de C (régularisation) par validation croisée groupée sur l'entraînement.
 3. Réglage des seuils sur des prédictions hors-échantillon (out-of-fold) de l'entraînement :
    - seuil_urgent  : le plus haut seuil qui garde un rappel « urgente » >= 97 % (marge sur l'objectif de 95 %)
    - seuil_confiance : sous ce seuil, la demande part en tri manuel
 4. Évaluation sur la validation : règles seules / ML seul / système combiné + tests de biais.
 5. Ré-entraînement sur les 2 000 demandes et sauvegarde de models/healthtri_v1.joblib.
"""
import json
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.model_selection import GridSearchCV, GroupKFold, cross_val_predict

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from healthtri.evaluation import (breakdown, evaluate, format_metrics, per_class_report,  # noqa: E402
                                  save_confusions)
from healthtri.model import HealthTriModel, decide_priority, make_pipeline  # noqa: E402
from healthtri.rules import soin_imminent, urgency_rules  # noqa: E402

CIBLE_RAPPEL_REGLAGE = 0.97
CIBLE_PRECISION_CONFIANCE = 0.95
GARDE_BASSE_MIN = 0.05
GRILLE_C = [1, 3, 10, 30]
REPORTS = ROOT / "reports"
MODELS = ROOT / "models"


def tune_C(X, y, groups, name):
    gs = GridSearchCV(make_pipeline(), {"lr__C": GRILLE_C}, cv=GroupKFold(5), scoring="f1_macro", n_jobs=-1)
    gs.fit(X, y, groups=groups)
    scores = dict(zip(GRILLE_C, np.round(gs.cv_results_["mean_test_score"], 3)))
    print(f"  {name} : F1 macro (CV groupée) par C = {scores} -> C = {gs.best_params_['lr__C']}")
    return gs.best_params_["lr__C"]


def tune_seuil_urgent(p_urg, rules_fired, is_urgent):
    best = 0.05
    for t in np.round(np.arange(0.05, 0.96, 0.01), 2):
        pred = rules_fired | (p_urg >= t)
        if pred[is_urgent].mean() >= CIBLE_RAPPEL_REGLAGE:
            best = float(t)
    return best


def priorities_from_proba(proba, classes, texts, seuil_urgent, garde_basse):
    out = []
    for pp, text in zip(proba, texts):
        out.append(decide_priority(dict(zip(classes, pp)), urgency_rules(text), seuil_urgent, garde_basse,
                                   soin_imminent(text)))
    return [o[0] for o in out], np.array([o[1] for o in out])


def tune_garde_basse(proba, classes, texts, y_prio, seuil_urgent):
    """Garde = 1er centile de P(urgente) parmi les urgences (hors-échantillon) non couvertes par les règles :
    99 % des vraies urgences ont une probabilité au-dessus et ne peuvent donc jamais finir en « basse ».
    (Prendre la garde la plus permissive qui passe en out-of-fold s'est révélé trop optimiste.)"""
    p_urg = proba[:, classes.index("urgente")]
    mask = (y_prio == "urgente") & np.array([not urgency_rules(t) for t in texts])
    g = float(np.quantile(p_urg[mask], 0.01)) if mask.any() else GARDE_BASSE_MIN
    return round(max(GARDE_BASSE_MIN, min(g, seuil_urgent)), 3)


def main():
    REPORTS.mkdir(exist_ok=True)
    MODELS.mkdir(exist_ok=True)
    df = pd.read_csv(ROOT / "data" / "processed" / "synthetic.csv", keep_default_na=False)
    df["urgence_implicite"] = df.urgence_implicite.astype(str) == "True"

    # 1. Séparation fixée par le générateur : la validation n'utilise que des phrases jamais vues
    tr = df[df.split == "train"].reset_index(drop=True)
    va = df[df.split == "validation"].reset_index(drop=True)
    print(f"Entraînement : {len(tr)} demandes / {tr.coeur_id.nunique()} phrases cœur | "
          f"Validation : {len(va)} demandes / {va.coeur_id.nunique()} phrases cœur jamais vues")
    # Groupes pour la validation croisée interne : la catégorie est portée par la phrase cœur,
    # la priorité par l'indice ajouté (s'il y en a un) -> on groupe sur ce qui porte le signal.
    g_cat = tr.coeur_id
    g_prio = np.where(tr.indice_id != "", tr.indice_id, tr.coeur_id)

    # 2. Choix de C
    print("\n[1] Choix de la régularisation")
    C_cat = tune_C(tr.text, tr.category, g_cat, "catégorie")
    C_prio = tune_C(tr.text, tr.priority, g_prio, "priorité ")

    # 3. Réglage des seuils sur prédictions out-of-fold
    print("\n[2] Réglage des seuils (prédictions hors-échantillon)")
    gkf = GroupKFold(5)
    oof_cat = cross_val_predict(make_pipeline(C_cat), tr.text, tr.category, groups=g_cat, cv=gkf,
                                method="predict_proba", n_jobs=-1)
    oof_prio = cross_val_predict(make_pipeline(C_prio), tr.text, tr.priority, groups=g_prio, cv=gkf,
                                 method="predict_proba", n_jobs=-1)
    cat_classes = np.array(sorted(tr.category.unique()))
    prio_classes = sorted(tr.priority.unique())
    p_urg = oof_prio[:, prio_classes.index("urgente")]
    rules_fired = np.array([bool(urgency_rules(t)) for t in tr.text])
    seuil_urgent = tune_seuil_urgent(p_urg, rules_fired, (tr.priority == "urgente").values)
    print(f"  seuil_urgent = {seuil_urgent} (rappel visé {CIBLE_RAPPEL_REGLAGE:.0%} en out-of-fold)")

    garde_basse = tune_garde_basse(oof_prio, prio_classes, tr.text, tr.priority.values, seuil_urgent)
    print(f"  garde_basse = {garde_basse} (1er centile de P(urgente) des urgences hors règles)")
    prio_pred, _ = priorities_from_proba(oof_prio, prio_classes, tr.text, seuil_urgent, garde_basse)
    oof_m = evaluate(tr.category, cat_classes[oof_cat.argmax(1)], tr.priority, prio_pred)
    print(f"  (out-of-fold : F1 macro catégorie {oof_m['cat_f1_macro']:.1%}, rappel urgent {oof_m['urgent_recall']:.1%})")
    cat_pred = cat_classes[oof_cat.argmax(1)]
    conf = oof_cat.max(1)
    correct = cat_pred == tr.category.values
    seuil_confiance, table = 0.9, []
    for c in np.round(np.arange(0.30, 0.91, 0.05), 2):
        kept = conf >= c
        acc = correct[kept].mean() if kept.any() else 1.0
        table.append({"seuil": c, "couverture_auto": round(kept.mean(), 3), "exactitude_gardees": round(acc, 3)})
    for row in table:
        if row["exactitude_gardees"] >= CIBLE_PRECISION_CONFIANCE:
            seuil_confiance = float(row["seuil"])
            break
    print("  Couverture / exactitude selon le seuil de confiance :")
    print("  " + pd.DataFrame(table).to_string(index=False).replace("\n", "\n  "))
    print(f"  seuil_confiance = {seuil_confiance}")

    # 4. Évaluation sur la validation (gabarits jamais vus)
    print("\n[3] Évaluation sur la validation (gabarits jamais vus)")
    cat_m = make_pipeline(C_cat).fit(tr.text, tr.category)
    prio_m = make_pipeline(C_prio).fit(tr.text, tr.priority)
    model = HealthTriModel(cat_m, prio_m, seuil_urgent, garde_basse, seuil_confiance)
    preds = model.predict_many(va.text)
    va["cat_pred"] = [p["category"] for p in preds]
    va["prio_pred"] = [p["priority"] for p in preds]
    va["confidence"] = [p["confidence"] for p in preds]
    va["status"] = [p["status"] for p in preds]
    va["rules_fired"] = [";".join(p["rules_fired"]) for p in preds]

    # comparaisons : règles seules / ML seul (argmax) / système combiné
    va["prio_rules_only"] = np.where(va.rules_fired != "", "urgente", "normale")
    va["prio_ml_only"] = prio_m.predict(va.text)
    is_urg = va.priority == "urgente"
    comp = pd.DataFrame([
        {"système": "Règles seules", "rappel_urgent": (va.prio_rules_only[is_urg] == "urgente").mean()},
        {"système": "ML seul (argmax)", "rappel_urgent": (va.prio_ml_only[is_urg] == "urgente").mean()},
        {"système": "Règles + ML + seuil", "rappel_urgent": (va.prio_pred[is_urg] == "urgente").mean()},
    ])
    implicit = va[va.urgence_implicite]
    comp_impl = {
        "règles": (implicit.prio_rules_only == "urgente").mean() if len(implicit) else float("nan"),
        "ML seul": (implicit.prio_ml_only == "urgente").mean() if len(implicit) else float("nan"),
        "combiné": (implicit.prio_pred == "urgente").mean() if len(implicit) else float("nan"),
    }

    m = evaluate(va.category, va.cat_pred, va.priority, va.prio_pred)
    print(format_metrics(m, "Système HealthTri – validation"))
    print("\nRappel « urgente » par approche :\n" + comp.round(3).to_string(index=False))
    print(f"Urgences implicites (n={len(implicit)}) : " + ", ".join(f"{k} {v:.1%}" for k, v in comp_impl.items()))
    manual = (va.status == "tri_manuel").mean()
    auto = va[va.status == "a_valider"]
    auto_acc = ((auto.cat_pred == auto.category) & (auto.prio_pred == auto.priority)).mean()
    print(f"Envoyées en tri manuel : {manual:.1%} | exactitude sur les autres : {auto_acc:.1%}")

    # tests de biais
    print("\n[4] Tests de biais (validation)")
    bias = {by: breakdown(va, by) for by in ["style", "longueur"]}
    for by, tab in bias.items():
        print(f"Par {by} :\n{tab.to_string(index=False)}\n")

    save_confusions(va.category, va.cat_pred, va.priority, va.prio_pred,
                    REPORTS / "confusion_validation.png", "validation")
    errors = va[(va.cat_pred != va.category) | (va.prio_pred != va.priority)]
    errors[["id", "text", "category", "cat_pred", "priority", "prio_pred", "confidence", "rules_fired", "style",
            "coeur_id", "indice_id"]].to_csv(REPORTS / "erreurs_validation.csv", index=False, encoding="utf-8")
    report_txt = per_class_report(va.category, va.cat_pred, va.priority, va.prio_pred)
    (REPORTS / "validation_par_classe.txt").write_text(report_txt, encoding="utf-8")

    # 5. Modèle final sur toutes les données
    print("[5] Ré-entraînement sur les 2 000 demandes")
    final = HealthTriModel(make_pipeline(C_cat).fit(df.text, df.category),
                           make_pipeline(C_prio).fit(df.text, df.priority),
                           seuil_urgent, garde_basse, seuil_confiance, version="v1",
                           infos={"C_cat": C_cat, "C_prio": C_prio, "n_train": len(df)})
    joblib.dump(final, MODELS / "healthtri_v1.joblib")

    summary = {
        "hyperparametres": {"C_cat": C_cat, "C_prio": C_prio, "seuil_urgent": seuil_urgent,
                            "garde_basse": garde_basse, "seuil_confiance": seuil_confiance},
        "validation": {k: (round(v, 4) if isinstance(v, float) else v) for k, v in m.items()},
        "rappel_urgent_par_approche": {r["système"]: round(r["rappel_urgent"], 4) for _, r in comp.iterrows()},
        "rappel_urgences_implicites": {k: round(v, 4) for k, v in comp_impl.items()},
        "tri_manuel": round(manual, 4), "exactitude_hors_tri_manuel": round(auto_acc, 4),
        "biais": {by: tab.to_dict(orient="records") for by, tab in bias.items()},
        "seuils_confiance": table,
    }
    (REPORTS / "resultats_validation.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False,
                                                                  default=str), encoding="utf-8")
    print(f"Modèle -> {(MODELS / 'healthtri_v1.joblib').relative_to(ROOT)} | rapports -> reports/")


if __name__ == "__main__":
    main()

