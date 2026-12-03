# Compte rendu · TP7 : intégration continue, surveillance et déploiement

**Groupe :**G1 **Membres :** SAFAA HASSANI· **Date :** 03/12/2026

> Les liens de runs, durées, résultats du déploiement réseau, tag publié et identité des membres dépendent de vos comptes et machines. Remplacez les champs entre crochets par des observations réelles après exécution.

## 1. Mise en place

Le workflow est à `.github/workflows/ci.yml`, à la racine du dépôt. Dans cette copie, le projet se trouve dans `TP7/` (le polycopié suppose `TP/TP7/`). La commande pytest doit finir par `50 passed` après réalisation des deux sprints.

## 2. Sprint 1 : le fichier ci.yml

Le workflow complet est dans [`.github/workflows/ci.yml`](../.github/workflows/ci.yml). Il installe les dépendances et le package, vérifie Ruff, génère les données et le modèle, lance pytest, conserve le modèle en artefact puis construit l’image. Le job `image` attend le succès de `test`; la publication est réservée aux tags `v*`.

Premier run de la pull request :

| Question | Réponse observée |
|---|---|
| Lien du run | [à compléter] |
| Durée | [à compléter] |
| Étape en échec | [à relever dans Actions] |
| Étapes/job « skipped » | [à relever dans Actions] |
| Tests en échec | Les tests de surveillance de `tests/test_monitoring.py`; copier la liste exacte du journal. |

Si `.github` reste sous `TP7/`, l’onglet Actions ne charge pas ce workflow : GitHub ne lit que `.github/workflows/` à la racine du dépôt. Une PR rouge montre qu’une vérification configurée a échoué; la fusionner ferait entrer dans `main` un changement qui n’a pas passé les contrôles.

## 3. Sprint 2 : surveiller

Le middleware journalise méthode, chemin, statut et durée et alimente les compteurs de `/stats`. Chaque prédiction réussie est ajoutée à `logs/predictions.jsonl`. La détection compare les moyennes reçues à celles de l’entraînement en unités d’écart-type de référence; au-delà du seuil, elle affiche `DÉRIVE`.

Trois lignes réelles de `docker compose logs api` :

```
[coller trois lignes]
```

Réponse réelle de `GET /stats` :

```json
[coller la réponse]
```

| Relevés | Commande | Sortie de drift (variable, écart) | Code |
|---|---|---|---|
| Normaux | `python -m maintai.simulate --key <clé>` | [à capturer; normalement pas de dérive] | [à capturer] |
| Plus chauds | `python -m maintai.simulate --key <clé> --hotter 15 --seed 2` | [à capturer; température attendue en dérive] | [à capturer] |

Run de PR après sprint 2 : [lien], [durée], [résultat; attendu : vert, 50 tests].

## 4. Sprint 3 : publier et déployer

Image publiée : `ghcr.io/[propriétaire]/maintai:v0.5.0` (remplacer par la ligne du run de tag).

`docker compose ps` sur le PC de déploiement (membre : [nom]) :

```
[coller la sortie]
```

| Essai depuis un autre PC | Adresse | Réponse observée |
|---|---|---|
| `GET /health` | `http://<IP>:8000/health` | [à relever] |
| Interface Streamlit | `http://<IP>:8501` | [à relever] |
| Simulation chaude | `python -m maintai.simulate --url http://<IP>:8000 --key <clé> --hotter 15` | [à relever] |

Résultat de `docker compose exec api python -m maintai.drift` :

```
[coller la sortie]
```

L’écart peut différer de l’essai local parce que la référence (données et écart-type d’entraînement) n’est pas nécessairement la même. Le calcul normalise le décalage par l’écart-type de la référence.

| Étape | `MAINTAI_IMAGE` | Version `/docs` | Durée |
|---|---|---|---|
| Initiale | `ghcr.io/[propriétaire]/maintai:v0.5.0` | [à relever] | [à relever] |
| Mise à jour | `ghcr.io/[propriétaire]/maintai:v0.5.1` | [à relever] | [à relever] |
| Retour arrière | `ghcr.io/[propriétaire]/maintai:v0.5.0` | [à relever] | [à relever] |

Le PC de déploiement a besoin de Docker/Compose, du fichier Compose, d’un `.env` avec clé API et tag d’image, et de `models/` et `data/` extraits de l’artefact CI. Il n’a besoin ni de Python ni du code source; l’image ne contient pas le modèle.

## 5. Comparaison : chaîne actuelle, Kubeflow, Azure ML

| Critère | Notre chaîne (MLflow, DVC, Docker, Actions) | Kubeflow | Azure ML |
|---|---|---|---|
| Où ça tourne | Actions pour CI; machine Docker pour le service; stockage configuré par l’équipe | Cluster Kubernetes local ou hébergé | Service Azure et ressources cloud ou calcul configuré |
| Installation/coût | Outils Python/Docker; quotas Actions, registre et stockage | Cluster et composants à maintenir; coût d’infrastructure/exploitation | Compte Azure; calcul, stockage et réseau selon l’usage |
| Suivi d’expériences | MLflow : paramètres, métriques, artefacts; DVC : versions des données | Pipelines/composants Kubernetes; suivi à assembler selon l’installation | Runs, métriques et artefacts intégrés |
| Pipeline planifié | CI sur push/PR/tag; planification à ajouter | Pipelines composables et planifiables | Pipelines et tâches planifiables |
| Mise en service | Image GHCR versionnée et Docker Compose | Déploiement Kubernetes, plus flexible et complexe | Points de terminaison gérés ou calcul configuré |
| Surveillance | `/health`, `/stats`, journaux, détection statistique simple | Observabilité Kubernetes; surveillance ML selon les composants | Services et intégrations managés selon la configuration |
| Quand le coût vaut la complexité | Petite équipe, service simple, contrôle direct | Kubernetes déjà maîtrisé, plusieurs pipelines/services | Besoin de gouvernance, calcul managé ou intégrations Azure |

Pour MaintAI aujourd’hui, la chaîne actuelle suffit et rend le retour arrière simple. Nous reconsidérerions Kubeflow si l’équipe avait déjà Kubernetes et plusieurs pipelines de production, ou Azure ML si gouvernance et services managés Azure devenaient prioritaires.

## 6. Décision : ADR 006

La CI publie une image versionnée pour un tag `v*`; le modèle et les données sont téléchargés séparément depuis l’artefact du run et placés à côté du fichier Compose. Pour revenir en arrière, on remet l’ancien tag dans `MAINTAI_IMAGE` puis on relance `docker compose up -d`.

## 7. Questions de compréhension

1. **Que vérifie la CI, et que ne vérifie-t-elle pas ?** Elle contrôle le style, l’installation, la génération du modèle, les tests et la construction d’image dans l’environnement configuré. Elle ne garantit ni la qualité des capteurs réels, ni la justesse en production, ni le bon fonctionnement du réseau de déploiement.
2. **Pourquoi publier seulement sur un tag `v*` ?** Le tag identifie une version choisie pour livraison. Cela évite de publier chaque changement intermédiaire et permet de retrouver l’image pour déployer ou revenir en arrière.
3. **D’où vient le secret GHCR ?** GitHub fournit `GITHUB_TOKEN` au workflow; le job reçoit `packages: write`. Aucun mot de passe personnel n’est stocké dans le YAML.
4. **Quel niveau peut voir une dérive malgré `/health` = `ok` ?** La surveillance du modèle peut détecter un changement des entrées, mais cela ne prouve pas que les prédictions sont fausses ou justes. Il faut des étiquettes de vérité terrain pour évaluer leur qualité.

## 8. Rendu Git

- Pull request : [lien à compléter]
- CI verte sur la PR : [oui/non après vérification]
- Tag `tp7` publié : [oui/non après vérification]
- `.env`, `models/`, `logs/` ou `data/*.csv` présents dans `git status` : [oui/non après vérification]

## 9. Ce qui reste flou

[À compléter par le groupe après la séance.]
