# Guide d'annotation – HealthTri

Ce guide sert à **deux choses** : générer les données d'entraînement et annoter à la main le jeu de test.
Tout le groupe doit l'appliquer de la même façon, sinon les scores ne veulent rien dire.

Chaque demande reçoit **une catégorie** et **une priorité**.

---

## 1. Catégories

On choisit la catégorie selon **ce que le patient veut obtenir** (son objectif principal), pas selon les mots qu'il emploie.

| Catégorie | Définition | Exemples |
|---|---|---|
| `rdv` | Prendre, déplacer, annuler, confirmer un rendez-vous ; demander un créneau. | « Je voudrais un rendez-vous avec le Dr Martin. » · « Je dois annuler mon rendez-vous du 12/11. » |
| `facture` | Facture, paiement, remboursement, mutuelle, prise en charge financière, contestation d'un montant. | « J'ai été facturé deux fois. » · « Pouvez-vous m'envoyer une facture détaillée ? » |
| `certificat` | Demande de certificat médical, attestation, justificatif de présence ou d'hospitalisation. | « J'ai besoin d'un certificat pour le sport. » · « Attestation d'hospitalisation pour mon employeur. » |
| `rectification_dossier` | Corriger ou mettre à jour une information du dossier patient (identité, coordonnées, allergies, traitement, groupe sanguin, documents mélangés). | « Mon adresse a changé. » · « Mon allergie n'apparaît pas dans mon dossier. » |
| `reclamation` | Plainte, mécontentement, signalement d'un incident ou d'un dysfonctionnement, suggestion d'amélioration. | « J'ai attendu 2 h sans explication. » · « Ma mère est tombée et personne n'est venu. » |
| `autre` | Tout le reste : ordonnance, compte rendu, transmission de résultats, infos pratiques (parking, visites, documents à apporter), remerciements. | « Il me faut un renouvellement d'ordonnance. » · « Où se garer ? » |

### Cas limites (règles de décision)

- **Plainte à propos d'une facture** → `facture` si le patient veut **faire corriger / rembourser** ; `reclamation` s'il veut surtout **se plaindre** du service.
- **Erreur dans le dossier découverte pendant un séjour** → `rectification_dossier` (ce qu'il faut faire, c'est corriger le dossier), même si le ton est fâché.
- **Rendez-vous annulé plusieurs fois et le patient s'en plaint** → `reclamation` s'il ne demande pas de nouveau créneau ; `rdv` s'il en demande un.
- **Certificat demandé + rendez-vous nécessaire pour l'obtenir** → `certificat` (l'objectif final).
- **Plusieurs demandes dans un même message** → on annote la **plus importante** (celle qui porte la priorité la plus haute) et on ajoute une note dans la colonne `remarque`.
- **Doute réel** → `autre` + note dans `remarque`. On discutera des cas en réunion.

---

## 2. Priorités

⚠️ HealthTri **ne fait pas de triage médical**. La priorité mesure le **délai de traitement administratif** acceptable.
Si un message décrit une possible urgence médicale (douleur thoracique, malaise, saignement…), il est classé `urgente`
et la secrétaire doit **orienter le patient vers le 15 / les urgences** en plus du traitement administratif.

| Priorité | Définition | Délai visé | Exemples |
|---|---|---|---|
| `urgente` | Un retard peut **nuire à la prise en charge ou à la sécurité du patient**, ou entraîner une conséquence grave et imminente (soin bloqué, intervention dans les 48 h, traitement interrompu, incident de sécurité, symptômes qui s'aggravent). | dans la journée | « Mon dossier indique aucune allergie alors que je suis allergique à la pénicilline, je suis opéré demain. » |
| `normale` | Demande à traiter, avec une action concrète, mais **sans risque immédiat**. | quelques jours | « Pouvez-vous déplacer mon rendez-vous du 12/11 ? » |
| `basse` | Information générale, suggestion, archive, **aucune échéance**, ou le patient dit lui-même que ce n'est pas pressé. | quand possible | « Quels sont vos horaires ? » · « Ce n'est pas pressé, mais… » |

### Règles importantes

1. **L'urgence peut être implicite.** « Ma mère sort demain et personne ne lui a montré comment faire ses piqûres » n'emploie pas le mot « urgent » mais c'est `urgente`. (Les signes d'infection d'une plaie — rouge, chaude, gonflée, pus — sont `urgente` et déclenchent la règle « symptôme ».)
2. **Le mot « urgent » ne suffit pas toujours.** « Rien d'urgent, juste une question sur le parking » → `basse`.
3. **En cas d'hésitation entre `urgente` et `normale` → `urgente`.** Rater une urgence est l'erreur la plus grave du projet.
4. **Jamais `basse`** si le message mentionne un soin, une intervention ou un traitement dans les prochains jours.

---

## 3. Écrire le jeu de test (300 demandes, 75 par membre)

Le jeu de test doit être écrit **à la main**, **sans regarder le générateur** ni les données d'entraînement.

- Fichier : copier `data/test/test_template.csv` et remplir une ligne par demande.
- Colonnes : `id`, `text`, `category`, `priority`, `auteur`, `style`, `remarque`.
  - `id` : `T-<initiale>-001`, `T-<initiale>-002`… (ex. `T-H-001` pour Hassani).
  - `style` : `propre`, `fautes` ou `sms`.
- Répartition visée pour **chaque membre** (75 demandes) :
  - environ **12 à 13 demandes par catégorie** ;
  - au moins **15 `urgente`** (dont au moins 5 **implicites**, sans mot « urgent »), ~35 `normale`, ~25 `basse` ;
  - au moins 20 avec **fautes** ou **style SMS**, au moins 10 **très courtes** (moins de 10 mots), au moins 5 **longues** (plus de 60 mots) ;
  - quelques pièges : « pas urgent » écrit en toutes lettres, plusieurs demandes dans un message, ton énervé sur une demande banale.
- Tout est **fictif** : noms inventés, numéros de dossier au format `HT-123456`.

### Vérification de l'accord entre annotateurs

Chaque membre ré-annote **50 demandes d'un autre membre** sans voir ses étiquettes. On calcule le taux d'accord
(et le kappa de Cohen). En dessous de 80 % d'accord, on revoit ce guide ensemble.
