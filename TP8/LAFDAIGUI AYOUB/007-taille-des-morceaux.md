# ADR 007 : Taille et chevauchement des morceaux pour la recherche par le sens

Date : 10/12/2026 · Auteurs : Lafdaigui Ayoub

## Contexte

La recherche par le sens découpe les 17 documents de `corpus/` en morceaux et rend les k = 3 morceaux les plus proches d'une question (`qwen3-embedding:0.6b`, vecteurs de 1024 nombres). En séance 11, `qwen2.5:1.5b` lira ces morceaux pour répondre au technicien, sur un portable sans carte graphique : la taille des morceaux décide à la fois de la qualité de la recherche et de la quantité de texte que le LLM devra lire.

## Options étudiées

Mesures sur les 15 questions de `rag_eval/questions.jsonl` :


| Taille, chevauchement | Morceaux | Index (s) | hit@1 | hit@3 | Mots lus par le LLM (k = 3) |
| --------------------- | -------- | --------- | ----- | ----- | --------------------------- |
| 30, 10                | 118      | 23        | 0,53  | 0,80  | ≈ 90                       |
| 60, 15                | 55       | 21        | 0,60  | 0,87  | ≈ 180                      |
| 150, 30               | 22       | 15        | 0,67  | 0,87  | ≈ 450                      |

1. **30 mots, chevauchement 10** : le moins de texte à lire, mais le plus mauvais résultat (hit@3 = 0,80, hit@1 = 0,53). Les petits morceaux coupent la réponse de son sujet (la pression des prises d'air, la panne de la presse 3 en 2024, la vidange de la presse sont ratées). Écartée.
2. **60 mots, chevauchement 15** : hit@3 = 0,87, comme 150 mots, avec 2,5 fois moins de texte par question. hit@1 un peu plus faible (0,60).
3. **150 mots, chevauchement 30** : meilleur hit@1 (0,67) et index le plus rapide (22 morceaux, 15 s). Mais même hit@3 que 60 mots, et le LLM devrait lire environ 450 mots par question. Un gros morceau mélange aussi plusieurs sujets (il rate « où jeter les chiffons pleins d'huile », noyé dans un long passage du manuel d'atelier qui traite de plusieurs sujets).

## Décision

**60 mots, chevauchement 15.** En séance 11, le LLM lira les 3 morceaux trouvés : c'est donc hit@3 qui compte, et 60 mots atteint le meilleur hit@3 mesuré (0,87, 13/15) en donnant au LLM environ 180 mots au lieu de 450. Sur un portable sans carte graphique, où une réponse prend déjà 4 à 7 s, moins de texte à lire veut dire une réponse plus rapide et moins de risque que le petit modèle se perde.

## Conséquences

- Facilite : une consigne courte pour le LLM en séance 11 (environ 180 mots de documents), donc des réponses plus rapides.
- Coûte : hit@1 = 0,60 au lieu de 0,67 ; le bon passage n'est souvent pas le premier, il faut garder k = 3 et ne pas passer à k = 1.
- À surveiller : les deux questions encore ratées. « Le moteur de la presse est brûlant… » (le bon morceau sur la surchauffe arrive 6ᵉ : la question dit « brûlant », pas « température ») et « Tous les combien faut-il vidanger l'huile… ». Une reformulation de la question par le LLM pourra être testée en séance 11.
- Tout changement de taille ou de modèle d'embedding oblige à reconstruire l'index (`python -m maintai.rag.index`) avant `evaluate`.
