# Compte rendu · TP7 : intégration continue, surveillance et déploiement

**Groupe :** …  ·  **Membres :** …  ·  **Date :** …

> Remplissez chaque partie dans ce fichier, puis rendez-le avec la pull request du TP7.
> Collez les sorties du terminal entre les lignes ``` (trois accents graves).

---

## 1. Mise en place (dans `TP/TP7`)

Où se trouve votre fichier `ci.yml` dans le dépôt (chemin complet depuis la racine) ?

Dans le dépôt `repo_tp7` : `.github/workflows/ci.yml` (à la racine du dépôt).

Dernière ligne de `python -m pytest` après la mise en place : `50 passed` (après les corrections des sprints 1 et 2, sous Python 3.14). Le test initial n'a pas été exécuté car `pytest` n'était pas installé.

## 2. Sprint 1 : le fichier ci.yml

Votre fichier `ci.yml` (les deux jobs) : [`.github/workflows/ci.yml`](../../.github/workflows/ci.yml). Le projet se trouve dans `TP/TP7`, conformément au `working-directory` du workflow.

Premier run CI (il a été déclenché par un push sur `main`; aucune pull request n'a été créée) :

| Question | Réponse |
|---|---|
| lien du run (onglet Actions) | [Run 47086499778](https://github.com/co0kayn/repo_tp7/actions/runs/47086499778) |
| durée | 2 min 19 s |
| étape en échec | Aucune |
| étapes et job « skipped » | L'étape de publication GHCR a été ignorée (déclenchement par push, pas par tag); aucun job ignoré |
| tests en échec (journal de l'étape rouge) | Aucun : 50 tests réussis |

**Piège.** Avec `ci.yml` resté dans `TP/TP7/.github/workflows/`, que montre l'onglet Actions ? Pourquoi ?

Le workflow n'est pas découvert et l'onglet Actions ne montre pas de run pour ce fichier : GitHub ne lit les workflows que dans `.github/workflows/` à la racine du dépôt.

Pourquoi ne faut-il pas fusionner une pull request rouge ?

Le run rouge signifie qu'au moins une vérification a échoué; fusionner ferait entrer un changement non validé dans `main`.

## 3. Sprint 2 : surveiller

Trois lignes de `docker compose logs api` (la vérification locale a utilisé Uvicorn directement, Docker Desktop n'était pas disponible) :

```
INFO GET /health 200 1.8 ms
INFO POST /v1/predict 200 4.4 ms
INFO GET /stats 200 0.8 ms
```

Réponse de `GET /stats` après vos essais :

```
{"requests":101,"errors":0,"mean_latency_ms":1.4,"by_status":{"200":101}}
```

| Relevés envoyés | Commande | Sortie de `python -m maintai.drift` (variable, écart) | Code de sortie |
|---|---|---|---|
| normaux | `simulate --key ...` | 50 relevés : écarts 0.02, 0.06, 0.02, 0.12 ; pas de dérive | 0 |
| puis plus chauds | `simulate --key ... --hotter 15 --seed 2` | 100 relevés cumulés : `temperature_c` 0.76, DÉRIVE | 1 |

Après le sprint 2 : le même [run CI](https://github.com/co0kayn/repo_tp7/actions/runs/47086499778) a réussi sur `main` (push, pas pull request); 50 tests réussis et image construite. La publication GHCR a été ignorée car ce n'était pas un tag `v*`.

## 4. Sprint 3 : publier et déployer

Le nom complet de l'image publiée (dernière ligne de l'étape « Publier l'image ») :

```
ghcr.io/co0kayn/maintai:v0.5.2
```

Publication multi-architecture réussie : [run v0.5.1](https://github.com/co0kayn/repo_tp7/actions/runs/47095665598) et [run v0.5.2](https://github.com/co0kayn/repo_tp7/actions/runs/47100288418). Les images fournissent `linux/amd64` et `linux/arm64`.

Sur le Mac de déploiement, sortie de `docker compose ps` :

```
NAME           IMAGE                            SERVICE   STATUS
deploy-api-1   ghcr.io/co0kayn/maintai:v0.5.1   api       Up
deploy-ui-1    ghcr.io/co0kayn/maintai:v0.5.1   ui        Up
```

| Essai | Adresse utilisée | Réponse |
|---|---|---|
| `GET /health` (sur le Mac) | `http://localhost:8000/health` | `{"status":"ok","model_loaded":true}` |
| l'interface Streamlit (sur le Mac) | `http://localhost:8501` | HTTP 200 |
| `simulate --url ... --hotter 15` (sur le Mac) | `http://127.0.0.1:8000` | 50 relevés envoyés, 19 alertes |
| `GET /health` depuis un autre appareil | `http://192.168.28.205:8000/health` | `status: ok`, modèle chargé |
| l'interface Streamlit depuis un autre appareil | `http://192.168.28.205:8501` | Tableau de bord affiché |
| `simulate --url ... --hotter 15` depuis un autre PC | `http://192.168.28.205:8000` | À exécuter depuis le PC client |

Sortie de `docker compose exec api python -m maintai.drift` sur le PC de déploiement :

```
50 relevés reçus, comparés à 5000 relevés d'entraînement
  temperature_c    écart  1.54   DÉRIVE
  vibration_mm_s   écart  0.01   ok
  load_pct         écart  0.06   ok
  runtime_hours    écart  0.14   ok
Dérive sur : temperature_c. Vérifiez les capteurs, puis réentraînez si besoin.
Code de sortie : 1
```

Pourquoi l'écart de `temperature_c` est-il plus grand ici qu'au sprint 2, pour des relevés aussi chauds ?

Au sprint 2, le journal contenait 50 relevés normaux et 50 relevés chauds : la moyenne des deux groupes réduisait l'écart. Ici, les 50 relevés testés étaient tous chauds, donc l'écart à la référence d'entraînement est plus grand.

Mise à jour puis retour arrière :

| Étape | Valeur de `MAINTAI_IMAGE` | Version affichée dans `/docs` | Durée |
|---|---|---|---|
| version 1 | `v0.5.1` | `0.5.1` | Démarrage initial non chronométré |
| version 2 | `v0.5.2` | `0.5.2` | 4,54 s entre `docker compose up -d` et l'API prête |
| retour arrière | `v0.5.1` | `0.5.1` | 3,39 s |

Note : `v0.5.0` était AMD64 uniquement et ne démarrait pas sur ce Mac ARM64 (`exec format error`). Les versions `v0.5.1` et `v0.5.2` sont multi-architecture.

Que faut-il sur le PC de déploiement ? Qu'est-ce qui n'y est **pas** ?

Docker/Compose, `compose.yaml`, un `.env` avec l'image et la clé, et les dossiers `models/` et `data/` de l'artefact. Il n'y a ni Python ni le code source MaintAI.

## 5. Comparaison : MLflow + Docker + GitHub Actions, Kubeflow, Azure ML

Une page au plus. Complétez le tableau avec la démonstration et vos lectures.

| Critère | Notre chaîne (MLflow, DVC, Docker, Actions) | Kubeflow | Azure ML |
|---|---|---|---|
| Où ça tourne | PC/Docker; GitHub Actions pour CI | Cluster Kubernetes | Services cloud Azure |
| Ce qu'il faut installer ou payer | Docker; limites/quota du registre et de CI à vérifier | Cluster Kubernetes à exploiter, stockage et calcul | Abonnement Azure et ressources de calcul/stockage utilisées |
| Suivi des expériences | MLflow | Composants/stockage à configurer dans le cluster | Azure ML, service géré |
| Pipeline d'entraînement planifié | GitHub Actions déclenché par push/tag; planification à ajouter | Kubeflow Pipelines, adapté aux pipelines orchestrés | Jobs et pipelines Azure ML |
| Mise en service du modèle | Image GHCR + Compose, modèle fourni par artefact | Serving sur Kubernetes, à configurer | Endpoints/services Azure ML |
| Surveillance | `/health`, `/stats`, journaux et détection de dérive MaintAI | À configurer dans l'environnement Kubernetes | Outils Azure intégrés, configuration et coûts à prévoir |
| Quand ça vaut la complexité | Petite équipe, démonstration, peu de machines | Plusieurs pipelines/modèles, volumes et équipes nécessitant Kubernetes | Organisation déjà sur Azure, besoin de services gérés |

Pour MaintAI aujourd'hui, nous recommandons Docker Compose, GHCR et GitHub Actions. Nous réévaluerions Kubeflow si l'orchestration Kubernetes et les pipelines nombreux devenaient nécessaires, ou Azure ML si l'organisation adoptait Azure et souhaitait des services managés.

Le workflow publie l'image sur GHCR pour un tag `v*`; le modèle et les données viennent de l'artefact du run CI associé. Le déploiement choisit le tag dans `.env`; revenir en arrière consiste à remettre le tag précédent puis relancer `docker compose up -d`.

## 6. Décision : l'ADR 006

Dans `docs/adr/006-deploiement.md` : comment l'image et le modèle arrivent sur le PC de déploiement, et comment revenir en arrière. Résumez en deux phrases :

GitHub Actions teste et construit l'image; le tag `v*` publie l'image sur GHCR et le modèle/données sont téléchargés comme artefact du même run pour le PC de déploiement. Pour revenir en arrière, remettre dans `.env` le tag précédent puis lancer `docker compose up -d`.

## 7. Questions de compréhension

1. Intégration continue : que vérifie-t-elle, et que ne vérifie-t-elle pas ?
   Elle vérifie lint, génération/entraînement, tests et construction de l'image; elle ne prouve pas que le modèle prédit correctement dans le monde réel ni que le déploiement chez un utilisateur fonctionne.
2. Pourquoi l'image n'est-elle publiée que pour un tag `v*`, et pas à chaque push ?
   Le tag représente une version publiée et reproductible; les autres pushes sont testés mais ne doivent pas automatiquement remplacer l'image livrable.
3. Le mot de passe de ghcr.io n'apparaît nulle part dans `ci.yml`. D'où vient-il ?
   GitHub fournit un `GITHUB_TOKEN` temporaire au workflow; le secret n'est pas écrit dans le dépôt.
4. `/health` répond `ok` mais les prédictions sont fausses. Lequel des trois niveaux de surveillance peut le voir ?
   Le niveau de surveillance du modèle (dérive des entrées), en plus des journaux et métriques si les erreurs sont visibles. `/health` ne teste que la disponibilité du service.

## 8. Le rendu Git

- Lien de la pull request : [PR #1](https://github.com/co0kayn/repo_tp7/pull/1) (multi-architecture) et [PR #2](https://github.com/co0kayn/repo_tp7/pull/2) (version de rollback), toutes deux fusionnées.
- La CI est verte sur les pull requests : oui; tests et build réussis.
- Le tag `tp7` existe sur GitHub et pointe sur le commit final de la remise.
- `git status` avant le commit : `.env`, `models/`, `logs/` et `data/*.csv` n'apparaissaient pas parmi les fichiers ajoutés. Les artefacts de déploiement sont ignorés.

## 9. Ce qui reste flou

Les publications GHCR `v0.5.1`/`v0.5.2`, les accès santé/interface depuis un autre appareil, le déploiement ARM64 et le retour arrière `v0.5.2` → `v0.5.1` sont vérifiés. Il reste à envoyer les relevés de simulation depuis le PC client et noter son résultat.
