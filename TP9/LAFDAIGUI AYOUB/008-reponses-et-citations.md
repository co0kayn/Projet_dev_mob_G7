# ADR 008 : réponses et citations de l'assistant de maintenance

Date : 17/12/2026 · Auteurs : LAFDAIGUI AYOUB

## Contexte
Le chef d'atelier veut un assistant qui réponde aux techniciens à partir des 18 documents de l'atelier et qui indique toujours d'où vient la réponse. Le modèle est petit (`qwen2.5:1.5b`, sur CPU) : il se trompe et invente, donc il faut décider combien de passages lui donner, à partir de quelle proximité, sous quelle forme il cite, et ce qu'il fait quand rien de pertinent n'est trouvé.

## Options étudiées
1. **Nombre de morceaux k**
   - k = 1 : consigne courte et rapide, mais une réponse répartie sur deux passages est perdue (en séance 10, le bon passage n'est pas toujours premier).
   - **k = 3** : le bon document est parmi les 3 pour les 15 questions du corpus mesurées ; 4 à 19 s par réponse.
   - k = 5 : plus de chances, mais une consigne plus longue (plus lente sur CPU), et plus de passages voisins à mélanger : c'est déjà la première cause d'erreur mesurée (chiffons, presse brûlante).
2. **Seuil SCORE_MIN** (meilleur cosinus par question, mesuré) :
   - questions du corpus : 0,416 à 0,736 ; hors corpus : 0,198 (capitale), 0,344 (directeur), 0,491 (batterie), 0,619 (couple de serrage), 0,623 puis 0,396 (prix, avant et après le filtre du rôle).
   - Les deux familles se chevauchent : aucun seuil ne les sépare.
   - **0,35** : juste sous la plus faible bonne question (0,416) ; écarte la capitale et le directeur sans appeler le LLM (0,1 s au lieu de 5 à 15 s).
   - 0,45 : écarterait aussi « Peut-on mélanger deux graisses ? » (0,416) et « Où jeter les chiffons ? » (0,439), deux bonnes questions perdues.
3. **Format des citations**
   - Laisser le modèle écrire les sources dans son texte : impossible à vérifier.
   - **Un champ `sources: list[str]` obligatoire dans un JSON imposé (schéma Pydantic `Reponse`)**, et le code ne garde que les noms des documents réellement donnés, sans doublon. Mesuré : avec `sources = []` par défaut, le champ n'est pas obligatoire, le modèle ne le remplit pas, et toutes les réponses deviennent « Je ne trouve pas ».

## Décision
- k = 3, `SCORE_MIN = 0,35`.
- Chaque morceau est donné entre `<document source="...">` et `</document>` ; la réponse est un JSON `{reponse, sources}` lu par Pydantic.
- Le code retire toute source qui n'était pas parmi les morceaux donnés. Plus aucune source, JSON illisible ou réponse « Je ne trouve pas » : l'assistant rend exactement **« Je ne trouve pas la réponse dans les documents. »** avec `sources = []`.
- Aucun morceau au-dessus du seuil : même réponse, **sans appeler le LLM**.
- Les documents réservés (`<!-- acces: admin -->`) sont retirés de la recherche pour le technicien ; les phrases qui donnent des ordres au modèle sont retirées à l'indexation.

Raison principale : la contrainte du projet est la traçabilité. Une réponse non sourcée, ou sourcée par un document que le modèle n'a pas reçu, n'est jamais montrée au technicien.

## Conséquences
- Mesuré sur 20 questions (rôle technicien) : questions du corpus, 10 justes, 3 fausses mais citées, 2 « Je ne trouve pas » ; hors corpus, 4 « Je ne trouve pas » sur 5 après le filtre du rôle (la batterie répond encore à côté).
- Une source citée ne garantit pas une réponse juste : 3 réponses sur 15 citent le bon document et disent autre chose (dont « ne pas arrêter » un moteur brûlant, ce qui est dangereux). L'interface doit afficher les sources pour que le technicien relise la procédure, et MaintAI n'agit jamais à partir d'une réponse.
- Des abandons restent possibles alors que la réponse existe (6 bar, 14 avril) : préférable à une invention, mais à suivre.
- À surveiller : refaire la mesure des 20 questions après tout changement de corpus, de taille de morceaux, de modèle ou de k, car une seule modification peut corriger une réponse et en casser une autre (mesuré : presse brûlante corrigée, pompe P4 cassée après le sprint 3).
