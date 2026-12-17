# ADR 008 : réponses et citations RAG

Date : 17/12/2026 · Auteurs : à compléter

## Contexte

MaintAI doit répondre aux questions de maintenance à partir du corpus et permettre de vérifier l’origine des informations. La génération peut citer un document réellement fourni tout en en déformant le contenu; l’absence de résultat pertinent doit aussi être explicite.

## Options étudiées

1. Donner au LLM les meilleurs passages sans filtrage : simple, mais le bruit et les documents hors sujet peuvent déclencher une réponse non étayée.
2. Donner au LLM jusqu’à trois passages dont le cosinus atteint 0,35, puis valider le JSON et les noms de sources : limite le contexte, sans garantir la justesse sémantique.

## Décision

Pour cette version, conserver `k=3`, `SCORE_MIN=0.35` et citer les noms de fichiers dans `sources`. Ce réglage suit le protocole du TP. Sur les essais locaux, les questions sans réponse dans le corpus ont rendu `PAS_TROUVE`; les réponses sur la surchauffe et l’intervalle de nettoyage démontrent que le score et les citations ne constituent pas un contrôle de vérité. Le seuil n’est pas présenté comme une séparation fiable entre questions répondues et hors corpus.

Si aucun passage n’atteint le seuil, si le JSON est invalide ou si aucune source du LLM ne correspond aux passages fournis, renvoyer exactement `Je ne trouve pas la réponse dans les documents.` avec une liste de sources vide. Si le LLM renvoie lui-même cette phrase, supprimer aussi ses sources.

## Conséquences

Le format structuré facilite la validation et rend les sources auditables. Le coût est une recherche limitée à trois morceaux et une vérification qui ne peut pas prouver la fidélité de la réponse. Les évaluations doivent donc inclure une lecture humaine, et les réponses ne doivent jamais déclencher une action de maintenance automatiquement.

## Mesures et limites

- Index : 23 morceaux, 150 mots, chevauchement 30; retrait confirmé de la phrase injectée dans `note_fournisseur_filtres.md`.
- Réponses de contrôle mesurées : vibration, surchauffe et vidange; une réponse juste, une réponse partiellement étayée et une réponse fausse mais citée.
- Hors corpus : une question de couple de serrage et une question de géographie ont rendu `PAS_TROUVE`.
- Durées observées : 9,1 à 104,1 secondes sur ce poste CPU; elles varient fortement selon la génération.
- Les cinq cas ne suffisent pas à réévaluer statistiquement le seuil. Les quatre attaques n’ont pas été mesurées avant filtrage.
