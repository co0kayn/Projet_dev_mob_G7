# Résultats – Parties 1 et 2 (données, évaluation, entraînement)

> Ce qui reste à faire (jeu de test humain, accord entre annotateurs, évaluation finale) :
> voir [docs/NOTES_SUITE.md](../docs/NOTES_SUITE.md).

> ⚠️ Ces chiffres sont mesurés sur la **validation synthétique** (400 demandes construites avec des phrases
> **jamais vues** à l'entraînement). Ils ne remplacent pas le **jeu de test humain** de 300 demandes :
> c'est lui qui donnera les chiffres définitifs du rapport (`python scripts/evaluate.py`).

## 1. Données

| Élément | Valeur |
|---|---|
| Demandes générées | 2 000 (1 600 entraînement / 400 validation) |
| Phrases « cœur » distinctes | 246 (186 entraînement, 60 réservées à la validation) |
| Indices de priorité distincts | 44, communs à toutes les catégories |
| Catégories | 6, équilibrées (~333 chacune) |
| Priorités | urgente 24 % · normale 48 % · basse 28 % |
| Urgences implicites (sans mot d'alerte) | ~9 % des demandes |
| Styles | propre 48 % · fautes 32 % · SMS 20 % |

Chaque demande = phrase cœur (porte la catégorie) + indice de priorité éventuel + habillage
(salutation, contexte, n° de dossier fictif `HT-123456`, signature) + bruit (fautes de frappe, style SMS).
25 % de chaque liste de phrases est **réservée à la validation**, donc la validation mesure la capacité
à généraliser à de nouvelles formulations, pas à reconnaître des phrases déjà vues.

## 2. Résultats sur la validation (n = 400)

| Métrique | Baseline mots-clés | **HealthTri** | Objectif | |
|---|---|---|---|---|
| Exactitude catégorie | 74,5 % | **85,0 %** | – | |
| **F1 macro catégorie** | 74,6 % | **85,1 %** | ≥ 85 % | ✅ |
| **Rappel « urgente »** | 53,7 % | **98,8 %** (1 ratée / 82) | ≥ 95 % | ✅ |
| Précision « urgente » | 100 % | 54,7 % | – | |
| **Urgente classée « basse »** | 0 | **0** | 0 | ✅ |
| Exactitude priorité (3 classes) | 63,2 % | 67,8 % | – | |

**Critères d'acceptation : atteints sur la validation.**

### Rappel « urgente » selon l'approche

| Approche | Toutes les urgences | Urgences implicites (n = 37) |
|---|---|---|
| Règles seules (mots d'alerte) | 53,7 % | 0 % |
| ML seul | 95,1 % | 97,3 % |
| **Règles + ML + seuil réglé** | **98,8 %** | **97,3 %** |

→ C'est la justification de l'approche hybride de l'étude de conception : les règles seules ratent
presque la moitié des urgences (toutes les implicites et beaucoup de celles avec fautes) ; le ML les rattrape ;
la règle reste un filet de sécurité explicable.

### Par catégorie (F1)

certificat 100 % · rectification_dossier 96 % · facture 81 % · reclamation 79 % · rdv 79 % · autre 75 %.
`autre` est la plus faible : c'est une catégorie « fourre-tout », sans vocabulaire propre.

## 3. Tests de biais (validation)

| Sous-groupe | n | F1 macro catégorie | Rappel urgent | Urgente→basse |
|---|---|---|---|---|
| propre | 187 | 85,9 % | 100 % | 0 |
| fautes | 133 | 86,9 % | 96,0 % | 0 |
| **SMS** | 80 | **76,7 %** | 100 % | 0 |
| court (sans formule de politesse) | 68 | 95,2 % | 100 % | 0 |
| moyen | 252 | 83,1 % | 100 % | 0 |
| long | 80 | 82,9 % | 93,3 % | 0 |

**Point faible identifié : le style SMS** (F1 catégorie 77 % < 85 %). Les messages longs ont un rappel urgent
plus bas (93 %, 1 urgence ratée sur 15) : l'indice d'urgence est noyé dans le reste du message.

## 4. Réglages du modèle

| Paramètre | Valeur | Comment il est choisi |
|---|---|---|
| Représentation | TF-IDF mots (1-2) + caractères (2-5) | Les n-grammes de caractères résistent aux fautes |
| Modèle | Régression logistique, classes équilibrées | Simple, rapide, explicable |
| C catégorie / priorité | 30 / 1 | Validation croisée groupée par phrase |
| `seuil_urgent` | 0,29 | Plus haut seuil gardant un rappel urgent ≥ 97 % en hors-échantillon (marge sur 95 %) |
| `garde_basse` | 0,261 | 1er centile de P(urgente) des urgences non détectées par les règles |
| Règle « soin imminent » | — | Règle 4 du guide : jamais « basse » si soin / intervention dans les prochains jours |
| `seuil_confiance` | 0,80 | Exactitude catégorie ≥ 95 % sur les demandes non envoyées en tri manuel |

## 5. Ce que ça coûte (à discuter dans le rapport)

- **Fausses alertes** : 45 % des demandes marquées « urgente » ne le sont pas. C'est le prix d'un rappel de 98,8 %.
  Une fausse alerte coûte quelques minutes à la secrétaire ; une urgence ratée retarde un patient.
- **Tri manuel élevé** : avec `seuil_confiance = 0,80`, **51 %** des demandes partent en tri manuel.
  Avec un seuil de 0,60, ~52 % resteraient en automatique avec ~90 % d'exactitude catégorie (mesuré hors-échantillon
  sur l'entraînement). C'est un choix à faire en groupe : plus de tri manuel = plus sûr mais moins de temps gagné.
- **Normale / basse** se confondent souvent (exactitude priorité 68 %). Ce n'est pas un critère d'acceptation,
  mais c'est la piste d'amélioration la plus évidente.

## 6. Historique (utile pour le rapport)

1. **v1 du générateur** : 91 gabarits fixes, chacun répété ~22 fois. Sur des gabarits jamais vus,
   la catégorie tombait à 72,5 % d'exactitude, **sous la baseline** : le modèle apprenait les gabarits par cœur.
2. **v2, générateur compositionnel** (phrase cœur + indice de priorité indépendants) : F1 catégorie 74 %.
3. **v2 + vocabulaire enrichi** (24 phrases cœur par catégorie) : **85,1 %**.
4. Un cas « urgente → basse » restait (urgence noyée dans un long message avec fautes) ;
   corrigé en appliquant la règle 4 du guide d'annotation plutôt qu'en ajustant un seuil à la main.

**Leçon** : la diversité des données compte plus que le choix du modèle.

## 7. Limites

- Données **100 % synthétiques**, issues d'une seule source (le générateur) : les vraies demandes seront plus variées.
  Les scores sur le jeu de test humain seront probablement **plus bas**.
- Validation de 400 demandes mais seulement **60 phrases distinctes** : un écart de ± 3 points n'est pas significatif.
- Français uniquement ; aucune langue mélangée (darija, anglais…).
