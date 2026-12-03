# Compte rendu · TP7 : intégration continue, surveillance et déploiement

**Groupe :** G1 · **Membre :** Safaa Hassani · **Date :** 03/12/2026

Le projet MaintAI est dans `TP7/`. Le dépôt personnel utilisé pour le code est [Hassani222/dev_TP-](https://github.com/Hassani222/dev_TP-); le dossier de rendu est également ajouté au dépôt de groupe [co0kayn/Projet_dev_mob_G7](https://github.com/co0kayn/Projet_dev_mob_G7/tree/main/TP7/safaa%20hassani).

## 1. Mise en place

Le workflow se trouve à `.github/workflows/ci.yml`, à la racine du dépôt personnel. Son `working-directory` est `TP7`, qui correspond à l’emplacement du projet dans ce dépôt. Depuis la racine du dépôt, installer et lancer le projet ainsi :

```powershell
cd TP7
pip install -r requirements.txt
pip install -e .
python -m pytest
```

Résultats locaux de la séquence CI : génération de 5 000 relevés (taux de panne `13.6%`), entraînement terminé avec accuracy `0.904`, recall `0.75`, precision `0.622` (seuil `0.3`), puis `50 passed` en `64.28s`. Ruff a répondu `All checks passed!`. Pytest a affiché 4 avertissements de bibliothèques (Starlette/httpx, SQLAlchemy et schéma MLflow), sans échec.

## 2. Sprint 1 : le fichier ci.yml

Le workflow [`ci.yml`](https://github.com/Hassani222/dev_TP-/blob/main/.github/workflows/ci.yml) lance les contrôles sur push vers `main`, pull request et tag `v*`. Le job `test` installe les dépendances, installe MaintAI, lance Ruff, génère les données et le modèle, puis exécute pytest et téléverse l’artefact `maintai-modele`. Le job `image` dépend du succès de `test`, construit l’image Docker et ne la publie dans GHCR que lorsqu’un tag `v*` est poussé.

| Question sur le premier run de PR | Résultat pour ce travail |
|---|---|
| Lien et durée | Aucun run de pull request n’a été effectué ou fourni; le dépôt a reçu des pushes directs sur `main`. |
| Étape rouge et tests en échec | Non observés. Le polycopié indique que le run intermédiaire du sprint 1 doit montrer 5 tests de surveillance en échec avant leur implémentation; ce n’est pas l’état final du code. |
| Étapes/job « skipped » | Aucun run rouge disponible. Si `test` échoue, le job `image` est ignoré grâce à `needs: test`. |

Résultats GitHub Actions sur le push de `main` : [run 47208695405](https://github.com/Hassani222/dev_TP-/actions/runs/47208695405), commit `b7e4e0f`, terminé avec succès en `2 min 25 s`. Les jobs `test` et `image` ont réussi; `docker build -t maintai:ci .` a réussi sur GitHub. L’étape « Publier l’image » a été ignorée parce que le push était sur `main`, pas un tag `v*`. Aucun run de pull request rouge n’a été effectué; les 5 échecs du polycopié correspondent à l’état intermédiaire avant le sprint 2.

En local, Ruff passe; le dataset et l’entraînement passent; pytest termine avec `50 passed, 4 warnings`. Le build Compose de `maintai:0.5.0` et le build du tag `maintai:ci` passent. Le `docker build -t maintai:ci .` local a échoué deux fois à cause de la résolution DNS de Docker Hub, puis le build équivalent avec Compose a réussi; le build direct a réussi sur GitHub Actions.

GitHub ne charge un workflow que depuis `.github/workflows/` à la racine du dépôt. Si le dossier `.github` est déplacé sous `TP7/`, l’onglet Actions ne détecte pas le workflow. Une PR rouge ne doit pas être fusionnée car les contrôles configurés n’ont pas réussi.

## 3. Sprint 2 : journal et dérive

Le middleware `log_requests` mesure le temps avant et après `await call_next(request)`, enregistre le statut et la durée en millisecondes, puis écrit une ligne de journal. L’endpoint `/stats` expose les compteurs de requêtes, les erreurs 5xx, la latence moyenne et le nombre de réponses par statut. `predict` ajoute chaque prédiction au fichier `logs/predictions.jsonl`.

`mean_shift` calcule la différence absolue entre la moyenne de référence et la moyenne actuelle, divisée par l’écart-type de référence. Le seuil configuré est `0.5`; le rapport retourne le code `1` si une variable dépasse ce seuil.

J’ai lancé MaintAI en local avec Docker Compose. Le jeu d’entraînement contenait 5 000 relevés. Après la deuxième simulation, le journal contenait 100 relevés cumulés (50 normaux et 50 plus chauds).

| Relevés | Commande | Écarts mesurés (température, vibration, charge, durée) | Code de sortie |
|---|---|---|---|
| 50 normaux | `python -m maintai.simulate --key [clé locale]` puis `python -m maintai.drift` | `temperature_c 0.02`, `vibration_mm_s 0.06`, `load_pct 0.02`, `runtime_hours 0.12` — pas de dérive | `0` |
| 50 normaux puis 50 plus chauds | `python -m maintai.simulate --key [clé locale] --hotter 15 --seed 2` puis `python -m maintai.drift` | `temperature_c 0.76` (**DÉRIVE**), `vibration_mm_s 0.03`, `load_pct 0.04`, `runtime_hours 0.13` | `1` |

Dans PowerShell, afficher le code de sortie immédiatement après `drift` avec `$LASTEXITCODE`. Les simulations ont donné 10 alertes pour le lot normal et 19 pour le lot plus chaud.

Extrait de `docker compose logs api` :

```text
2026-12-03 20:50:50,768 INFO POST /v1/predict 200 52.4 ms
2026-12-03 20:50:50,831 INFO POST /v1/predict 200 58.2 ms
2026-12-03 20:52:05,906 INFO GET /stats 200 6.0 ms
```

Réponse de `curl.exe http://localhost:8000/stats` :

```json
{"requests":100,"errors":0,"mean_latency_ms":55.6,"by_status":{"200":100}}
```

Run de PR après le sprint 2 : aucune PR n’a été ouverte. Le run de push sur `main` indiqué ci-dessus est vert; il confirme Ruff, dataset, entraînement, les 50 tests, l’artefact et le build de l’image.

## 4. Sprint 3 : publier et déployer

L’image `ghcr.io/hassani222/maintai:v0.5.0` a été publiée après le push du tag `v0.5.0`. Le [run Actions du tag](https://github.com/Hassani222/dev_TP-/actions/runs/47213827556) est vert : les tests et la publication ont réussi. Une requête anonyme au registre renvoie HTTP 401 : le paquet est publié mais encore privé. Pour satisfaire le cours, il faut le rendre public dans GitHub : profil `Hassani222` → Packages → `maintai` → Package settings → Change visibility → Public.

Pour tester la mise à jour/retour arrière localement, j’ai aussi construit temporairement une seconde image `maintai:0.5.1` avec la version API `0.5.1`, puis je suis revenu à `maintai:0.5.0`. Ces images de simulation locale ne sont pas les tags GHCR.

Le déploiement a été vérifié sur le même ordinateur (aucun deuxième PC n’était disponible) :

| Essai | Adresse/commande | Résultat observé |
|---|---|---|
| `GET /health` | `http://localhost:8000/health` | `{"status":"ok","model_loaded":true}` |
| Interface Streamlit | `http://localhost:8501` | HTTP 200 |
| Simulation normale | `python -m maintai.simulate --key [clé locale]` | 50 relevés envoyés, 10 alertes |
| Simulation chaude | `python -m maintai.simulate --key [clé locale] --hotter 15 --seed 2` | 50 relevés envoyés, 19 alertes |
| Dérive locale | `python -m maintai.drift` après les deux lots | `temperature_c` : écart 0.76, DÉRIVE; code de sortie 1 |

Les conteneurs `tp7-api-1` et `tp7-ui-1` étaient actifs, avec les ports 8000 et 8501 exposés. L’accès depuis un autre ordinateur n’a pas été testé. Le conteneur compare les relevés avec les données d’entraînement présentes sur la machine où il tourne.

| Étape | Image locale utilisée (pas de `MAINTAI_IMAGE` GHCR) | Version affichée dans `/docs` | Durée observée |
|---|---|---|---|
| Version initiale, déploiement local | `maintai:0.5.0` | `0.5.0` | Réponse locale vérifiée |
| Mise à jour locale | `maintai:0.5.1` | `0.5.1` | `9,2 s` (build et redémarrage Compose) |
| Retour arrière local | `maintai:0.5.0` | `0.5.0` | `6,1 s` (redémarrage Compose) |

Le PC de déploiement a besoin de Docker/Compose, de `deploy/compose.yaml`, d’un `.env` contenant `MAINTAI_IMAGE` et `MAINTAI_API_KEY`, ainsi que des dossiers `models/` et `data/` extraits de l’artefact CI. Il n’a besoin ni de Python ni du dépôt source. Le modèle est monté séparément et n’est pas inclus dans l’image.

## 5. Comparaison : chaîne actuelle, Kubeflow, Azure ML

| Critère | Notre chaîne (MLflow, DVC, Docker, Actions) | Kubeflow | Azure ML |
|---|---|---|---|
| Où ça tourne | GitHub Actions pour la CI; service sur une machine Docker; stockage choisi par l’équipe | Cluster Kubernetes local ou hébergé | Service Azure et ressources cloud ou calcul configuré |
| Installation ou coût | Python, Docker, registre et stockage; quotas Actions selon l’usage | Cluster Kubernetes et composants à installer et maintenir | Compte Azure; calcul, stockage et réseau facturés selon l’usage |
| Suivi des expériences | MLflow suit paramètres, métriques et artefacts; DVC versionne les données | Pipelines et composants Kubernetes; suivi à assembler selon l’installation | Runs, métriques et artefacts gérés dans la plateforme |
| Pipeline planifié | CI sur push, PR et tag; planification à ajouter | Pipelines composables et planifiables | Pipelines et tâches planifiables |
| Mise en service | Image GHCR versionnée et Docker Compose | Déploiement Kubernetes, flexible mais plus complexe | Points de terminaison gérés ou calcul configuré |
| Surveillance | `/health`, `/stats`, journaux et détection de dérive simple | Observabilité Kubernetes; surveillance ML à configurer | Services et intégrations managés selon la configuration |
| Quand la complexité est justifiée | Petite équipe et service simple | Kubernetes déjà maîtrisé et plusieurs pipelines de production | Besoin de gouvernance, calcul managé ou intégrations Azure |

Pour MaintAI aujourd’hui, la chaîne actuelle est suffisante et permet de versionner l’image et de revenir à un tag précédent. Nous envisagerions Kubeflow si l’équipe exploitait déjà Kubernetes et plusieurs pipelines; Azure ML si elle avait besoin de gouvernance centralisée et de services managés Azure.

## 6. Décision : ADR 006

L’ADR 006 retient une image Docker versionnée, publiée par la CI pour chaque tag `v*`, et un artefact CI séparé contenant le modèle et les données. Pour revenir en arrière, on remet l’ancien tag dans `MAINTAI_IMAGE` puis on relance `docker compose up -d`.

## 7. Questions de compréhension

1. **Que vérifie la CI, et que ne vérifie-t-elle pas ?** Elle vérifie le style, l’installation, la génération du modèle, les tests et la construction de l’image dans l’environnement configuré. Elle ne garantit ni la qualité des futurs relevés réels, ni la justesse des prédictions en production, ni le bon fonctionnement du réseau du PC de déploiement.
2. **Pourquoi l’image n’est-elle publiée que pour un tag `v*` ?** Un tag désigne une version approuvée pour livraison. Cela évite de publier chaque changement intermédiaire et permet de retrouver l’image exacte pour le déploiement ou le retour arrière.
3. **D’où vient le secret utilisé par GHCR ?** GitHub fournit `GITHUB_TOKEN` au workflow. Le job dispose de `packages: write`, donc il peut publier le paquet sans mot de passe personnel inscrit dans le YAML.
4. **`/health` répond `ok`, mais les prédictions sont fausses : quel niveau peut le voir ?** La surveillance du modèle peut repérer une dérive des entrées, mais elle ne prouve pas que les prédictions sont fausses. Pour mesurer leur justesse, il faut comparer les prédictions aux résultats réels connus.

## 8. Rendu Git

- Dépôt personnel du projet : [Hassani222/dev_TP-](https://github.com/Hassani222/dev_TP-), branche `main`.
- Dossier de rendu : [TP7/safaa hassani](https://github.com/co0kayn/Projet_dev_mob_G7/tree/main/TP7/safaa%20hassani) dans le dépôt de groupe, branche `main`.
- Pull request et statut vert d’une PR : aucune PR n’a été fournie; le travail a été poussé directement sur `main`.
- Tag de publication `v0.5.0` : poussé; le tag final `tp7` de rendu n’est pas créé.
- `.env`, `models/`, `logs/`, `data/*.csv` : exclus du commit et ignorés par Git; le `.env` reste local.

## 9. Limites de la simulation

Les validations locales sont faites : lint, entraînement, 50 tests, dérive, images et bascule locale `0.5.1` suivie du retour arrière. Les runs GitHub Actions sur `main` et sur le tag `v0.5.0` sont verts; le tag a publié l’image GHCR. Il reste à rendre le paquet public dans ses réglages GitHub, ouvrir une pull request si le cours l’exige, puis tester l’accès depuis un autre PC. Le push sur `main` ne publie pas l’image; seule l’exécution du tag l’a publiée.
