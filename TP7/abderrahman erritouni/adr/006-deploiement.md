# ADR 006 : déployer MaintAI par une image publiée sur ghcr.io et un compose.yaml

Date : 03/12/2026 · Auteurs : erriabdo7 (dépôt ERRIABDO27/TP7)

## Contexte
Jusqu'au TP6, l'image Docker de MaintAI n'existait que sur le PC qui l'avait construite, et les tests ne tournaient que si quelqu'un pensait à lancer `pytest`. Le chef de projet exige que la version en service soit une version testée, qu'on puisse remplacer par la précédente en une minute, sur un PC qui n'a ni Python ni le code.

## Options étudiées
1. **Copier le code sur le PC de déploiement et lancer `docker compose up --build`** : simple, aucun registre. Mais il faut Python ou au moins le code et le contexte de build sur ce PC, chaque PC construit sa propre image (rien ne garantit qu'elle est celle qui a passé les tests), et un retour arrière demande un `git checkout` puis une reconstruction.
2. **Image construite et testée par GitHub Actions, publiée sur ghcr.io pour chaque tag `v*` ; le PC de déploiement ne garde qu'un `compose.yaml` et un `.env`** : l'image qui tourne est exactement celle qu'a validée la CI, et changer de version revient à changer une ligne. Il faut un registre (gratuit pour un paquet public) et la publication dépend de GitHub.
3. **Plateforme gérée (Azure ML, Kubeflow/KServe)** : mise à l'échelle et surveillance intégrées, mais un abonnement payant ou un cluster Kubernetes à opérer, disproportionné pour un modèle et une petite équipe.

## Décision
Option 2. À chaque push sur `main` et à chaque pull request, le workflow `.github/workflows/ci.yml` installe le projet, lance ruff, produit les données et le modèle, passe les 50 tests et construit l'image. Pour un tag `v*` seulement, le job `image` (qui attend `needs: test`) publie `ghcr.io/erriabdo27/maintai:<tag>` avec le jeton temporaire `GITHUB_TOKEN`. Aucun mot de passe n'est écrit dans le dépôt.

**Comment l'image et le modèle arrivent sur le PC de déploiement :**
- l'image est tirée de ghcr.io par `docker compose up -d` ; le paquet est public, donc aucune connexion n'est nécessaire ;
- le modèle (`models/`) et la référence de dérive (`data/sensors.csv`) viennent de l'artefact `maintai-modele` **du même run** que l'image, dézippé à côté de `compose.yaml` et monté en lecture seule ;
- le `.env`, écrit à la main et jamais commité, donne `MAINTAI_IMAGE` (la version) et `MAINTAI_API_KEY`.

**Comment revenir en arrière :** on remet le tag précédent dans `MAINTAI_IMAGE` (par exemple `v0.5.1` → `v0.5.0`) puis `docker compose up -d`. L'image précédente est encore dans le cache local : le retour prend quelques secondes, sans reconstruction ni accès au code.

## Conséquences
- **Facilité :** la version en service est une ligne du `.env` ; chaque version publiée a passé les tests ; le PC de déploiement n'a besoin que de Docker.
- **Coût :**
  - dépendance à GitHub et à ghcr.io : sans réseau, pas de nouvelle version ;
  - le paquet est public : n'importe qui peut tirer l'image (acceptable ici, aucun secret n'est dedans ; sinon `docker login` avec un jeton en lecture) ;
  - l'artefact du modèle expire (90 jours par défaut) et se télécharge à la main : le modèle n'est pas dans l'image, il faut garder l'artefact qui correspond au tag ;
  - le déploiement reste manuel sur un seul PC, sans redondance ni mise à l'échelle.
- **À surveiller :**
  - `GET /health` (le service répond) ;
  - `docker compose logs api` et `GET /stats` (codes et durées) ;
  - `docker compose exec api python -m maintai.drift`, car le modèle peut être chargé et répondre « ok » tout en recevant des données qui ne ressemblent plus à l'entraînement (dérive de `temperature_c` observée à 1,48 écart-type).
