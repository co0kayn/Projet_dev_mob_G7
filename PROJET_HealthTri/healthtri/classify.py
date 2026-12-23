"""Point d'entrée de la Partie 2 pour les autres parties (pipeline, interface).

    from healthtri.classify import classify
    classify("Bonjour, ma facture de 120 € est fausse")
    -> {"category": ..., "priority": ..., "confidence": ..., "explanation": {...}, "status": ...}

En ligne de commande :  python -m healthtri.classify "texte de la demande"
"""
import json
import sys
from functools import lru_cache
from pathlib import Path

import joblib

MODEL_PATH = Path(__file__).resolve().parents[1] / "models" / "healthtri_v1.joblib"


@lru_cache(maxsize=1)
def load_model():
    # joblib (pickle) exécute du code au chargement : on ne charge QUE le modèle produit par
    # scripts/train.py dans ce dépôt, jamais un fichier .joblib reçu d'ailleurs.
    return joblib.load(MODEL_PATH)


def classify(text: str) -> dict:
    return load_model().classify(text)


if __name__ == "__main__":
    texts = sys.argv[1:] or ["Bonjour, je voudrais déplacer mon rendez-vous du 12/11 avec le Dr Martin."]
    for t in texts:
        print(t)
        print(json.dumps(classify(t), ensure_ascii=False, indent=2))
