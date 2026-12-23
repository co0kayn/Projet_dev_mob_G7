"""Modèles de classification HealthTri (Partie 2).

- Catégorie : TF-IDF (mots 1-2 + caractères 2-5) + régression logistique.
- Priorité  : même représentation + régression logistique, combinée aux règles d'alerte :
    1. une règle d'alerte se déclenche            -> urgente (filet de sécurité)
    2. sinon P(urgente) >= seuil_urgent           -> urgente (seuil réglé pour rappel >= 95 %)
    3. sinon P(urgente) >= garde_basse, ou soin / intervention dans les prochains jours (règle 4 du guide)
                                                  -> jamais « basse », au pire « normale »
    4. sinon la plus probable entre normale / basse
- Confiance : probabilité de la catégorie prédite ; sous `seuil_confiance` -> tri manuel.
  (La priorité n'a pas besoin de confiance : son seuil est déjà réglé pour ne pas rater d'urgence.)
"""
import re

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.feature_extraction.text import TfidfVectorizer

from .rules import normalize, soin_imminent, urgency_rules


# Mots vides exclus de l'affichage des explications (pas du modèle)
MOTS_VIDES = set("""le la les l un une des du de d a au aux et ou en dans pour par sur avec sans ce cet cette ces
mon ma mes ton ta tes son sa ses notre nos votre vos leur leurs je j tu il elle on nous vous ils elles me m te t se s
que qu qui quoi est suis ai as avez sont pas ne n y dr 0 numdossier montant bonjour merci""".split())


def preprocess(text: str) -> str:
    """Minuscules, sans accents, numéros de dossier / montants / chiffres masqués."""
    t = normalize(text)
    t = re.sub(r"\bht-?\d+\b", " numdossier ", t)
    t = re.sub(r"\d+\s?(?:€|euros?)", " montant ", t)
    t = re.sub(r"\d+", " 0 ", t)
    return re.sub(r"\s+", " ", t).strip()


def make_pipeline(C: float = 10.0) -> Pipeline:
    features = FeatureUnion([
        ("word", TfidfVectorizer(preprocessor=preprocess, ngram_range=(1, 2), min_df=2, sublinear_tf=True)),
        ("char", TfidfVectorizer(preprocessor=preprocess, analyzer="char_wb", ngram_range=(2, 5), min_df=2,
                                 sublinear_tf=True)),
    ])
    return Pipeline([("feat", features),
                     ("lr", LogisticRegression(C=C, max_iter=5000, class_weight="balanced"))])


def decide_priority(p: dict, rules_fired: list, seuil_urgent: float, garde_basse: float,
                    soin_proche: bool = False) -> tuple:
    """Renvoie (priorité, confiance)."""
    if rules_fired:
        return "urgente", 1.0
    if p["urgente"] >= seuil_urgent:
        return "urgente", p["urgente"]
    if p["basse"] > p["normale"] and p["urgente"] < garde_basse and not soin_proche:
        return "basse", p["basse"]
    return "normale", max(p["normale"], p["basse"])


class HealthTriModel:
    def __init__(self, cat_model, prio_model, seuil_urgent=0.5, garde_basse=0.1, seuil_confiance=0.5,
                 version="v1", infos=None):
        self.cat_model = cat_model
        self.prio_model = prio_model
        self.seuil_urgent = seuil_urgent
        self.garde_basse = garde_basse
        self.seuil_confiance = seuil_confiance
        self.version = version
        self.infos = infos or {}

    # ---- prédiction en lot (évaluation) ----
    def predict_many(self, texts) -> list:
        texts = list(texts)
        cat_proba = self.cat_model.predict_proba(texts)
        prio_proba = self.prio_model.predict_proba(texts)
        cat_classes = self.cat_model.classes_
        prio_classes = list(self.prio_model.classes_)
        out = []
        for text, cp, pp in zip(texts, cat_proba, prio_proba):
            rules = urgency_rules(text)
            prio, _ = decide_priority(dict(zip(prio_classes, pp)), rules, self.seuil_urgent, self.garde_basse,
                                      soin_imminent(text))
            cat = cat_classes[int(np.argmax(cp))]
            conf = float(cp.max())
            out.append({"category": cat, "priority": prio, "confidence": round(conf, 3),
                        "p_urgente": round(float(pp[prio_classes.index("urgente")]), 3),
                        "rules_fired": rules,
                        "status": "a_valider" if conf >= self.seuil_confiance else "tri_manuel"})
        return out

    # ---- explication : mots les plus influents pour la catégorie prédite ----
    def top_words(self, text: str, category: str, k: int = 5) -> list:
        feat = self.cat_model.named_steps["feat"]
        lr = self.cat_model.named_steps["lr"]
        x = feat.transform([text]).toarray()[0]
        idx = list(lr.classes_).index(category)
        contrib = x * lr.coef_[idx]
        names = feat.get_feature_names_out()
        order = np.argsort(contrib)[::-1]
        words = []
        for i in order:
            if contrib[i] <= 0 or len(words) >= k:
                break
            if names[i].startswith("word__"):
                w = names[i].split("__", 1)[1]
                if not all(tok in MOTS_VIDES for tok in w.split()):
                    words.append(w)
        return words

    # ---- interface du contrat partagé ----
    def classify(self, text: str) -> dict:
        r = self.predict_many([text])[0]
        return {
            "category": r["category"],
            "priority": r["priority"],
            "confidence": r["confidence"],
            "explanation": {"top_words": self.top_words(text, r["category"]), "rules_fired": r["rules_fired"]},
            "status": r["status"],
        }
