# Notes de passation – où on en est et ce qu'il reste à faire

*Dernière mise à jour : 24/12/2026 – Partie 3 (RAG et brouillons de réponse).*

À lire en premier par la personne qui reprend. Résultats détaillés : [reports/RESULTATS.md](../reports/RESULTATS.md)
(Parties 1 et 2) et [reports/RESULTATS_RAG.md](../reports/RESULTATS_RAG.md) (Partie 3).

---

## 1. État d'avancement

| Partie | État | Commentaire |
|---|---|---|
| **1 – Données et évaluation** | 🟡 Code terminé, **jeu de test humain manquant** | Voir § 2 |
| **2 – Classification (entraînement)** | ✅ Terminée | Critères d'acceptation atteints sur la validation synthétique |
| **3 – RAG / brouillons de réponse** | ✅ Code terminé et testé | FAQ et brouillons **à relire par le groupe**, voir § 4 |
| 4 – Extraction, pipeline, interface | ⬜ Pas commencée | Voir § 4 |

### Résultats actuels (validation synthétique, 400 demandes jamais vues)

| | Baseline mots-clés | HealthTri | Objectif |
|---|---|---|---|
| F1 macro catégorie | 74,6 % | **85,1 %** | ≥ 85 % ✅ |
| Rappel « urgente » | 53,7 % | **98,8 %** | ≥ 95 % ✅ |
| Urgente classée « basse » | 0 | **0** | 0 ✅ |

⚠️ Ces chiffres ne sont **pas** les chiffres finaux du rapport : il faut les mesurer sur le jeu de test humain.

---

## 2. Ce qui manque dans la Partie 1 (à faire en priorité)

### 2.1 Écrire le jeu de test humain – **tout le groupe** – BLOQUANT

- [ ] Chaque membre écrit **75 demandes** en suivant [guide_annotation.md](guide_annotation.md), § 3.
- [ ] **Ne pas ouvrir** `scripts/generate_data.py` ni `data/processed/synthetic.csv` avant d'avoir écrit ses demandes
      (sinon le test ressemble à l'entraînement et les scores sont gonflés).
- [ ] Partir de `data/test/test_template.csv` (supprimer les 3 lignes d'exemple), une ligne par demande.
- [ ] Rassembler les 4 fichiers dans **un seul** `data/test/test.csv` (mêmes colonnes).
- [ ] Vérifier qu'il y a **au moins 60 demandes `urgente`** au total (dont ≥ 20 implicites), sinon le rappel urgent n'est pas fiable.

Colonnes : `id, text, category, priority, auteur, style, remarque`. Valeurs autorisées : voir `healthtri/schema.py`.

### 2.2 Accord entre annotateurs – **script à écrire** (~10 min)

- [ ] Chaque membre ré-annote **50 demandes d'un autre membre** sans voir ses étiquettes
      (fichier `data/test/reannotation_<initiale>.csv`, colonnes `id, category, priority`).
- [ ] Écrire `scripts/agreement.py` : joint sur `id`, calcule le **taux d'accord** et le **kappa de Cohen**
      (`sklearn.metrics.cohen_kappa_score`) pour la catégorie et pour la priorité, et liste les désaccords.
- [ ] Si l'accord est < 80 % : discuter des désaccords, **préciser le guide**, corriger les étiquettes du test.
- [ ] Mettre les chiffres d'accord dans le rapport (section Données).

### 2.3 Évaluation finale

Une fois `data/test/test.csv` prêt :

```powershell
.\.venv\Scripts\python.exe scripts\evaluate.py
```

Le script affiche la baseline **et** HealthTri sur le même jeu, les scores par classe, par `style` et par `auteur`,
et écrit `reports/predictions_test.csv` + `reports/confusion_test.png`.

- [ ] Reporter le **score de la baseline** dans l'étude de conception, section 5 (remplacer « 62 % (à mesurer) »).
- [ ] Reporter les scores finaux dans le rapport + les tests de biais par style.
- [ ] Analyser les erreurs dans `reports/predictions_test.csv` (surtout toute urgence ratée).

⚠️ **Règle d'or** : le jeu de test sert à mesurer **une seule fois**. Ne jamais ré-entraîner, ni changer un seuil,
ni ajouter des phrases au générateur en regardant les erreurs du test. Si on améliore le modèle après coup,
il faut le dire honnêtement dans le rapport.

---

## 3. Décisions à prendre en groupe

1. **Seuil de confiance** (`seuil_confiance`, actuellement 0,80) : aujourd'hui **51 %** des demandes partent en tri manuel.
   Plus bas = plus de demandes traitées automatiquement mais plus d'erreurs. Voir le tableau couverture / exactitude
   dans `reports/train_log.txt`. Il se change dans `scripts/train.py` (`CIBLE_PRECISION_CONFIANCE`), puis on ré-entraîne.
2. **Fausses alertes** : 45 % des « urgente » prédites n'en sont pas. On l'accepte (une urgence ratée est pire),
   mais il faut l'assumer et le justifier dans le rapport.
3. **Phrase du LLM dans les brouillons** : désactivée par défaut, car 5 reformulations sur 17 déforment la question.
   À réessayer avec un modèle plus grand (`llama3.2:3b`, ~3 Go de mémoire libre) avant de l'activer.
4. **Classifieur trop faible hors du générateur** : 55 % d'exactitude sur 88 messages écrits pour la Partie 3
   ([RESULTATS_RAG.md](../reports/RESULTATS_RAG.md), § 4). Décider si on enrichit le générateur **avant** d'ouvrir le jeu de test.
5. **Mettre à jour l'étude de conception** :
   - Section 3 : la détection d'urgence est devenue un **classifieur de priorité à 3 classes** (urgente / normale / basse)
     + règles d'alerte + règle « soin imminent ». Ce n'est plus un simple détecteur oui/non.
   - Section 5 : remplacer « 62 % (à mesurer) » par le vrai score de la baseline sur le jeu de test.
   - Section 9 : supprimer le morceau de tableau collé par erreur à la fin (« …la règle comme filet de sécurité. | Extraction… »).
   - Section 3, brouillon de réponse : la réponse est **recopiée** de la FAQ, le LLM est une option
     (raison mesurée : [RESULTATS_RAG.md](../reports/RESULTATS_RAG.md), § 3).
   - Section 4 : la FAQ fait 87 entrées (~5 000 mots), pas ~40 pages.
   - Section 7 : pas de Chroma (87 vecteurs tiennent dans un tableau numpy) et un LLM local (Ollama) à la place d'une API :
     aucun message ne sort de la machine, ce qui répond aussi à la section 8, question 7.

---

## 4. Pour les Parties 3 et 4

### Utiliser le classifieur

```python
from healthtri.classify import classify
r = classify("Bonjour, ma facture de 120 € est fausse")
# r = {"category": "facture", "priority": "normale", "confidence": 0.97,
#      "explanation": {"top_words": ["facture", ...], "rules_fired": []},
#      "status": "a_valider"}   # ou "tri_manuel" si confiance < seuil
```

- Le format commun d'une demande (`Demande`) est dans `healthtri/schema.py`. **Ne pas changer les listes
  `CATEGORIES` / `PRIORITES`** sans prévenir tout le monde (il faudrait régénérer et ré-entraîner).
- Si une règle d'alerte se déclenche avec des symptômes (douleur, malaise, saignement…), l'interface doit afficher
  un message pour **orienter le patient vers le 15** (voir guide, § 2).

### Partie 4 – extraction

- `data/processed/synthetic.csv` contient la vérité terrain pour tester les regex :
  `gold_date`, `gold_dossier`, `gold_nom` (vide = absent du texte).
- Formats : dossier `HT-123456` (en **minuscules** `ht-123456` dans les messages style SMS),
  dates `12/03` ou `12 mars`, nom = « Prénom Nom » en signature ou après « de la part de ma mère ».
- L'interface peut afficher `explanation.top_words` et `explanation.rules_fired` pour justifier la proposition.

### Partie 3 – RAG (faite)

À faire par le groupe :

- [ ] Relire la FAQ (`data/faq/*.md`), écrite avec l'aide de Claude : la clinique est fictive, mais elle doit vous convenir.
      Une entrée = `## id-00 · Titre` puis son texte. Après une modification, les vecteurs sont recalculés tout seuls.
- [ ] Vérifier la colonne `reformulation_juste` de `reports/brouillons_test.csv`, remplie par Claude et non par un humain.
- [ ] Ajouter vos propres questions dans `data/test/rag_questions.csv` (`split` = `test`), dont quelques-unes avec des
      symptômes (aucune des 108 n'en contient), puis relancer `scripts/evaluate_rag.py`. **Écrivez d'abord vos 75 demandes du § 2.1** avant d'ouvrir ce fichier ou la FAQ.

Pour l'interface (Partie 4) :

```python
from healthtri.classify import classify
from healthtri.draft import draft_reply

c = classify(texte)
r = draft_reply(texte, c, nom=nom_extrait)                       # demande « a_valider »
r = draft_reply(texte, c, category="facture", relu=True)         # « tri_manuel » relue, catégorie corrigée
demande.draft_reply = r["draft_reply"]                           # None si tri_manuel non relu
```

- Afficher `r["alerte"]` bien en vue (orienter vers le 15), même quand il n'y a pas de brouillon.
- Afficher `r["remarques"]` et `r["passages"]` : la secrétaire voit pourquoi, et peut prendre un autre passage de FAQ.
- Le texte doit rester modifiable et n'être envoyé qu'après validation.
- Générer le brouillon à l'ouverture d'une demande, pas pour toute la liste.

---

## 5. Comment tout relancer

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts\generate_data.py   # données (graine fixe 42 -> toujours les mêmes)
.\.venv\Scripts\python.exe scripts\baseline.py
.\.venv\Scripts\python.exe scripts\train.py           # ~1 min, écrit models/ et reports/
.\.venv\Scripts\python.exe scripts\evaluate_rag.py    # Partie 3, avec Ollama (voir README)
.\.venv\Scripts\python.exe scripts\evaluate_drafts.py # Partie 3, ~2 min
.\.venv\Scripts\python.exe -m pytest                   # tests, sans Ollama
```

Les résultats sont reproductibles : même graine, mêmes chiffres.

## 6. Pièges connus

- **Encodage sous Windows** : pour enregistrer la sortie d'un script dans un fichier, lancer d'abord
  `$env:PYTHONIOENCODING="utf-8"`, sinon les accents sont abîmés. Ne pas modifier les `.py` avec
  `Get-Content`/`Set-Content` de PowerShell 5.1 (ça casse les accents) : utiliser un éditeur.
- **Fichier modèle** : `models/healthtri_v1.joblib` s'exécute au chargement (pickle). Ne charger que celui produit
  par `scripts/train.py`, jamais un fichier reçu d'ailleurs.
- **Ne pas modifier le générateur pour « corriger » des erreurs vues sur le jeu de test** (voir § 2.3).
- **Changer de LLM** : `$env:HEALTHTRI_LLM_MODEL="llama3.2:3b"` (il faut ~3 Go de mémoire libre). Relancer ensuite
  `scripts/evaluate_drafts.py` et relire les phrases : les contrôles ont été réglés avec `qwen2.5:1.5b`.
- La validation synthétique n'a que **60 phrases distinctes** : un écart de ± 3 points entre deux versions n'est pas significatif.

## 7. Historique

| Date | Qui | Quoi |
|---|---|---|
| 23/12/2026 | Erritouni | Parties 1 et 2 : guide d'annotation, générateur v2 (compositionnel), baseline, évaluation, entraînement, seuils, tests de biais. Critères atteints sur la validation synthétique. |
| 24/12/2026 | Hassani (avec Claude) | Partie 3 : FAQ fictive, recherche par le sens (Ollama), brouillons de réponse avec messages de sécurité, LLM en option avec contrôles, évaluation, tests. |
| | | *(ajoutez une ligne à chaque étape)* |
