# Étude de conception – HealthTri : tri des demandes administratives (données fictives)
Groupe : projet 6
Nom : Hassani /Elhamzaoui / Lafdaigui/ Erritouni  · Version : 2, mise à jour après réalisation · Date : 22/10/2026, mise à jour le 27/12/2026

## 1. Contexte et utilisateurs
- Organisation ou situation : le secrétariat d'une clinique de taille moyenne reçoit chaque jour des centaines de demandes de patients (rendez-vous, factures, certificats, rectification du dossier, réclamations), triées à la main.
- Utilisateur principal (un rôle précis) : le/la secrétaire médical(e) chargé(e) du tri de la boîte de réception.

## 2. Problème et décision
- Décision que l'utilisateur prend avec le système : à quel service envoyer chaque demande et avec quelle priorité (urgente / normale / basse).
- Fréquence : environ 300 demandes par jour, soit une décision par demande.
- Conséquence d'une erreur, et pour qui : une demande urgente classée en basse priorité retarde la prise en charge du patient. Une mauvaise orientation fait perdre du temps au personnel et agace le patient.

## 3. Approche par sous-problème
| Sous-problème | Approche (règles / ML / DL / LLM / RAG) | Pourquoi pas une approche plus simple |
|---|---|---|
| Catégorie de la demande (RDV, facture, certificat, réclamation…) | ML classique (TF-IDF + régression logistique) | Les règles par mots-clés échouent sur les formulations variées et les fautes. |
| Priorité (urgente / normale / basse) | Classifieur ML à 3 classes + règles d'alerte (mots-clés) + règle « soin imminent » | Une règle seule rate les cas implicites (0 % des urgences implicites détectées par les règles seules). On garde la règle comme filet de sécurité : si elle se déclenche, la demande est urgente, et jamais « basse » si un soin est prévu dans les prochains jours. |
| Extraction des infos (date, n° de dossier, nom) | Règles / regex | Les formats sont réguliers, donc pas besoin de ML. |
| Brouillon de réponse | RAG + LLM sur la FAQ de la clinique : recherche par le sens, puis un LLM local **choisit** l'entrée qui répond (ou aucune) ; le texte de l'entrée est recopié | Les modèles de réponse fixes ne couvrent pas les cas particuliers. Laissé libre de rédiger, le LLM local inventait des informations (3 réponses fausses sur 5, dont un conseil médical) ; utilisé pour choisir, il fait passer les questions hors FAQ bien traitées de 5 à 10 sur 10 sans pouvoir inventer. |

**Écarts avec la première version, et pourquoi :** la « détection d'urgence » oui/non est devenue un classifieur de priorité à 3 classes, car le critère « aucune urgente classée basse » porte sur 3 niveaux ; le LLM ne rédige pas la réponse, il choisit le passage à recopier, car les essais de rédaction libre produisaient des informations inventées (mesures dans `PROJET_HealthTri/reports/RESULTATS_RAG.md`).

## 4. Données
| Jeu de données | Source et licence | Volume | Données personnelles ? |
|---|---|---|---|
| Demandes synthétiques (générées par script / LLM) | Générées par le groupe, libres d'usage | 2 000 demandes étiquetées | Non (noms et numéros inventés) |
| FAQ et procédures de la clinique (fictives) | Rédigées par le groupe (avec l'aide de Claude) | 87 entrées, ~5 000 mots, un fichier par catégorie | Non |
| Messages réalistes pour régler et tester la recherche dans la FAQ | Rédigés par le groupe (avec l'aide de Claude) | 108 (50 réglage, 58 test) | Non |
| Jeu de test annoté | Écrit et annoté par Claude (le groupe n'a pas pu l'écrire) ; 50 demandes à ré-annoter par un membre du groupe pour mesurer l'accord | 300 demandes | Non |

## 5. Métriques, baseline et critères d'acceptation
- Baseline et son résultat : tri par mots-clés. Sur la validation synthétique : F1 macro catégorie 56,7 %, rappel « urgent » 56,5 %. Sur le jeu de test de 300 demandes (écrites par Claude, mesuré une fois) : F1 macro catégorie 67,1 %, rappel « urgent » 42,2 % (HealthTri : 90,6 % et 98,4 %, 0 urgente classée « basse »).
- Métrique principale et pourquoi : le rappel sur la classe « urgent », car manquer une urgence est l'erreur la plus grave. On suit aussi le F1 macro pour les catégories.
- Critères d'acceptation : rappel « urgent » ≥ 95 % et F1 macro ≥ 85 % sur le jeu de test de 300 demandes. Aucune demande urgente ne doit être classée « basse priorité ».

## 6. Architecture prévue (après la séance 5)
Demande (formulaire/mail fictif) → prétraitement → extraction (regex : date, n° de dossier, nom) → classifieur de catégorie + classifieur de priorité avec règles d'alerte → file de tâches triée (urgentes d'abord) → interface secrétaire (validation humaine) → journal des décisions (SQLite). À l'ouverture d'une demande, le module RAG/LLM produit un brouillon de réponse (recherche dans la FAQ, vérification par le LLM, texte de la FAQ recopié) que la secrétaire modifie et valide avant envoi. Une confiance faible envoie la demande en tri manuel : pas de brouillon avant relecture.

## 7. Choix technologiques (après la séance 5)
| Besoin | Outil | Justification |
|---|---|---|
| Classification | Python + scikit-learn | Simple, rapide, explicable. |
| Brouillons de réponse | Ollama, modèles locaux (`qwen3-embedding:0.6b` pour la recherche, `qwen3:8b` pour la vérification) + index numpy | Aucun message ne sort de la machine. 87 vecteurs tiennent dans un simple tableau : une base vectorielle (Chroma) n'apporte rien à cette taille. |
| Interface | Streamlit | Prototype rapide pour la démo. |
| Stockage et suivi | SQLite + Git | Suffisant pour un prototype. |

## 8. Risques, éthique, confidentialité
1. Les données contiennent-elles des données personnelles ? Lesquelles ? Non dans le prototype : tout est fictif. En production, il y aurait noms, coordonnées et informations de santé, soit des données sensibles au sens du RGPD. Il faudrait les anonymiser ou les pseudonymiser avant tout traitement.
2. D'où viennent les données et a-t-on le droit de les utiliser ? Elles sont générées par le groupe, sans restriction.
3. Quels biais possibles ? Le jeu synthétique peut sous-représenter certaines formulations, des fautes ou d'autres langues. On les teste explicitement.
4. Qui est affecté par une erreur ? Les patients (retard de prise en charge) et le personnel. La validation humaine reste obligatoire.
5. Le système décide-t-il seul ? Non, il propose et la secrétaire valide. Aucune décision médicale n'est automatisée.
6. Les décisions sont-elles explicables ? Oui, grâce aux mots les plus influents du modèle et aux règles d'urgence affichées.
7. Où sont envoyées les données (API externes) ? Nulle part : tous les modèles (classification, recherche, LLM) tournent sur la machine, et numéros de dossier, téléphones et e-mails sont masqués avant l'appel au LLM. En production, l'hébergement de la machine devrait rester conforme (HDS).
8. Que faire en cas de panne ou de doute du modèle ? Une confiance faible renvoie la demande en tri manuel, et le tri manuel reste toujours possible.

## 9. Limites et hors périmètre
- Données fictives uniquement : aucune garantie de performance sur des demandes réelles.
- Pas de triage médical ni de diagnostic : le système traite des demandes administratives seulement.
- Pas d'intégration avec un vrai dossier patient ni de mise en production.
- Français uniquement.
- Les modèles sont entraînés sur des données synthétiques : sur des messages réalistes, l'exactitude de la catégorie est plus basse (60 % contre 81,5 % sur la validation synthétique) ; le tri manuel compense.
