# Rapport – HealthTri : tri des demandes administratives (données fictives)

Projet 6 · Hassani / Elhamzaoui / Lafdaigui / Erritouni

> **Brouillon à compléter par le groupe.** Les cases 🔲 attendent le jeu de test humain (`scripts/evaluate.py`) ou
> l'accord entre annotateurs (`scripts/agreement.py`). Ne pas remplacer ces chiffres par ceux de la validation
> synthétique. Détails : [reports/RESULTATS.md](../reports/RESULTATS.md), [reports/RESULTATS_RAG.md](../reports/RESULTATS_RAG.md).

## 1. Problème et utilisateur

La secrétaire d'une clinique trie ~300 demandes de patients par jour (rendez-vous, factures, certificats, rectification
du dossier, réclamations). HealthTri propose pour chaque demande une **catégorie**, une **priorité** (urgente /
normale / basse) et un **brouillon de réponse** ; la secrétaire valide ou corrige. L'erreur la plus grave est une
demande urgente classée « basse » : elle retarde la prise en charge du patient.

## 2. Architecture

```
demande → prétraitement → extraction (regex) → catégorie + priorité (ML + règles d'alerte)
        → file d'attente triée (urgentes d'abord) → interface secrétaire → journal SQLite
                                     └─ à l'ouverture : recherche FAQ → vérification LLM → brouillon recopié de la FAQ
```

| Sous-problème | Approche | Pourquoi |
|---|---|---|
| Catégorie | TF-IDF (mots + caractères) + régression logistique | Les mots-clés échouent sur les formulations variées (baseline : 56,7 % de F1) |
| Priorité | Régression logistique à 3 classes + règles d'alerte + règle « soin imminent » | Les règles seules ratent toutes les urgences implicites ; le ML les rattrape |
| Extraction | Expressions régulières | Formats réguliers (HT-123456, 12/11, signature) |
| Brouillon | RAG : recherche par le sens, un LLM local choisit l'entrée, texte recopié | Laissé libre de rédiger, le LLM inventait ; en choisissant, il ne peut pas |
| Interface / stockage | Streamlit + SQLite | Prototype rapide ; journal des décisions pour l'audit et le ré-entraînement |

Tout tourne sur la machine (scikit-learn, Ollama) : aucun message ne part vers une API externe.

## 3. Données

| Jeu | Source | Volume |
|---|---|---|
| Demandes synthétiques | Générateur compositionnel (phrase cœur + indice de priorité + habillage + fautes / style SMS) | 2 000 (1 600 entraînement, 400 validation sur des phrases jamais vues) |
| FAQ fictive | Rédigée par le groupe avec l'aide de Claude, relue par Claude (3 corrections) 🔲 *et par le groupe* | 87 entrées, ~5 000 mots |
| Messages réalistes (Partie 3) | Rédigés avec l'aide de Claude | 108 (50 réglage, 58 test) |
| **Jeu de test humain** | 75 demandes écrites à la main par chaque membre | 🔲 300 (dont 🔲 urgentes, 🔲 implicites) |
| Démonstration | Messages fictifs | 14 |

**Accord entre annotateurs** (50 demandes ré-annotées par membre) : catégorie 🔲 % (kappa 🔲), priorité 🔲 %
(kappa 🔲). 🔲 *Guide modifié après discussion des désaccords : oui / non, quoi.*

## 4. Résultats

### 4.1 Jeu de test humain (chiffres définitifs)

| Métrique | Baseline mots-clés | HealthTri | Objectif | |
|---|---|---|---|---|
| F1 macro catégorie | 🔲 | 🔲 | ≥ 85 % | 🔲 |
| Rappel « urgente » | 🔲 | 🔲 | ≥ 95 % | 🔲 |
| Urgente classée « basse » | 🔲 | 🔲 | 0 | 🔲 |
| Envoyées en tri manuel | – | 🔲 | – | |

🔲 *Par style (propre / fautes / SMS) et par auteur : copier le tableau de `scripts/evaluate.py`.*
🔲 *Analyse des erreurs (`reports/predictions_test.csv`) : chaque urgence ratée, les confusions fréquentes.*

### 4.2 Mesures intermédiaires

| | Baseline | HealthTri |
|---|---|---|
| F1 macro catégorie – validation synthétique (400) | 56,7 % | 81,7 % |
| Rappel « urgente » – validation (92 urgences) | 56,5 % | 100 % |
| Urgente classée « basse » – validation | 0 | 0 |
| Exactitude catégorie – 58 messages réalistes de test | – | 60 % (82 % quand le système est confiant) |

- **Approche hybride** : rappel urgent 56,5 % avec les règles seules, 95,7 % avec le ML seul, 100 % combinés ;
  urgences implicites : 0 % / 95 % / 100 %.
- **Coût du rappel élevé** : 46 % des « urgente » prédites sont de fausses alertes ; 50 % des demandes synthétiques
  partent en tri manuel (seuil de confiance 0,70, réglé pour ~94 % d'exactitude sur les demandes traitées
  automatiquement ; 69 % avec l'ancien seuil 0,85).
- **Écart synthétique / réel** : 81,5 % d'exactitude sur la validation contre 60 % sur des messages réalistes.
  L'analyse des erreurs (questions de réglage) a montré des certificats jamais reconnus (« un papier du médecin ») et
  des urgences déclenchées par « hier soir », « ce matin » ; la v3 du générateur a fait passer les messages de test de
  54 % à 60 %. 🔲 *Commenter le résultat du jeu de test au regard de cet écart.*

### 4.3 Brouillons de réponse

| 58 messages de test | Recopier la 1re entrée trouvée | Vérification par le LLM (`qwen3:8b`) |
|---|---|---|
| Bonne entrée recopiée (48 dans la FAQ) | 43 | **44** |
| Accusé de réception pour une question hors FAQ (10) | 5 | **10** |

- Recherche par le sens : bonne entrée en 1er pour 92 % des questions (TF-IDF : 42 %), dans les 3 premières pour 100 %.
- Essais de rédaction libre par un LLM local : 3 réponses fausses sur 5, dont un conseil médical inventé → le LLM choisit,
  il ne rédige pas.
- Symptômes : alerte « orienter vers le 15 » et aucun texte administratif ; question sur un traitement : renvoyée au médecin.
- Relecture des 58 brouillons (notée par Claude, 🔲 *échantillon à vérifier par le groupe*) : 93 % justes, 100 % fidèles
  à la FAQ, **71 % utilisables tels quels**. 12 brouillons justes sont inutilisables uniquement à cause du message
  « appelez le 15 » ajouté sur une fausse alerte urgente : le point faible est la précision « urgente » du classifieur.

### 4.4 Extraction (validation synthétique)

| Champ | Rappel | Précision |
|---|---|---|
| N° de dossier | 96,6 % | 100 % |
| Date écrite en clair | 92,6 % | 100 % |
| Nom (signature, « de la part de… ») | 75,6 % (100 % sur les messages propres, 0 % en style SMS) | 91,4 % |

Les noms écrits tout en minuscules (style SMS) ne sont pas trouvés : la secrétaire complète.

## 5. Interface et validation humaine

File d'attente triée (urgentes d'abord, puis les plus anciennes), bandeau d'alerte santé, proposition et explication
(mots les plus influents, règles déclenchées), champs extraits, brouillon modifiable, passages de FAQ consultables.
La secrétaire valide, corrige catégorie / priorité ou remet en tri manuel ; son nom est obligatoire. Chaque décision est
journalisée (proposition, décision finale, qui, quand) : taux de correction mesurable, corrections réutilisables pour
ré-entraîner. Une demande en tri manuel n'a pas de brouillon avant relecture. Rien n'est envoyé automatiquement.

## 6. Risques, éthique, confidentialité

1. **Données personnelles** : aucune dans le prototype (tout est fictif). En production : noms, coordonnées, santé
   (données sensibles, RGPD) → pseudonymisation ; les identifiants sont déjà masqués avant l'appel au LLM.
2. **Origine des données** : générées par le groupe, sans restriction.
3. **Biais** : générateur écrit par une seule source ; testé par style et longueur (pas d'écart marqué sur la
   validation, rappel urgent 100 % dans chaque sous-groupe) ; écart important avec les messages réalistes (§ 4.2).
   Français uniquement.
4. **Personnes affectées** : patients (retard) et personnel (temps perdu) → validation humaine obligatoire.
5. **Décision automatique** : non ; aucune décision médicale, pas de triage médical. Les symptômes déclenchent une
   alerte et une orientation vers le 15, jamais un conseil.
6. **Explicabilité** : mots influents, règles déclenchées, passage de FAQ source affichés.
7. **Données envoyées à l'extérieur** : aucune, tous les modèles tournent en local (Ollama).
8. **Panne ou doute** : confiance faible → tri manuel ; classification en panne → tri manuel ; LLM ou Ollama
   indisponible → brouillon dégradé signalé ; le tri manuel reste toujours possible.

## 7. Limites et suite

- Entraînement sur données synthétiques : performance plus basse sur des messages réels (60 % sur des messages réalistes).
- Fausses alertes nombreuses (choix assumé) et tri manuel élevé : à régler avec les secrétaires.
- Un seul message traité par brouillon et au plus deux demandes ; noms en style SMS non extraits.
- Vérification des brouillons dépendante d'un modèle de ~5 Go.
- Suite : ré-entraîner avec les corrections du journal (vraies formulations), ajouter des langues, évaluer avec de vraies
  secrétaires.
