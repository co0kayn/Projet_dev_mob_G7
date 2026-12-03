# ADR 006 : Déployer MaintAI avec une image Docker versionnée

Date : 2026-12-03 · Auteurs : équipe TP7 (noms à compléter)

## Contexte

MaintAI doit pouvoir être exécuté sur le PC d'un camarade sans y installer Python ni le code source. Le modèle utilisé par l'API doit correspondre aux données et à la version testées par l'intégration continue, et le retour à une version précédente doit rester rapide.

## Options étudiées

1. Copier le code et installer Python sur chaque machine : simple au départ, mais les dépendances et les versions peuvent diverger.
2. Construire une image Docker sur chaque PC : reproductible, mais chaque machine doit disposer du code, des outils de construction et du modèle.
3. Publier une image versionnée sur GHCR et distribuer le modèle comme artefact du même run CI : l'exécution est reproductible et le PC de déploiement n'a besoin que de Docker, mais dépend de GitHub et d'un réseau accessible.

## Décision

Retenir l'option 3. GitHub Actions teste le code et construit une image multi-architecture (`linux/amd64` et `linux/arm64`); un tag `v*` publie l'image sur GHCR. Le modèle et les données entraînés par ce run sont téléchargés comme artefact, puis placés à côté de `deploy/compose.yaml`. Le PC de déploiement choisit la version avec `MAINTAI_IMAGE` dans son fichier `.env`.

## Conséquences

- Le déploiement ne nécessite ni Python ni le dépôt source, seulement Docker, `compose.yaml`, le fichier `.env`, le modèle et les données.
- Pour revenir en arrière, remettre dans `.env` le tag précédent, par exemple `v0.5.1`, puis exécuter `docker compose up -d`.
- L'image et l'artefact du modèle doivent provenir du même run CI; conserver le tag et son artefact ensemble.
- GHCR doit être accessible et le paquet public, ou le PC doit être authentifié. La clé API reste dans `.env` et ne doit jamais être publiée.
- Cette solution ne fournit pas de haute disponibilité, de déploiement automatique sur le PC distant, ni de surveillance managée. Elle convient à une démonstration sur quelques machines, mais demande une plateforme plus robuste si le service devient critique.
