# Résultats – Parties 1 et 2 (données, évaluation, entraînement)

> Ce qui reste à faire (accord entre annotateurs, relectures) : voir [docs/NOTES_SUITE.md](../docs/NOTES_SUITE.md).

> **Jeu de test (300 demandes, écrites par Claude, mesuré une seule fois le 27/12)** : F1 macro catégorie **90,6 %**
> (baseline 67,1 %), rappel « urgente » **98,4 %** (1 ratée / 64 ; baseline 42,2 %), **0** urgente classée « basse ».
> Critères d'acceptation atteints. Détails et analyse des erreurs : [docs/RAPPORT.md](../docs/RAPPORT.md) § 4.1 et
> `reports/evaluation_test.txt`. ⚠️ Ces chiffres sont **optimistes** : l'auteur du test est aussi celui du générateur.
> Les deux autres mesures ci-dessous restent utiles pour le relativiser :
> - la **validation synthétique** (400 demandes construites avec des phrases jamais vues à l'entraînement) ;
> - **108 messages réalistes** écrits pour la Partie 3 (`data/test/rag_questions.csv`), qui ne viennent pas du générateur.

*Version du 27/12/2026 – générateur v3 et modèle ré-entraîné (voir § 6).*

## 1. Données

| Élément | Valeur |
|---|---|
| Demandes générées | 2 000 (1 600 entraînement / 400 validation) |
| Phrases « cœur » distinctes | 344 (258 entraînement, 86 réservées à la validation) |
| Indices de priorité distincts | 49, communs à toutes les catégories |
| Catégories | 6, équilibrées (~333 chacune) |
| Priorités | urgente 23 % · normale 48 % · basse 29 % |
| Urgences implicites (sans mot d'alerte) | ~10 % des demandes |
| Styles | propre 50 % · fautes 30 % · SMS 20 % |

Chaque demande = phrase cœur (porte la catégorie) + indice de priorité éventuel + habillage
(salutation, contexte, n° de dossier fictif `HT-123456`, signature) + bruit (fautes de frappe, style SMS).
25 % de chaque liste de phrases est **réservée à la validation** : elle mesure la capacité à généraliser à de
nouvelles formulations, pas à reconnaître des phrases déjà vues.

## 2. Résultats

### Validation synthétique (n = 400)

| Métrique | Baseline mots-clés | **HealthTri** | Objectif | |
|---|---|---|---|---|
| Exactitude catégorie | 55,7 % | **81,5 %** | – | |
| **F1 macro catégorie** | 56,7 % | **81,7 %** | ≥ 85 % | ❌ |
| **Rappel « urgente »** | 56,5 % | **100 %** (0 ratée / 92) | ≥ 95 % | ✅ |
| Précision « urgente » | 100 % | 54,4 % | – | |
| **Urgente classée « basse »** | 0 | **0** | 0 | ✅ |
| Exactitude priorité (3 classes) | 67,7 % | 62,0 % | – | |

La validation v3 est **plus difficile** que celle de la v2 (85,1 %) : elle contient les nouvelles formulations du
quotidien (« un papier du médecin », « ma note », « la sécu »…), sans mot-clé de catégorie. Les deux chiffres ne se
comparent pas ; la mesure qui compte est celle sur des messages qui ne viennent pas du générateur :

### Messages réalistes (Partie 3, hors générateur)

| | Modèle v2 | **Modèle v3** |
|---|---|---|
| Exactitude catégorie – 58 questions de **test** (jamais regardées pendant le réglage) | 54 % | **60 %** |
| Exactitude catégorie – 50 questions de réglage (utilisées pour repérer les faiblesses) | 54 % | 78 % |
| Envoyées en tri manuel (test) – seuil 0,85 → **0,70** | 83 % | 79 % → **62 %** |
| Exactitude quand le classifieur est confiant (test) – seuil 0,85 → **0,70** | 88 % | 92 % (11/12) → **82 % (18/22)** |
| Fausses « urgente » (réglage, aucune n'est une vraie urgence médicale) | 22 / 50 | 14 / 50 |

Seul le chiffre « test » est honnête (60 %) : le réglage a servi à repérer les faiblesses (certificats jamais reconnus,
mots de temps pris pour de l'urgence). Sur le jeu de test écrit par Claude, le F1 atteint 90,6 % (voir l'encadré
en haut) ; l'écart avec ces 60 % montre que ce test est optimiste. Le tri manuel joue son rôle (82 % d'exactitude quand le système est confiant, seuil 0,70 ; voir § 5).

### Rappel « urgente » selon l'approche (validation)

| Approche | Toutes les urgences | Urgences implicites (n = 40) |
|---|---|---|
| Règles seules (mots d'alerte) | 56,5 % | 0 % |
| ML seul | 95,7 % | 95,0 % |
| **Règles + ML + seuil réglé** | **100 %** | **100 %** |

→ Justification de l'approche hybride de l'étude de conception : les règles seules ratent presque la moitié des
urgences (toutes les implicites) ; le ML les rattrape ; la règle reste un filet de sécurité explicable.

### Par catégorie (F1, validation)

certificat 96 % · facture 85 % · rectification_dossier 83 % · reclamation 81 % · rdv 74 % · autre 72 %.
`autre` reste la plus faible : catégorie « fourre-tout », sans vocabulaire propre.

## 3. Tests de biais (validation)

| Sous-groupe | n | F1 macro catégorie | Rappel urgent | Urgente→basse |
|---|---|---|---|---|
| propre | 195 | 80,4 % | 100 % | 0 |
| fautes | 125 | 79,3 % | 100 % | 0 |
| SMS | 80 | 87,3 % | 100 % | 0 |
| court (sans formule de politesse) | 79 | 78,7 % | 100 % | 0 |
| moyen | 253 | 82,5 % | 100 % | 0 |
| long | 68 | 79,8 % | 100 % | 0 |

Plus d'écart marqué entre styles (le SMS, point faible de la v2 avec 77 %, est maintenant au niveau des autres).
Aucune urgence ratée dans aucun sous-groupe.

## 4. Réglages du modèle

| Paramètre | Valeur | Comment il est choisi |
|---|---|---|
| Représentation | TF-IDF mots (1-2) + caractères (2-5) | Les n-grammes de caractères résistent aux fautes |
| Modèle | Régression logistique, classes équilibrées | Simple, rapide, explicable |
| C catégorie / priorité | 30 / 1 | Validation croisée groupée par phrase |
| `seuil_urgent` | 0,26 | Plus haut seuil gardant un rappel urgent ≥ 97 % en hors-échantillon (marge sur 95 %) |
| `garde_basse` | 0,149 | 1er centile de P(urgente) des urgences non détectées par les règles |
| Règle « soin imminent » | — | Règle 4 du guide : jamais « basse » si soin / intervention dans les prochains jours |
| `seuil_confiance` | 0,70 | Exactitude catégorie ≥ 94 % (hors-échantillon) sur les demandes non envoyées en tri manuel (choix du 27/12, voir § 5) |

Règle d'alerte « symptôme » élargie en v3 : signes d'infection d'une plaie (rouge, chaude, gonflée, pus, qui suinte),
difficulté à respirer, perte de connaissance, vomissements.

## 5. Ce que ça coûte (à discuter dans le rapport)

- **Fausses alertes** : 46 % des demandes marquées « urgente » ne le sont pas (validation). C'est le prix d'un rappel
  de 100 %. Une fausse alerte coûte quelques minutes ; une urgence ratée retarde un patient. Elle se voit aussi dans
  les brouillons (« appelez le 15 » ajouté à une réponse sur une facture) : la secrétaire le retire.
- **Tri manuel** : avec l'ancien seuil (0,85), 69 % de la validation et 42 à 79 % des messages réalistes partaient en
  tri manuel. Le seuil a été abaissé à **0,70** (`CIBLE_PRECISION_CONFIANCE` = 0,94 dans `scripts/train.py`), choisi
  sur la validation et les 50 questions de réglage **avant** toute mesure sur le test :

  | Seuil | Tri manuel – validation | Exactitude des autres – validation | Tri manuel – réglage (50) | Exactitude des autres – réglage |
  |---|---|---|---|---|
  | 0,85 | 69 % | 99 % | 42 % | 93 % |
  | **0,70** | **50 %** | **97 %** | **30 %** | **94 %** |

  (validation : modèle entraîné sur les 1 600 demandes d'entraînement seulement ; réglage : modèle final.)
  Mesuré ensuite une seule fois sur les 58 questions de test : tri manuel 79 % → 62 %, exactitude quand le système est
  confiant 92 % → 82 %. Le seuil ne touche pas la priorité (rappel urgent inchangé), et la secrétaire valide toujours
  chaque demande : une catégorie fausse non envoyée en tri manuel lui coûte une correction, pas un patient oublié.
- **Normale / basse** se confondent souvent (exactitude priorité 62 %). Pas un critère d'acceptation, mais la piste
  d'amélioration la plus évidente.

## 6. Historique (utile pour le rapport)

1. **v1 du générateur** : 91 gabarits fixes. Sur des gabarits jamais vus, la catégorie tombait à 72,5 %,
   **sous la baseline** : le modèle apprenait les gabarits par cœur.
2. **v2, générateur compositionnel** (phrase cœur + indice de priorité indépendants) puis vocabulaire enrichi :
   85,1 % de F1 sur la validation v2.
3. Un cas « urgente → basse » restait : corrigé en appliquant la règle 4 du guide plutôt qu'un seuil réglé à la main.
4. **Messages réalistes de la Partie 3** : seulement 54 % d'exactitude. Analyse des erreurs (sur les 50 questions de
   réglage uniquement) : aucun certificat reconnu (les patients écrivent « un papier », « un justificatif »), et des
   urgences inventées dès qu'un message contient « hier soir », « ce matin »… (ces mots n'apparaissaient presque que
   dans des exemples urgents).
5. **v3** : 98 nouvelles phrases du quotidien, mots de temps dans des messages non urgents, signes d'infection passés
   en règle d'alerte, règle 4 appliquée aux étiquettes du générateur → 60 % sur les questions de test (+6 points),
   78 % sur celles de réglage.
   Essai rejeté : retirer les mots vides pour la priorité (le modèle donnait du poids à « et », « est ») a fait baisser
   le F1 priorité de 72 % à 67 % et augmenté les fausses alertes.

**Leçon** : la diversité des données compte plus que le choix du modèle, et un générateur écrit par une seule
personne reste loin des vrais messages.

## 7. Limites

- Données d'entraînement **100 % synthétiques**, issues d'une seule source : les vraies demandes sont plus variées
  (60 % d'exactitude sur des messages réalistes contre 81,5 % sur la validation).
- Validation de 400 demandes mais seulement **86 phrases distinctes** ; 58 questions de test réalistes :
  un écart de quelques points n'est pas significatif.
- Français uniquement ; aucune langue mélangée (darija, anglais…).
