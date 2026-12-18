# ADR 006 : déployer une image versionnée avec son modèle

Date : 03/12/2026 · Auteurs : équipe MaintAI

## Contexte

Le PC de déploiement doit pouvoir lancer l’API sans installer Python ni récupérer le code source. La version du service doit être identifiable et remplaçable rapidement en cas de problème.

## Options étudiées

1. Construire l’image et entraîner le modèle sur le PC de déploiement : simple au début, mais le résultat dépend des outils, des données et de l’environnement de cette machine.
2. Publier une image Docker versionnée et joindre au run CI l’artefact du modèle et des données : déploiement reproductible, au prix d’un registre d’images et du transfert séparé du modèle.

## Décision

Nous retenons l’option 2. GitHub Actions construit et teste l’image, puis la publie dans GHCR pour les tags `v*`. Le run conserve l’artefact `maintai-modele`; sur le PC de déploiement, on télécharge et décompresse cet artefact à côté de `deploy/compose.yaml`, puis Docker Compose récupère l’image désignée par `MAINTAI_IMAGE` dans `.env`.

## Conséquences

Le PC de déploiement n’a besoin que de Docker, du fichier Compose, d’un `.env` correctement configuré et des dossiers `models/` et `data/` extraits de l’artefact. Pour revenir en arrière, on remet dans `MAINTAI_IMAGE` le tag précédent, puis on exécute `docker compose up -d`.

Cette approche demande une connexion au registre et le transfert manuel de l’artefact du modèle correspondant au tag. Il faut conserver les tags et artefacts associés, protéger la clé API et rendre le paquet GHCR accessible au PC de déploiement. Une image seule ne suffit pas : le modèle est monté séparément dans le conteneur.
