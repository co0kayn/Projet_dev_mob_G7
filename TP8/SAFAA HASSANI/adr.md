# ADR 007 : taille des morceaux pour l'index documentaire

Date : 10/12/2026 · Auteurs :  safaa hassani

## Contexte

MaintAI doit retrouver les passages utiles dans le corpus de procédures et de rapports. Des morceaux courts peuvent isoler une réponse, tandis que des morceaux longs gardent plus de contexte mais peuvent mélanger plusieurs sujets.

## Options étudiées

1. **30 mots, chevauchement de 10** : 118 morceaux, index construit en 70 s, hit@1 = 0,53 et hit@3 = 0,73. Les passages sont précis, mais le contexte est parfois coupé.
2. **150 mots, chevauchement de 30** : 22 morceaux, index construit en 58 s, hit@1 = 0,53 et hit@3 = 0,87. Le rappel dans le top 3 est meilleur et l'index est plus petit, mais chaque passage transporte davantage de contexte.

## Décision

Retenir 150 mots avec un chevauchement de 30 mots. Sur les 15 questions évaluées, hit@1 reste égal pour les deux tailles, tandis que hit@3 passe de 0,73 à 0,87. L'index est également plus rapide à construire. Ce gain de rappel dans les trois premiers résultats est utile avant le passage au LLM.

## Conséquences

La recherche retrouve plus souvent le bon passage dans ses trois propositions, au prix d'un contexte plus large. En séance 11, le LLM lira potentiellement trois morceaux de 150 mots, soit jusqu'à 450 mots environ ; il faudra vérifier que cela reste dans son budget de contexte.

Mesures obtenues localement avec `qwen3-embedding:0.6b`, Ollama, et les 15 questions de `rag_eval/questions.jsonl` le 10/12/2026. Les durées varient selon la machine et la charge.
