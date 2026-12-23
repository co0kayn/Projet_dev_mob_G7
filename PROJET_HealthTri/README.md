# HealthTri – tri des demandes administratives (données fictives)

Projet 6 · Hassani / Elhamzaoui / Lafdaigui / Erritouni

> 📌 **Vous reprenez le projet ? Lisez d'abord [docs/NOTES_SUITE.md](docs/NOTES_SUITE.md)** : état d'avancement,
> ce qui manque et comment continuer.

Classe chaque demande de patient par **catégorie** (rdv, facture, certificat, rectification_dossier,
reclamation, autre) et **priorité** (urgente, normale, basse). La secrétaire valide toujours la proposition.

## Installation

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Utilisation (Parties 1 et 2)

```powershell
.\.venv\Scripts\python.exe scripts\generate_data.py      # 1. génère data/processed/synthetic.csv (2 000 demandes)
.\.venv\Scripts\python.exe scripts\baseline.py           # 2. score de la baseline mots-clés
.\.venv\Scripts\python.exe scripts\train.py              # 3. entraîne, règle les seuils, teste les biais, sauvegarde le modèle
.\.venv\Scripts\python.exe scripts\evaluate.py           # 4. évalue sur le jeu de test humain data/test/test.csv
.\.venv\Scripts\python.exe -m healthtri.classify "Bonjour, ma facture est fausse"
```

Résultats détaillés : [reports/RESULTATS.md](reports/RESULTATS.md).

## Pour les autres parties

```python
from healthtri.classify import classify
classify("texte de la demande")
# {"category": "facture", "priority": "normale", "confidence": 0.97,
#  "explanation": {"top_words": [...], "rules_fired": [...]}, "status": "a_valider" | "tri_manuel"}
```

- Le format commun d'une demande est dans [healthtri/schema.py](healthtri/schema.py).
- La colonne `gold_date / gold_dossier / gold_nom` de `synthetic.csv` sert à tester l'extraction (Partie 4).
  Les n° de dossier peuvent être en minuscules dans les messages SMS (`ht-123456`).

## Jeu de test humain (tout le groupe)

Lire [docs/guide_annotation.md](docs/guide_annotation.md), copier `data/test/test_template.csv` vers
`data/test/test.csv` et écrire 75 demandes chacun, **sans regarder le générateur**.

## Arborescence

```
healthtri/   schema.py (contrat) · rules.py (règles + baseline) · model.py · classify.py · evaluation.py
scripts/     generate_data.py · baseline.py · train.py · evaluate.py
data/        processed/synthetic.csv · test/test_template.csv
docs/        NOTES_SUITE.md (passation) · guide_annotation.md
models/      healthtri_v1.joblib
reports/     RESULTATS.md · resultats_validation.json · confusion_*.png · erreurs_validation.csv
```
