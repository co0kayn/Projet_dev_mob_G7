# HealthTri – tri des demandes administratives (données fictives)

Projet 6 · Hassani / Elhamzaoui / Lafdaigui / Erritouni

> 📌 **Vous reprenez le projet ? Lisez d'abord [docs/NOTES_SUITE.md](docs/NOTES_SUITE.md)** : état d'avancement,
> ce qui reste à faire (jeu de test humain, accord entre annotateurs, relectures) et comment continuer.

HealthTri aide la secrétaire d'une clinique à trier les demandes des patients :

1. **extraction** de la date, du numéro de dossier et du nom (regex) ;
2. **catégorie** (rdv, facture, certificat, rectification_dossier, reclamation, autre) et **priorité**
   (urgente, normale, basse) par TF-IDF + régression logistique, avec des règles d'alerte en filet de sécurité ;
3. **brouillon de réponse** : recherche dans la FAQ fictive de la clinique, un LLM local choisit l'entrée qui répond,
   son texte est recopié (aucune information inventée) ;
4. **interface** : file d'attente triée par priorité, explications, brouillon modifiable, validation et journal SQLite.

La secrétaire valide toujours : le système propose, il ne décide pas et n'envoie rien.

## Installation

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
ollama pull qwen3-embedding:0.6b     # recherche dans la FAQ (~640 Mo) – https://ollama.com
ollama pull qwen3:8b                 # vérification des brouillons (~5 Go, rapide avec une carte graphique)
```

Sans Ollama, tout fonctionne en mode dégradé : classification et extraction normales, brouillon réduit à un accusé de
réception avec des passages de FAQ à vérifier.

## Lancer l'interface (démo)

```powershell
.\.venv\Scripts\python.exe -m streamlit run app\streamlit_app.py
```

Dans la barre latérale : saisir son nom, puis « Importer la boîte de réception de démonstration ».
Scénario de démonstration : [docs/DEMO.md](docs/DEMO.md).

## En ligne de commande

```powershell
.\.venv\Scripts\python.exe -m healthtri.classify "Bonjour, ma facture est fausse"
.\.venv\Scripts\python.exe -m healthtri.draft "Bonjour, je voudrais annuler mon rendez-vous de jeudi"
.\.venv\Scripts\python.exe -m healthtri.pipeline data\demo\boite_de_reception.csv   # importe dans data/healthtri.db
```

## Entraîner et évaluer

```powershell
.\.venv\Scripts\python.exe scripts\generate_data.py       # 2 000 demandes synthétiques (graine fixe)
.\.venv\Scripts\python.exe scripts\baseline.py            # baseline mots-clés
.\.venv\Scripts\python.exe scripts\train.py               # entraîne, règle les seuils, tests de biais, sauvegarde
.\.venv\Scripts\python.exe scripts\evaluate.py            # jeu de test humain data/test/test.csv (une seule fois)
.\.venv\Scripts\python.exe scripts\agreement.py           # accord entre annotateurs sur le jeu de test
.\.venv\Scripts\python.exe scripts\evaluate_rag.py        # recherche dans la FAQ
.\.venv\Scripts\python.exe scripts\evaluate_drafts.py     # brouillons complets, à noter à la main
.\.venv\Scripts\python.exe scripts\evaluate_extraction.py # extraction
.\.venv\Scripts\python.exe -m pytest                       # 100 tests, sans Ollama
```

Résultats : [reports/RESULTATS.md](reports/RESULTATS.md) (classification) ·
[reports/RESULTATS_RAG.md](reports/RESULTATS_RAG.md) (brouillons) · brouillon du rapport : [docs/RAPPORT.md](docs/RAPPORT.md).

## Arborescence

```
healthtri/   schema.py (contrat commun) · rules.py (règles + baseline) · model.py · classify.py · evaluation.py
             rag.py (recherche FAQ) · draft.py (brouillons) · llm.py (Ollama)
             extract.py (regex) · pipeline.py (chaîne complète) · storage.py (SQLite)
app/         streamlit_app.py (interface secrétaire)
scripts/     generate_data · baseline · train · evaluate · agreement · evaluate_rag · evaluate_drafts · evaluate_extraction
tests/       test_rag · test_draft · test_extract · test_pipeline
data/        processed/synthetic.csv · faq/<catégorie>.md · demo/boite_de_reception.csv
             test/test_template.csv · test/reannotation_template.csv · test/rag_questions.csv
docs/        NOTES_SUITE.md (passation) · guide_annotation.md · DEMO.md · RAPPORT.md
models/      healthtri_v1.joblib
reports/     RESULTATS.md · RESULTATS_RAG.md · train_log.txt · brouillons_*.csv · rag_recherche_*.json · confusion_*.png
```
