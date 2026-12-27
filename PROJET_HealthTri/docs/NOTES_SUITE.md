# Notes de passation – où on en est et ce qu'il reste à faire

*Dernière mise à jour : 27/12/2026 – les 4 parties sont codées et testées ; il reste les tâches humaines (§ 2).*

À lire en premier. Résultats détaillés : [reports/RESULTATS.md](../reports/RESULTATS.md) (Parties 1 et 2),
[reports/RESULTATS_RAG.md](../reports/RESULTATS_RAG.md) (Partie 3), brouillon du rapport : [RAPPORT.md](RAPPORT.md),
scénario de démonstration : [DEMO.md](DEMO.md).

---

## 1. État d'avancement

| Partie | État | Ce qui reste |
|---|---|---|
| **1 – Données et évaluation** | 🟡 Code terminé (générateur, baseline, évaluation, accord entre annotateurs) | **Jeu de test humain** (§ 2.1), accord (§ 2.2), évaluation finale (§ 2.3) |
| **2 – Classification** | ✅ Modèle v3 entraîné | Rien, sauf décisions de groupe (§ 3) |
| **3 – RAG / brouillons** | ✅ Recherche + vérification par le LLM + brouillons | Relectures humaines (§ 2.4) |
| **4 – Extraction, pipeline, interface, journal** | ✅ Extraction regex, pipeline, SQLite, interface Streamlit | Répéter la démo (§ 2.5) |
| Étude de conception | ✅ Mise à jour (sections 3 à 9) | Relire ensemble |

### Résultats actuels (provisoires)

| | Baseline mots-clés | HealthTri | Objectif |
|---|---|---|---|
| F1 macro catégorie – validation synthétique | 56,7 % | **81,7 %** | ≥ 85 % ❌ |
| Exactitude catégorie – 58 messages réalistes de test | – | **60 %** | – |
| Rappel « urgente » – validation | 56,5 % | **100 %** | ≥ 95 % ✅ |
| Urgente classée « basse » – validation | 0 | **0** | 0 ✅ |

⚠️ Les chiffres du rapport sont ceux du **jeu de test humain** (§ 2.3), pas ceux-ci. L'objectif de 85 % de F1
risque de ne pas être atteint : il faut le dire et l'analyser honnêtement (tri manuel, données synthétiques).

---

## 2. Ce qui reste à faire (tâches humaines – Claude ne doit pas les faire à votre place)

### 2.1 Écrire le jeu de test humain – **tout le groupe** – BLOQUANT

- [ ] Chaque membre écrit **75 demandes** en suivant [guide_annotation.md](guide_annotation.md), § 3.
- [ ] **Avant d'écrire, ne pas ouvrir** : `scripts/generate_data.py`, `data/processed/synthetic.csv`,
      `data/test/rag_questions.csv`, `data/faq/`, `data/demo/` (sinon le test ressemble à ce que le système a vu).
- [ ] Partir de `data/test/test_template.csv` (supprimer les 3 lignes d'exemple), une ligne par demande.
- [ ] Rassembler les 4 fichiers dans **un seul** `data/test/test.csv` (mêmes colonnes).
- [ ] Vérifier qu'il y a **au moins 60 demandes `urgente`** au total (dont ≥ 20 implicites).

Colonnes : `id, text, category, priority, auteur, style, remarque`. Valeurs autorisées : `healthtri/schema.py`.

### 2.2 Accord entre annotateurs – script prêt

- [ ] Chaque membre ré-annote **50 demandes d'un autre membre** sans voir ses étiquettes :
      `data/test/reannotation_<initiale>.csv`, colonnes `id, category, priority` (modèle : `reannotation_template.csv`).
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

- [ ] Reporter le score de la baseline dans l'étude de conception, section 5 (« à mesurer »).
- [ ] Reporter les scores dans [RAPPORT.md](RAPPORT.md) (les cases « à compléter »), avec les tests de biais.
- [ ] Analyser les erreurs dans `reports/predictions_test.csv` (surtout toute urgence ratée).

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
      `scripts/evaluate_rag.py` et `scripts/evaluate_drafts.py`. **Après** avoir écrit vos 75 demandes du § 2.1.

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
| 27/12/2026 | Erritouni (avec Claude) | Seuil de confiance 0,85 → 0,70 (tri manuel 69 % → 50 % sur la validation) ; démo vérifiée de bout en bout avec Ollama (DEMO-06 n'est plus en tri manuel, `DEMO.md` corrigé). |
| 27/12/2026 | Erritouni (avec Claude) | Relecture de la FAQ (3 corrections) et notation des 58 brouillons de test par Claude (71 % utilisables). Générateur v3 et modèle ré-entraîné (messages réalistes 54 % → 60 %), signes d'infection en règle d'alerte ; Partie 3 : vérification par `qwen3:8b` (hors FAQ 5 → 10 sur 10), questions sur un traitement, messages à deux demandes ; Partie 4 complète (extraction, pipeline, SQLite, Streamlit) ; script d'accord ; étude de conception mise à jour ; brouillon du rapport. |
| | | *(ajoutez une ligne à chaque étape)* |
