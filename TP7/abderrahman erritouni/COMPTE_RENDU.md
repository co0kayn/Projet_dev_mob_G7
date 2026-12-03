# Compte rendu · TP7 : intégration continue, surveillance et déploiement

**Groupe :** …  ·  **Membres :** erriabdo7 (GitHub : [@ERRIABDO27](https://github.com/ERRIABDO27), erriabdo7@gmail.com)  ·  **Date :** 03/12/2026

Dépôt : https://github.com/ERRIABDO27/TP7

---

## 1. Mise en place (dans `TP/TP7`)

Où se trouve votre fichier `ci.yml` dans le dépôt (chemin complet depuis la racine) ?

`.github/workflows/ci.yml`, à la racine du dépôt (et non dans `TP/TP7/.github`), car GitHub ne lit les workflows qu'à cet endroit. Le projet, lui, est dans `TP/TP7`, d'où `working-directory: TP/TP7`.

Dernière ligne de `python -m pytest` après la mise en place :

```
5 failed, 45 passed
```

(Le `ci.yml` était déjà complété au moment du premier `pytest` : les 3 tests de `tests/test_ci.py` passaient, il ne restait que les 5 échecs de `tests/test_monitoring.py`, au lieu de 8 failed, 42 passed avec le starter brut.)

## 2. Sprint 1 : le fichier ci.yml

Votre fichier `ci.yml` (les deux jobs) :

```yaml
name: ci

on:
  push:
    branches: [main]
    tags: ["v*"]
  pull_request:

defaults:
  run:
    working-directory: TP/TP7

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v5
      - uses: actions/setup-python@v6
        with:
          python-version: "3.11"
          cache: pip
          cache-dependency-path: TP/TP7/requirements.txt
      - run: pip install -r requirements.txt
      - run: pip install -e .
      - run: ruff check maintai tests ui
      - run: python -m maintai.dataset
      - run: python -m maintai.train
      - run: python -m pytest
      - uses: actions/upload-artifact@v6
        with:
          name: maintai-modele
          path: |
            TP/TP7/models/
            TP/TP7/data/sensors.csv

  image:
    needs: test
    runs-on: ubuntu-latest
    permissions:
      contents: read
      packages: write
    steps:
      - uses: actions/checkout@v5
      - run: docker build -t maintai:ci .
      - name: Publier l'image (tags v* seulement)
        if: startsWith(github.ref, 'refs/tags/v')
        run: |
          IMAGE=ghcr.io/${GITHUB_REPOSITORY_OWNER,,}/maintai:${GITHUB_REF_NAME}
          echo "${{ secrets.GITHUB_TOKEN }}" | docker login ghcr.io -u "${{ github.actor }}" --password-stdin
          docker tag maintai:ci "$IMAGE"
          docker push "$IMAGE"
          echo "Image publiée : $IMAGE"
```

Le premier run de la pull request :

| Question | Réponse |
|---|---|
| lien du run (onglet Actions) | https://github.com/ERRIABDO27/TP7/actions/runs/47087533202 |
| durée | 1 min 27 s (job `test` : 1 min 23 s) |
| étape en échec | `Run python -m pytest` (étape 9 du job `test`) ; les étapes 1 à 8 (installation, ruff, données, entraînement) sont vertes |
| étapes et job « skipped » | l'étape `actions/upload-artifact@v6` du job `test`, et tout le job `image` (il dépend de `test` via `needs: test`) |
| tests en échec (journal de l'étape rouge) | 5 failed, 45 passed, tous dans `tests/test_monitoring.py` : `test_each_request_is_logged_with_its_status_and_duration`, `test_stats_count_requests_and_server_errors`, `test_each_prediction_is_written_to_the_log`, `test_hotter_machines_drift_on_temperature_only`, `test_drift_command_exit_code` (`test_mean_shift_is_zero_on_the_same_data` passe déjà, puisque le starter renvoie 0.0) |

**Piège.** Avec `ci.yml` resté dans `TP/TP7/.github/workflows/`, que montre l'onglet Actions ? Pourquoi ?

L'onglet Actions reste vide : aucun run ne démarre. GitHub ne cherche les workflows que dans `.github/workflows/` à la racine du dépôt ; un fichier placé dans un sous-dossier est ignoré.

Pourquoi ne faut-il pas fusionner une pull request rouge ?

Un run rouge signifie qu'au moins une vérification (style, entraînement, tests ou construction de l'image) échoue sur une machine neuve. Fusionner casserait `main`, qui doit toujours passer les tests : tout le groupe partirait d'un code faux, et un tag posé ensuite publierait une image non testée.

## 3. Sprint 2 : surveiller

Trois lignes de `docker compose logs api` :

(Image `maintai:0.5.0` construite par `docker compose up -d --build`, avec les volumes `models/`, `data/` et `logs/` du `compose.yaml`. Le port 8000 du PC était pris par un autre conteneur, donc l'API a été publiée sur le port 8001 : `-p 8001:8000`.)

```
INFO GET /health 200 0.9 ms
INFO POST /v1/predict 401 2.2 ms
INFO POST /v1/predict 200 12.7 ms
```

Réponse de `GET /stats` après vos essais :

```
{"requests":103,"errors":0,"mean_latency_ms":47.2,"by_status":{"200":102,"401":1}}
```

| Relevés envoyés | Commande | Sortie de `python -m maintai.drift` (variable, écart) | Code de sortie |
|---|---|---|---|
| normaux | `simulate --key ...` | 50 relevés : `temperature_c 0.02 ok`, `vibration_mm_s 0.06 ok`, `load_pct 0.02 ok`, `runtime_hours 0.12 ok` → « Pas de dérive. » | 0 |
| puis plus chauds | `simulate --key ... --hotter 15 --seed 2` | 100 relevés : **`temperature_c 0.76 DÉRIVE`**, `vibration_mm_s 0.03 ok`, `load_pct 0.04 ok`, `runtime_hours 0.13 ok` | 1 |

Le run de la pull request après le sprint 2 : lien, durée, résultat.

https://github.com/ERRIABDO27/TP7/actions/runs/47090422767 · 3 min 40 s (job `test` 2 min 36 s, job `image` 57 s) · **vert** : 50 tests passés, artefact `maintai-modele` produit, image construite ; l'étape « Publier l'image » est « skipped » car ce n'est pas un tag.

## 4. Sprint 3 : publier et déployer

Le nom complet de l'image publiée (dernière ligne de l'étape « Publier l'image ») :

```
Image publiée : ghcr.io/erriabdo27/maintai:v0.5.0
```

Run du tag : https://github.com/ERRIABDO27/TP7/actions/runs/47096450350 (vert à la 2ᵉ tentative ; artefact `maintai-modele`, 46 Ko).
Deux incidents en route :
- le premier tag `v0.5.0` avait été posé sur le premier commit (README seul), avant que `main` contienne le TP7 : aucun `ci.yml`, donc aucun run. Tag supprimé, puis reposé sur le bon commit.
- au premier essai, `docker push` a fini par `error from registry: denied` (connexion et couches acceptées, manifeste refusé) : le dépôt n'avait pas le droit d'écrire dans le paquet `maintai`. Après correction des droits (paquet relié au dépôt avec le rôle Write), « Re-run failed jobs » a publié l'image.

Sur le PC de déploiement (dossier `%USERPROFILE%\maintai-prod`, membre : erriabdo7), sortie de `docker compose ps` :

```
NAME                 IMAGE                               COMMAND                  SERVICE   STATUS         PORTS
maintai-prod-api-1   ghcr.io/erriabdo27/maintai:v0.5.0   "uvicorn maintai.api…"   api       Up 3 seconds   0.0.0.0:8000->8000/tcp
maintai-prod-ui-1    ghcr.io/erriabdo27/maintai:v0.5.0   "python -m streamlit…"   ui        Up 3 seconds   0.0.0.0:8501->8501/tcp
```

Contenu du dossier : `compose.yaml`, `.env`, `models/` et `data/` (artefact `maintai-modele` dézippé à côté de `compose.yaml`). Premier `docker compose up -d` : `error from registry: denied`, car le `.env` contenait encore l'exemple `ghcr.io/compte/maintai:v0.5.0` ; corrigé en `ghcr.io/erriabdo27/maintai:v0.5.0`.

IPv4 Wi-Fi du PC de déploiement : `192.168.25.84`.

| Essai, depuis un **autre** PC | Adresse utilisée | Réponse |
|---|---|---|
| `GET /health` | `http://192.168.25.84:8000/health` | `{"status":"ok","model_loaded":true}` |
| le titre de `/docs` | `http://192.168.25.84:8000/docs` | `MaintAI API 0.5.0` |
| l'interface Streamlit | `http://192.168.25.84:8501` | conteneur `maintai-prod-ui-1` démarré, port 8501 publié |
| `simulate --url ... --hotter 15` | `http://localhost:8000` (lancé sur le PC de déploiement) | `50 relevés envoyés à http://localhost:8000 : 16 alertes` |

Journal de l'API (`docker compose logs api`) pendant l'envoi :

```
api-1  | 2026-12-03 12:12:50,322 INFO POST /v1/predict 200 45.9 ms
api-1  | 2026-12-03 12:12:50,370 INFO POST /v1/predict 200 46.8 ms
```

`GET /stats` : `{"requests":52,"errors":0,"mean_latency_ms":46.8,"by_status":{"200":52}}`

Sortie de `docker compose exec api python -m maintai.drift` sur le PC de déploiement :

```
50 relevés reçus, comparés à 5000 relevés d'entraînement
  temperature_c    écart  1.48   DÉRIVE
  vibration_mm_s   écart  0.06   ok
  load_pct         écart  0.02   ok
  runtime_hours    écart  0.12   ok
Dérive sur : temperature_c. Vérifiez les capteurs, puis réentraînez si besoin.
```
Code de sortie : 1.

Pourquoi l'écart de `temperature_c` est-il plus grand ici qu'au sprint 2, pour des relevés aussi chauds ?

Au sprint 2, `logs/predictions.jsonl` contenait d'abord 50 relevés normaux puis 50 relevés chauds : la moyenne des 100 relevés reçus ne s'écartait que d'environ la moitié des +15 °C (écart 0.76). Sur le PC de déploiement, le journal est neuf et ne contient que les 50 relevés chauds : la moyenne reçue porte tout le décalage, donc l'écart est environ deux fois plus grand (1.48). La dérive dépend de la fenêtre de relevés qu'on compare.

Mise à jour puis retour arrière :

| Étape | Valeur de `MAINTAI_IMAGE` | Version affichée dans `/docs` | Durée |
|---|---|---|---|
| version 1 | `ghcr.io/erriabdo27/maintai:v0.5.0` | 0.5.0 | premier déploiement (image téléchargée depuis ghcr.io) |
| version 2 | `ghcr.io/erriabdo27/maintai:v0.5.1` | 0.5.1 | 81 s (dont le téléchargement de la nouvelle image) |
| retour arrière | `ghcr.io/erriabdo27/maintai:v0.5.0` | 0.5.0 | **5 s** (image déjà en cache, aucune reconstruction) |

La version 0.5.1 : `__version__ = "0.5.1"` dans `maintai/__init__.py`, tag `v0.5.1`, run vert https://github.com/ERRIABDO27/TP7/actions/runs/47103819900 (2 min 26 s), image `ghcr.io/erriabdo27/maintai:v0.5.1`. Durée mesurée entre la modification du `.env` (puis `docker compose up -d`) et la première réponse de `/openapi.json` avec la bonne version.

Que faut-il sur le PC de déploiement ? Qu'est-ce qui n'y est **pas** ?

Il faut : Docker, le `compose.yaml` du dossier `deploy/`, un `.env` écrit à la main (`MAINTAI_IMAGE` et la clé d'API), et les dossiers `models/` et `data/` de l'artefact `maintai-modele` du même run. Il n'y a **pas** : Python, le code source, Git, ni l'environnement d'entraînement. L'image vient de ghcr.io, déjà testée par la CI.

## 5. Comparaison : MLflow + Docker + GitHub Actions, Kubeflow, Azure ML

| Critère | Notre chaîne (MLflow, DVC, Docker, Actions) | Kubeflow | Azure ML |
|---|---|---|---|
| Où ça tourne | nos PC, et les machines Linux prêtées par GitHub pour la CI | un cluster Kubernetes (sur site ou cloud) | le cloud Microsoft Azure (service géré) |
| Ce qu'il faut installer ou payer | Python, Docker Desktop ; GitHub et ghcr.io gratuits pour un dépôt public | installer et maintenir Kubernetes + Kubeflow ; coût du cluster (nœuds, GPU) et du temps d'administration | un abonnement Azure ; on paie le calcul à la minute et le stockage, rien à installer côté serveur |
| Suivi des expériences | MLflow (local, `mlruns/`) | Kubeflow Pipelines garde les runs et artefacts ; souvent couplé à MLflow | intégré : jobs, métriques et registre de modèles dans le studio (compatible MLflow) |
| Pipeline d'entraînement planifié | à la main ou par la CI (`python -m maintai.train`) ; pas de planification native | pipelines `@dsl.pipeline`, exécutions récurrentes planifiées sur le cluster | pipelines et jobs planifiés sur des `compute` clusters (`az ml job create`) |
| Mise en service du modèle | image Docker publiée sur ghcr.io, `docker compose up -d` sur un PC | KServe / déploiements Kubernetes, mise à l'échelle automatique | endpoints en ligne gérés (managed online endpoints), mise à l'échelle par Azure |
| Surveillance | `/health`, journal des requêtes, `/stats`, `python -m maintai.drift` (fait main) | Prometheus / Grafana à ajouter sur le cluster | Azure Monitor, Application Insights, surveillance de dérive des données intégrée |
| Quand ça vaut la complexité | une équipe, un modèle, budget nul, déploiement simple | beaucoup de modèles, réentraînement planifié, gros volumes, GPU, plusieurs équipes, une équipe capable d'opérer Kubernetes | l'entreprise est déjà sur Azure et ne veut pas gérer de serveurs ; besoin de conformité et de mise à l'échelle sans équipe d'infrastructure |

Pour MaintAI aujourd'hui, que recommandez-vous, et à partir de quand changeriez-vous d'avis ?

Notre chaîne actuelle : un seul modèle, une petite équipe, aucun budget, et elle couvre déjà les tests, la publication d'une image testée, le déploiement et le retour arrière en quelques secondes. Nous changerions d'avis si MaintAI devait servir de nombreux sites ou modèles, être réentraîné automatiquement sur un planning, ou tenir une charge qui exige la mise à l'échelle : Azure ML si l'entreprise est déjà cliente d'Azure, Kubeflow si elle dispose d'un cluster Kubernetes et d'une équipe pour l'opérer.

## 6. Décision : l'ADR 006

Dans `docs/adr/006-deploiement.md` : comment l'image et le modèle arrivent sur le PC de déploiement, et comment revenir en arrière. Résumez en deux phrases :

L'image est construite et testée par GitHub Actions puis publiée sur ghcr.io uniquement pour un tag `v*`, et le modèle (`models/`, `data/sensors.csv`) est téléchargé depuis l'artefact `maintai-modele` du même run ; le PC de déploiement n'a que Docker, `compose.yaml` et un `.env`. Pour revenir en arrière, on remet le tag précédent dans `MAINTAI_IMAGE` du `.env` et on relance `docker compose up -d`, ce qui prend quelques secondes.

## 7. Questions de compréhension

1. Intégration continue : que vérifie-t-elle, et que ne vérifie-t-elle pas ?
   Elle vérifie, sur une machine neuve, que le projet s'installe, respecte le style (ruff), que les données et le modèle se produisent, que les tests passent et que l'image Docker se construit. Elle ne vérifie pas ce que les tests ne couvrent pas, ni la qualité des prédictions sur des données réelles, ni le bon fonctionnement en production (réseau, pare-feu, `.env`, dérive des données).
2. Pourquoi l'image n'est-elle publiée que pour un tag `v*`, et pas à chaque push ?
   Un tag marque une version voulue, identifiée et stable (v0.5.0) : on sait exactement quel code tourne et on peut y revenir. Publier à chaque push remplirait le registre de versions intermédiaires non choisies, et rendrait le retour arrière ambigu.
3. Le mot de passe de ghcr.io n'apparaît nulle part dans `ci.yml`. D'où vient-il ?
   De `secrets.GITHUB_TOKEN` : un jeton temporaire créé par GitHub pour chaque run, valable seulement pendant ce run, avec les droits déclarés dans `permissions` (`packages: write`).
4. `/health` répond `ok` mais les prédictions sont fausses. Lequel des trois niveaux de surveillance peut le voir ?
   Le niveau 3, la surveillance du modèle : la comparaison des relevés reçus (`logs/predictions.jsonl`) avec les données d'entraînement par `python -m maintai.drift`. `/health` dit seulement que le service répond et que le modèle est chargé ; `/stats` et le journal ne voient que les codes et les durées.

## 8. Le rendu Git

- Lien de la pull request : https://github.com/ERRIABDO27/TP7/pull/1 ⟨si vous ouvrez une PR de rendu (`tp7-rendu`), mettez son lien ici⟩
- La CI est verte sur la pull request : oui (run 47090422767)
- Le tag `tp7` existe sur GitHub : oui (posé sur `main` après la fusion de la pull request de rendu)
- `git status` avant le commit : `.env`, `models/`, `logs/` ou `data/*.csv` apparaissaient-ils ? non (ignorés par `.gitignore`)

## 9. Ce qui reste flou

- Les droits du paquet ghcr.io : le premier `docker push` a été refusé (`denied`) alors que la connexion avait réussi. Il a fallu relier le paquet au dépôt (« Manage Actions access »). On comprend mal quand ce lien est créé automatiquement et quand il ne l'est pas.
- Le modèle n'est pas dans l'image : il voyage à part, dans l'artefact du run, qui expire. Comment garantir sur la durée que le modèle déployé correspond bien au tag de l'image ?
- Le seuil de dérive (0.5 écart-type) et la fenêtre de relevés : le même +15 °C donne 0.76 ou 1.48 selon les relevés déjà présents dans le journal. Comment choisir la fenêtre en production ?
