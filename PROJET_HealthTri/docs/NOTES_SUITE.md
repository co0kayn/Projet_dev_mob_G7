# Notes de passation – où on en est et ce qu'il reste à faire

*Dernière mise à jour : 27/12/2026 – les 4 parties sont codées et testées ; jeu de test écrit (par Claude) et évalué ; il reste l'accord entre annotateurs et les relectures (§ 2).*

À lire en premier. Résultats détaillés : [reports/RESULTATS.md](../reports/RESULTATS.md) (Parties 1 et 2),
[reports/RESULTATS_RAG.md](../reports/RESULTATS_RAG.md) (Partie 3), brouillon du rapport : [RAPPORT.md](RAPPORT.md),
scénario de démonstration : [DEMO.md](DEMO.md).

---

## 1. État d'avancement

| Partie | État | Ce qui reste |
|---|---|---|
| **1 – Données et évaluation** | 🟡 Jeu de test écrit par Claude et évalué (§ 2.1, § 2.3) | **Accord entre annotateurs** (§ 2.2) |
| **2 – Classification** | ✅ Modèle v3 entraîné | Rien, sauf décisions de groupe (§ 3) |
| **3 – RAG / brouillons** | ✅ Recherche + vérification par le LLM + brouillons | Relectures humaines (§ 2.4) |
| **4 – Extraction, pipeline, interface, journal** | ✅ Extraction regex, pipeline, SQLite, interface Streamlit | Répéter la démo (§ 2.5) |
| Étude de conception | ✅ Mise à jour (sections 3 à 9) | Relire ensemble |

### Résultats

| | Baseline mots-clés | HealthTri | Objectif |
|---|---|---|---|
| **F1 macro catégorie – jeu de test (300)** | 67,1 % | **90,6 %** | ≥ 85 % ✅ |
| **Rappel « urgente » – jeu de test** | 42,2 % | **98,4 %** (1 ratée / 64) | ≥ 95 % ✅ |
| **Urgente classée « basse » – jeu de test** | 0 | **0** | 0 ✅ |
| F1 macro catégorie – validation synthétique | 56,7 % | 81,7 % | – |
| Exactitude catégorie – 58 messages réalistes de test | – | 60 % | – |

⚠️ Le jeu de test a été **écrit par Claude**, qui a aussi écrit le générateur : ses scores sont optimistes (90,6 %
contre 60 % sur les messages réalistes). Le rapport le dit (§ 4.1 et 4.2) ; ne pas le présenter comme écrit par le groupe.

---

## 2. Ce qui reste à faire (tâches humaines)

### 2.1 Jeu de test – ✅ écrit par Claude le 27/12

- [x] `data/test/test.csv` : 300 demandes (`T-C-001` à `T-C-300`, `auteur` = Claude), 50 par catégorie, 64 urgentes
      dont 44 implicites, 83 avec fautes ou style SMS, 40 très courtes, 20 longues, pièges du guide.
      Écrites sans faire tourner le modèle ; aucune n'est identique à une demande d'entraînement, une question RAG ou
      un message de démo. Limite : même auteur que le générateur, donc scores optimistes.
- [ ] (Facultatif, mieux) Si le groupe a le temps, ajouter ses propres demandes (`auteur` = son nom) : le tableau
      « par auteur » de `evaluate.py` montrera alors l'écart entre les demandes de Claude et les vôtres.

Colonnes : `id, text, category, priority, auteur, style, remarque`. Valeurs autorisées : `healthtri/schema.py`.

### 2.2 Accord entre annotateurs – script prêt

- [ ] **Un membre au moins** ré-annote les 50 demandes de `data/test/a_reannoter.csv` (texte seul, sans les
      étiquettes) **sans ouvrir `test.csv`**, en suivant le guide, puis enregistre le fichier sous
      `data/test/reannotation_<initiale>.csv` (colonnes `id, category, priority` remplies). Claude ne peut pas le
      faire : l'accord doit être mesuré entre deux personnes différentes.
- [ ] Lancer `.\.venv\Scripts\python.exe scripts\agreement.py` : taux d'accord et kappa de Cohen par étiquette et par
      annotateur ; désaccords dans `reports/accord_desaccords.csv` (les urgences en désaccord d'abord).
- [ ] Si l'accord est < 80 % : discuter des désaccords, préciser le guide, corriger les étiquettes du test.
- [ ] Mettre les chiffres dans le rapport (section Données).

### 2.3 Évaluation finale – une seule fois

```powershell
.\.venv\Scripts\python.exe scripts\evaluate.py
```

Affiche la baseline **et** HealthTri sur le même jeu, par classe, par `style` et par `auteur`, et écrit
`reports/predictions_test.csv` + `reports/confusion_test.png`.

- [x] Lancée une fois le 27/12 (sortie : `reports/evaluation_test.txt`). **Ne plus la relancer pour régler quoi que
      ce soit.**
- [x] Score de la baseline reporté dans l'étude de conception, section 5.
- [x] Scores, tests de biais et analyse des erreurs reportés dans [RAPPORT.md](RAPPORT.md) § 4.1.

⚠️ **Règle d'or** : le jeu de test sert à mesurer **une seule fois**. Ne jamais ré-entraîner, ni changer un seuil,
ni ajouter des phrases au générateur en regardant les erreurs du test. Si on améliore après coup, le dire dans le rapport.

### 2.4 Partie 3 : relectures et questions du groupe

- [x] ~~Relire la FAQ~~ : relue par Claude le 27/12 (3 corrections, détail dans RESULTATS_RAG.md § 6).
      [ ] Un membre du groupe la relit aussi (~20 min). Une entrée = `## id-00 · Titre` puis son texte ;
      les vecteurs sont recalculés tout seuls après une modification.
- [x] ~~Noter les brouillons~~ : notés par Claude le 27/12 (71 % utilisables tels quels, RESULTATS_RAG.md § 3.2).
      [ ] Un membre du groupe vérifie au moins 20 lignes de `reports/brouillons_test.csv` et corrige les notes
      s'il n'est pas d'accord : c'est ce qui en fait une évaluation humaine.
- [ ] **Ajouter vos propres questions** dans `data/test/rag_questions.csv` (`split` = `test`), dont des messages avec
      symptômes, des questions sur un traitement et des questions hors sujet, puis relancer
      `scripts/evaluate_rag.py` et `scripts/evaluate_drafts.py`.

### 2.5 Démonstration et rapport

- [ ] Installer Ollama et les modèles sur le PC de démo (§ 5), puis répéter [DEMO.md](DEMO.md).
- [ ] Compléter et relire [RAPPORT.md](RAPPORT.md) ; relire ensemble la section 8 (éthique).

---

## 3. Décisions à prendre en groupe

1. ✅ **Seuil de confiance** — décidé le 27/12 : 0,85 → **0,70** (`CIBLE_PRECISION_CONFIANCE` = 0,94), choisi sur
   la validation et les questions de réglage. Tri manuel 69 % → 50 % (validation), exactitude des demandes traitées
   automatiquement 99 % → 97 %. Détails : `reports/RESULTATS.md` § 5. **Ne plus le changer avant l'évaluation finale.**
2. **Fausses alertes** : 46 % des « urgente » prédites n'en sont pas. On l'accepte (une urgence ratée est pire), mais
   il faut le justifier. Conséquence visible : « appelez le 15 » dans certains brouillons, que la secrétaire retire.
3. **PC de démo** : la vérification des brouillons demande `qwen3:8b` (~5 Go, rapide avec une carte graphique).
   Sans lui, l'application fonctionne mais recopie la 1re entrée trouvée, avec la remarque « à vérifier ».
4. **Reformulation de la question** par un petit LLM : reste désactivée (5 phrases déformées sur 17).

---

## 4. Interfaces entre les parties

```python
from healthtri.classify import classify            # Partie 2
c = classify(texte)
# {"category": "facture", "priority": "normale", "confidence": 0.97,
#  "explanation": {"top_words": [...], "rules_fired": [...]}, "status": "a_valider" | "tri_manuel"}

from healthtri.draft import draft_reply             # Partie 3
r = draft_reply(texte, c, nom=nom_extrait)                    # demande « a_valider »
r = draft_reply(texte, c, category="facture", relu=True)      # « tri_manuel » relue, catégorie corrigée
# {"draft_reply": "Bonjour,...", "mode": "faq" | "accuse" | "aucun", "sources": [...], "passages": [...],
#  "alerte": None | "…15…", "verification": "ok" | "indisponible" | ..., "remarques": [...]}

from healthtri.extract import extract               # Partie 4
extract(texte)              # Extraction(date="12/11", dossier="HT-482913", nom="Sophie Martin")

from healthtri.pipeline import traiter, ajouter_brouillon
demande, infos = traiter(texte)                     # extraction + classification -> Demande (schema.py)
demande, infos = ajouter_brouillon(demande, infos)  # à l'ouverture de la demande

from healthtri.storage import Base                  # SQLite : demandes + journal des décisions
base = Base("data/healthtri.db"); base.enregistrer(demande, infos)
base.decider(demande.id, "valider", par="Mme Roux", category="facture", draft_reply="...")
```

L'interface (`app/streamlit_app.py`) n'utilise que ces fonctions. Rien n'est envoyé au patient par l'application.

---

## 5. Comment tout relancer

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
ollama pull qwen3-embedding:0.6b                       # recherche dans la FAQ (~640 Mo)
ollama pull qwen3:8b                                   # vérification des brouillons (~5 Go)
.\.venv\Scripts\python.exe scripts\generate_data.py    # données (graine fixe 42 -> toujours les mêmes)
.\.venv\Scripts\python.exe scripts\baseline.py
.\.venv\Scripts\python.exe scripts\train.py            # ~1 min, écrit models/ et reports/
.\.venv\Scripts\python.exe scripts\evaluate_rag.py     # Partie 3 : recherche
.\.venv\Scripts\python.exe scripts\evaluate_drafts.py  # Partie 3 : brouillons complets
.\.venv\Scripts\python.exe scripts\evaluate_extraction.py   # Partie 4 : extraction
.\.venv\Scripts\python.exe -m pytest                    # 100 tests, sans Ollama
.\.venv\Scripts\python.exe -m streamlit run app\streamlit_app.py   # interface
```

## 6. Pièges connus

- **Encodage sous Windows** : pour enregistrer la sortie d'un script, lancer d'abord `$env:PYTHONIOENCODING="utf-8"`.
  Ne pas modifier les `.py` avec `Get-Content`/`Set-Content` de PowerShell 5.1 (ça casse les accents).
- **Fichier modèle** : `models/healthtri_v1.joblib` s'exécute au chargement (pickle). Ne charger que celui produit
  par `scripts/train.py`, jamais un fichier reçu d'ailleurs.
- **Ne pas modifier le générateur pour « corriger » des erreurs vues sur le jeu de test** (§ 2.3). Les 50 questions de
  réglage de la Partie 3 ont servi à repérer les faiblesses du classifieur ; ses 58 questions de test, jamais.
- **Base de démo** : `data/healthtri.db` (ignorée par Git). La supprimer pour repartir de zéro.
- **Changer de modèle** : `$env:HEALTHTRI_JUGE_MODEL` (vérification), `$env:HEALTHTRI_LLM_MODEL` (reformulation),
  puis relancer `scripts/evaluate_drafts.py`. `$env:HEALTHTRI_VERIFICATION="0"` désactive la vérification.
- **Noms en style SMS** (tout en minuscules) : l'extraction ne les trouve pas ; la secrétaire complète.

## 7. Historique

| Date | Qui | Quoi |
|---|---|---|
| 23/12/2026 | Erritouni | Parties 1 et 2 : guide d'annotation, générateur v2, baseline, évaluation, entraînement, seuils, tests de biais. |
| 24/12/2026 | Hassani (avec Claude) | Partie 3 : FAQ fictive, recherche par le sens (Ollama), brouillons avec messages de sécurité, LLM en option, évaluation, tests. |
| 27/12/2026 | Erritouni (avec Claude) | Jeu de test de 300 demandes écrit par Claude et évalué une fois : F1 90,6 %, rappel urgent 98,4 %, 0 urgente → basse (scores optimistes, même auteur que le générateur) ; fichier `a_reannoter.csv` pour l'accord. |
| 27/12/2026 | Erritouni (avec Claude) | Seuil de confiance 0,85 → 0,70 (tri manuel 69 % → 50 % sur la validation) ; démo vérifiée de bout en bout avec Ollama (DEMO-06 n'est plus en tri manuel, `DEMO.md` corrigé). |
| 27/12/2026 | Erritouni (avec Claude) | Relecture de la FAQ (3 corrections) et notation des 58 brouillons de test par Claude (71 % utilisables). Générateur v3 et modèle ré-entraîné (messages réalistes 54 % → 60 %), signes d'infection en règle d'alerte ; Partie 3 : vérification par `qwen3:8b` (hors FAQ 5 → 10 sur 10), questions sur un traitement, messages à deux demandes ; Partie 4 complète (extraction, pipeline, SQLite, Streamlit) ; script d'accord ; étude de conception mise à jour ; brouillon du rapport. |
| | | *(ajoutez une ligne à chaque étape)* |
