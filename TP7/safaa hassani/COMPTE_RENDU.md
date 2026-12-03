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

Le résultat attendu après complétion du TP est `50 passed`. Le résultat d’une exécution locale n’a pas été consigné dans les éléments fournis pour ce compte rendu.

## 2. Sprint 1 : le fichier ci.yml

Le workflow [`ci.yml`](https://github.com/Hassani222/dev_TP-/blob/main/.github/workflows/ci.yml) lance les contrôles sur push vers `main`, pull request et tag `v*`. Le job `test` installe les dépendances, installe MaintAI, lance Ruff, génère les données et le modèle, puis exécute pytest et téléverse l’artefact `maintai-modele`. Le job `image` dépend du succès de `test`, construit l’image Docker et ne la publie dans GHCR que lorsqu’un tag `v*` est poussé.

| Question sur le premier run de PR | Résultat pour ce travail |
|---|---|
| Lien et durée | Aucun run de pull request n’a été fourni. |
| Étape rouge et tests en échec | Non observés. Le polycopié prévoit 5 tests en échec au sprint 1 avant l’implémentation de la surveillance; copier la sortie réelle d’Actions si ce run a été réalisé. |
| Étapes/job « skipped » | Non observés. Le job `image` attend `test` et sera ignoré si `test` échoue. |

GitHub ne charge un workflow que depuis `.github/workflows/` à la racine du dépôt. Si le dossier `.github` est déplacé sous `TP7/`, l’onglet Actions ne détecte pas le workflow. Une PR rouge ne doit pas être fusionnée car les contrôles configurés n’ont pas réussi.

## 3. Sprint 2 : journal et dérive

Le middleware `log_requests` mesure le temps avant et après `await call_next(request)`, enregistre le statut et la durée en millisecondes, puis écrit une ligne de journal. L’endpoint `/stats` expose les compteurs de requêtes, les erreurs 5xx, la latence moyenne et le nombre de réponses par statut. `predict` ajoute chaque prédiction au fichier `logs/predictions.jsonl`.

`mean_shift` calcule la différence absolue entre la moyenne de référence et la moyenne actuelle, divisée par l’écart-type de référence. Le seuil configuré est `0.5`; le rapport retourne le code `1` si une variable dépasse ce seuil.

Les écarts ci-dessous sont les valeurs attendues avec des logs neufs, le jeu d’entraînement par défaut (5 000 lignes, seed 42) et les options de simulation données dans le polycopié. Après la deuxième simulation, les deux lots sont comparés ensemble, soit 100 relevés cumulés.

| Relevés | Commande | Écarts attendus (température, vibration, charge, durée) | Code attendu |
|---|---|---|---|
| 50 normaux | `python -m maintai.simulate --key 123` puis `python -m maintai.drift` | `0.02`, `0.06`, `0.02`, `0.12` — pas de dérive | `0` |
| 50 normaux puis 50 plus chauds | `python -m maintai.simulate --key 123 --hotter 15 --seed 2` puis `python -m maintai.drift` | `0.76`, `0.03`, `0.04`, `0.13` — dérive sur `temperature_c` | `1` |

Ces écarts peuvent varier si le fichier d’entraînement ou le contenu antérieur du journal diffère. Le résultat réellement observé doit être recopié depuis le terminal. Dans PowerShell, afficher le code de sortie immédiatement après `drift` avec `$LASTEXITCODE`.

Extrait réel de `docker compose logs api` : [à relever après les simulations].  
Réponse réelle de `curl.exe http://localhost:8000/stats` : [à relever après les simulations].  
Run de PR après le sprint 2 : aucun lien de run de PR n’a été fourni; le polycopié attend un résultat vert avec 50 tests.

## 4. Sprint 3 : publier et déployer

Si l’image est publiée sous le compte GitHub `Hassani222`, son nom attendu pour le tag du cours est `ghcr.io/hassani222/maintai:v0.5.0`. La publication réelle de ce paquet n’est pas confirmée dans les éléments disponibles.

Les essais de déploiement multi-PC et les captures de commandes n’ont pas été fournis :

| Essai | Adresse/commande | Résultat observé |
|---|---|---|
| `GET /health` depuis un autre PC | `http://<IP>:8000/health` | À relever sur le PC client |
| Interface Streamlit depuis un autre PC | `http://<IP>:8501` | À relever sur le PC client |
| Simulation chaude | `python -m maintai.simulate --url http://<IP>:8000 --key 123 --hotter 15` | À relever après exécution |
| Dérive dans le conteneur | `docker compose exec api python -m maintai.drift` | À relever après exécution |

Le conteneur compare les relevés avec les données d’entraînement présentes sur le PC de déploiement. La valeur d’écart peut donc différer si le jeu d’entraînement ou l’historique de prédictions diffère de l’essai local.

| Étape | Valeur de `MAINTAI_IMAGE` | Version affichée dans `/docs` | Durée observée |
|---|---|---|---|
| Version initiale | `ghcr.io/hassani222/maintai:v0.5.0` | À vérifier | À mesurer |
| Mise à jour | `ghcr.io/hassani222/maintai:v0.5.1` | À vérifier | À mesurer |
| Retour arrière | `ghcr.io/hassani222/maintai:v0.5.0` | À vérifier | À mesurer |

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

- Dépôt personnel du projet : [Hassani222/dev_TP-](https://github.com/Hassani222/dev_TP-), commit `be26faf`.
- Dossier de rendu ajouté au dépôt de groupe : [TP7/safaa hassani](https://github.com/co0kayn/Projet_dev_mob_G7/tree/main/TP7/safaa%20hassani), commit `72c54c1`.
- Pull request et statut vert d’une PR : aucune PR n’a été fournie; le travail a été poussé directement sur `main`.
- Tag `tp7` : sa création/p publication n’est pas confirmée.
- `.env`, `models/`, `logs/`, `data/*.csv` : exclus du commit et ignorés par Git; le `.env` reste local.

## 9. Ce qui reste à vérifier ou à compléter

Après avoir lancé le TP, ajouter les sorties réelles de `/stats` et `docker compose logs api`, les liens/durées des runs Actions, les réponses obtenues depuis un autre PC et les versions `/docs` pendant la mise à jour et le retour arrière. Les valeurs d’écart dans la section 3 sont des résultats attendus calculés à partir des paramètres par défaut, pas une capture de ton exécution.
