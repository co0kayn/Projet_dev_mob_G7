# Résultats – Partie 3 (RAG et brouillons de réponse)

> ⚠️ La FAQ, les questions d'évaluation et la lecture des brouillons ont été faites avec Claude, pas par des patients
> ni par le groupe. Les chiffres montrent que la méthode fonctionne ; le groupe doit les confirmer avec ses propres
> questions (voir [docs/NOTES_SUITE.md](../docs/NOTES_SUITE.md), § 4).

## 1. Ce qui a été construit

Demande → classifieur (Partie 2) → recherche dans la FAQ → brouillon → **validation par la secrétaire**.

| Élément | Choix |
|---|---|
| FAQ fictive | 87 entrées, ~5 000 mots, un fichier par catégorie (`data/faq/`) |
| Passage | Une entrée entière : elle répond à une seule question, pas besoin de la découper |
| Recherche | Par le sens : `qwen3-embedding:0.6b` avec Ollama, sur la machine |
| Réponse | Texte de la FAQ **recopié mot pour mot** |
| LLM (`qwen2.5:1.5b`) | **Désactivé par défaut** ; en option, reformule la question du patient en une phrase (§ 3) |
| Sécurité | Message fixe « appelez le 15 » si la demande est urgente. Si des symptômes sont évoqués : alerte à la secrétaire, et **pas de texte de la FAQ** dans le brouillon |
| Tri manuel | Pas de brouillon tant que la secrétaire n'a pas relu la demande |
| Panne d'Ollama | Accusé de réception, et passages trouvés par mots communs proposés à la secrétaire |

## 2. Recherche dans la FAQ

108 messages ont été écrits exprès, avec d'autres mots que ceux de la FAQ : 50 pour régler, 58 pour tester.
Le jeu de test n'a servi qu'à mesurer la recherche, jamais à la régler.

| Jeu de test (48 questions dont la réponse est dans la FAQ) | Bonne entrée en 1er | Bonne entrée dans les 3 premières |
|---|---|---|
| Mots communs (TF-IDF), sans catégorie | 33 % | 44 % |
| Mots communs (TF-IDF), avec catégorie | 44 % | 67 % |
| Par le sens, sans catégorie | 85 % | 98 % |
| **Par le sens, avec catégorie** | **90 %** | **100 %** |

- La catégorie donne un **bonus** au classement, elle ne filtre pas. Sur les questions de réglage, un filtre strict avec
  la catégorie prédite par le classifieur faisait tomber la bonne entrée en 1er de 75 % à 42 %.
- Catégorie utilisée pour la mesure : celle du classifieur s'il est confiant, sinon la vraie (la secrétaire l'a corrigée).
- Avec le seuil, **42 brouillons sur 48** contiennent la bonne réponse, 4 une mauvaise entrée, 2 un accusé de réception.
- **Questions hors FAQ : 6 sur 10** reçoivent bien un simple accusé de réception. Les 4 autres reçoivent une entrée
  sans rapport : le score ne sépare pas bien les deux cas (même constat qu'au TP9). C'est la principale faiblesse.

## 3. Pourquoi le LLM n'écrit pas la réponse

Essais avec `qwen2.5:1.5b`, le modèle qui tient dans la mémoire du PC de test :

| Ce qu'on demande au LLM | Textes lus | Résultat |
|---|---|---|
| Rédiger la réponse avec 3 passages | 5 (réglage) | **3 faux** : passages mélangés, conseil médical inventé (« vous pouvez le boire quelques heures avant », pour un café avant une échographie) |
| Rédiger la réponse avec le meilleur passage | 7 (réglage) | **5 faux**, par exemple « Nous ne recevons pas de dons » |
| Recopier le passage en l'adaptant | 36 (réglage) | 21 copies exactes, 8 adaptations (dont 1 sans la phrase utile), 7 refus dont **4 à tort**, ~8 s : pas mieux que recopier sans LLM |
| Résumer la demande en une phrase, avec contrôles | 13 (test) | **4 faux** (« annuler votre entretien d'embauche » au lieu du rendez-vous) |
| Reformuler une question directe, avec contrôles plus stricts | 17 (test) | **5 déformées**, 12 justes, ~2 s |

La dernière règle a été ajoutée après la lecture des 22 premiers brouillons de test. Sur les 36 suivants, jamais lus avant :
7 phrases justes sur 9.

**Conclusion** : la partie « recherche » du RAG est fiable, la partie « génération » ne l'est pas avec un modèle aussi petit.
Les délais, numéros et démarches viennent donc toujours de la FAQ, sans passer par le LLM. L'option
(`utiliser_llm=True`, ou `--avec-llm`) reste disponible pour un modèle plus grand. `llama3.2:3b` n'a pas pu être essayé :
il restait moins de 3 Go de mémoire libre.

Contrôles appliqués à la phrase du LLM : question indirecte (« Vous demandez si… »), aucun nombre ni mot absent du message,
pas d'inversion entre patient et clinique, pas de caractère inattendu. Au moindre problème, la phrase est retirée.
Numéros de dossier, téléphones et e-mails sont masqués avant l'appel.

## 4. À savoir pour la Partie 2

Ces messages permettent aussi de voir le classifieur sur des demandes qui ne viennent pas du générateur :

| 88 messages dont la réponse est dans la FAQ | |
|---|---|
| Exactitude de la catégorie | **55 %** (85 % sur la validation synthétique) |
| Envoyés en tri manuel | 73 % |
| Exactitude quand le classifieur est confiant | 88 % (21 sur 24) |

Le tri manuel joue bien son rôle, mais l'objectif de 85 % de F1 risque de ne pas être atteint sur le jeu de test humain.
Piste : ajouter au générateur des formulations plus variées, **avant** d'ouvrir le jeu de test.

## 5. Réglages

Choisis sur les 50 questions de réglage (`healthtri/rag.py`) :

| Paramètre | Valeur | Raison |
|---|---|---|
| `seuil` (par le sens) | 0,45 | Garde 95 % des questions dont la réponse est dans la FAQ |
| `bonus` de catégorie | 0,08 | Milieu de la plage (0,06 à 0,10) qui donne le meilleur classement |
| Consigne devant la question | en anglais | Format conseillé pour ce modèle : bonne entrée en 1er de 68 % à 75 % |

## 6. Limites

- Peu de questions : 48 dans la FAQ et 10 hors FAQ. Un écart de quelques points n'est pas significatif.
- FAQ et questions ont le même auteur, ce qui rend les résultats optimistes.
- **Aucune des 108 questions n'évoque de symptômes.** Ce cas a été essayé à part, sur 8 messages : le brouillon ajoutait
  après « appelez le 15 » un texte sans rapport (« Je saigne beaucoup » → déplacer un rendez-vous sans frais). C'est corrigé
  et testé, mais il faut l'évaluer sur plus de messages.
- Une seule entrée est recopiée : si le patient pose deux questions, la secrétaire doit compléter.
- Le message « appelez le 15 » dépend du classifieur et de ses règles d'alerte : une urgence qui leur échappe ne l'affiche
  pas. À l'inverse, il apparaît dans 17 brouillons de test sur 58, le plus souvent sans urgence de santé (par exemple une
  annulation pour un entretien d'embauche) : prudent, mais la secrétaire devra souvent le retirer.
