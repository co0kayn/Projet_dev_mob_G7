"""Génère le jeu de données synthétique HealthTri (2 000 demandes étiquetées) – version 2, compositionnelle.

Usage :  python scripts/generate_data.py [--n 2000] [--seed 42]
Sortie : data/processed/synthetic.csv

Une demande = phrase « cœur » (porte la catégorie) + éventuel « indice de priorité » + habillage
(ouverture, contexte, n° de dossier, signature) + bruit (fautes, style SMS).

Les indices de priorité sont communs à toutes les catégories : le modèle apprend ainsi l'urgence
indépendamment du sujet. 25 % de chaque liste de phrases est réservée à la validation
(colonne `split`) : la validation ne contient que des formulations jamais vues à l'entraînement.

v1 (91 gabarits fixes) généralisait mal : F1 macro ~48 % en validation croisée groupée.
v3 : formulations du quotidien (« papier du médecin », « note », « sécu »…), mots de temps (hier, ce soir…)
hors urgence, signes d'infection passés en règle d'alerte, règle 4 appliquée aux étiquettes.
"""
import argparse
import random
import re
import sys
import unicodedata
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from healthtri.rules import soin_imminent, urgency_rules  # noqa: E402
from healthtri.schema import CATEGORIES  # noqa: E402

# ---------------------------------------------------------------------------
# Phrases « cœur » par catégorie
#   neutre    : priorité donnée par l'indice ajouté (aucun indice -> normale)
#   info      : question d'information -> basse
#   urg_exp   : urgente, avec mot d'alerte
#   urg_imp   : urgente, SANS mot d'alerte (urgence implicite)
# ---------------------------------------------------------------------------
COEURS = {
    "rdv": {
        "neutre": [
            "Je souhaiterais prendre rendez-vous avec {medecin} pour une consultation de suivi.",
            "Est-il possible de décaler mon rendez-vous du {date} ? Je ne serai pas disponible.",
            "Je voudrais un rendez-vous en {service} pour faire le point sur mes résultats.",
            "Pouvez-vous me proposer un créneau pour {examen} ? Mon médecin traitant me l'a prescrit.",
            "Je dois annuler mon rendez-vous du {date}, merci de me proposer une nouvelle date.",
            "Mon fils doit voir un spécialiste en {service}, quelles sont vos disponibilités ?",
            "Je n'ai pas reçu de confirmation pour mon rendez-vous du {date}, est-il bien enregistré ?",
            "J'aimerais avancer mon rendez-vous avec {medecin} si une place se libère.",
            "Je voudrais réserver une consultation avec un chirurgien pour mon genou.",
            "Pourriez-vous me donner une date pour {examen} ?",
            "Ma mère a besoin d'un rendez-vous de contrôle en {service}.",
            "Le créneau du {date} ne me convient plus, pouvez-vous en trouver un autre ?",
            "Je cherche à revoir {medecin} pour mon suivi.",
            "Est-ce qu'il reste de la place pour une consultation le {date} ?",
            "Je souhaite fixer une première consultation en {service}.",
            "Pouvez-vous reprogrammer ma séance de kiné qui a été annulée ?",
            "Je voudrais savoir s'il est possible de voir {medecin} avant la fin du mois.",
            "Mon rendez-vous en {service} a été annulé, pouvez-vous m'en redonner un ?",
            "Je souhaite confirmer ma présence au rendez-vous du {date}.",
            "Ma fille doit faire {examen}, quand pouvez-vous la prendre ?",
            "Je ne pourrai pas venir à ma consultation de mardi, pouvez-vous la déplacer ?",
            "Pourrais-je avoir un créneau en fin de journée avec {medecin} ?",
            "Je voudrais prendre rendez-vous pour ma visite pré-opératoire avec l'anesthésiste.",
            "Le service de {service} m'a demandé de vous contacter pour fixer une date de consultation.",
            "Je voudrais voir un cardiologue, est-ce possible chez vous ?",
            "On m'a dit de revenir dans trois mois, comment je réserve ?",
            "Le docteur peut-il me recevoir en visio plutôt que sur place ?",
            "Ma convocation ne précise pas l'heure, à quelle heure dois-je venir ?",
            "J'ai un empêchement le {date}, il faudrait trouver une autre date.",
            "Je suis sur liste d'attente, y a-t-il eu un désistement ?",
            "Mon généraliste m'envoie chez un dermatologue, qui dois-je appeler ?",
            "Je ne pourrai pas être là comme prévu, on peut décaler ?",
            "Peut-on regrouper mes deux examens le même jour ?",
            "J'ai raté mon créneau d'hier, pouvez-vous m'en redonner un ?",
            "Ma mère voudrait revoir le même spécialiste que l'an dernier.",
            "Je dois rencontrer l'anesthésiste avant mon opération de juin, comment fait-on ?",
        ],
        "info": [
            "Quels sont les horaires de consultation du service de {service} ?",
            "Est-ce que je pourrai prendre mes prochains rendez-vous en ligne ?",
            "Je voudrais savoir si {medecin} consulte aussi le samedi.",
            "Pouvez-vous m'envoyer la liste des spécialistes qui consultent à la clinique ?",
            "Combien de temps à l'avance faut-il réserver une consultation en {service} ?",
            "Pour mon bilan de l'année prochaine, je vous recontacterai pour fixer une date.",
            "Faut-il une ordonnance pour prendre rendez-vous en {service} ?",
            "Combien de temps dure en général une consultation avec {medecin} ?",
            "Est-ce qu'on peut prendre rendez-vous par téléphone le week-end ?",
            "Les consultations en visio existent-elles chez vous ?",
            "Combien de temps à l'avance faut-il prévenir pour annuler ?",
            "Peut-on choisir son médecin à la clinique ?",
            "Y a-t-il des créneaux tard le soir pour les gens qui travaillent ?",
            "Les rendez-vous du samedi matin sont-ils possibles ?",
        ],
        "urg_exp": [
            "Mes douleurs se sont aggravées depuis hier, j'ai besoin d'un rendez-vous au plus vite avec {medecin}.",
            "J'ai une forte fièvre depuis mon opération du {date}, je dois être vu rapidement.",
            "Ma plaie saigne encore après l'intervention, pouvez-vous me recevoir immédiatement ?",
            "Mon père a fait un malaise ce matin, il doit voir son cardiologue en urgence.",
            "Je suis essoufflé et j'ai mal à la poitrine depuis ce matin, il me faut un rendez-vous.",
            "Ma cicatrice est rouge et chaude et elle a gonflé depuis deux jours, je crois que ça s'infecte, je voudrais voir le chirurgien avant ce week-end.",
        ],
        "urg_imp": [
            "Depuis sa sortie, mon fils ne mange plus rien et reste couché toute la journée, pouvez-vous le faire voir par {medecin} cette semaine ?",
            "Mon traitement se termine après-demain et je n'ai toujours pas de date pour le contrôle obligatoire.",
            "Mon contrôle post-opératoire a été annulé et je dois absolument être revu avant vendredi.",
            "Ma mère ne reconnaît plus personne depuis hier soir, il faudrait qu'elle voie son neurologue.",
        ],
    },
    "facture": {
        "neutre": [
            "J'ai reçu une facture de {montant} € pour ma consultation du {date}, je pensais que c'était pris en charge par ma mutuelle.",
            "Pouvez-vous m'envoyer une facture détaillée pour mon hospitalisation du {date} ?",
            "Je pense avoir été facturé deux fois pour le même examen, {montant} € apparaissent en double.",
            "Comment puis-je régler la facture de {montant} € ? Je n'arrive pas à payer en ligne.",
            "Ma mutuelle refuse le remboursement car il manque le code de l'acte sur la facture.",
            "Je souhaiterais payer ma facture de {montant} € en plusieurs fois.",
            "Je conteste le montant de {montant} € facturé pour {examen}, le devis indiquait moins.",
            "Je n'ai toujours pas été remboursé des {montant} € versés en trop.",
            "Pourquoi ma facture comporte-t-elle des dépassements d'honoraires ?",
            "Le paiement de {montant} € a été refusé par ma banque, comment le refaire ?",
            "Pouvez-vous envoyer la facture directement à ma mutuelle ?",
            "J'ai payé la facture du {date} mais je reçois encore des relances.",
            "Le tiers payant n'a pas été appliqué sur ma dernière facture.",
            "Il y a une erreur de montant sur la facture de {examen}.",
            "Je voudrais un devis pour {examen} avant de m'engager.",
            "La chambre individuelle m'a été facturée alors que je ne l'avais pas demandée.",
            "Je ne comprends pas la somme de {montant} € qui reste à ma charge.",
            "Mon remboursement de {montant} € n'apparaît toujours pas sur mon compte.",
            "Pourriez-vous m'envoyer une note d'honoraires pour ma mutuelle ?",
            "On me réclame {montant} € de forfait hospitalier, est-ce normal ?",
            "J'ai réglé deux fois la même consultation, pouvez-vous me rembourser ?",
            "Pouvez-vous refaire la facture au nom de mon mari ?",
            "Ma carte vitale n'a pas été prise en compte, tout le paiement est resté à ma charge.",
            "Je voudrais connaître le détail des frais de mon séjour du {date}.",
            "Je ne peux pas tout régler d'un coup, peut-on échelonner ?",
            "La même analyse est comptée deux fois sur ma note.",
            "La sécu ne m'a rien remboursé pour mon séjour, pourquoi ?",
            "Ma complémentaire santé n'accepte pas le document que vous m'avez donné.",
            "J'ai avancé tous les frais car j'avais oublié ma carte, comment récupérer l'argent ?",
            "Combien coûtera l'intervention de mon genou ? Je voudrais une estimation.",
            "J'ai reçu hier un rappel alors que j'ai déjà tout réglé.",
            "Le prélèvement d'hier soir ne correspond à rien sur mes factures.",
            "Pourquoi dois-je payer des frais par nuit en plus ?",
            "Le reste à charge me paraît énorme, pouvez-vous m'expliquer ?",
            "Je voudrais la note au nom de mon entreprise.",
            "Mon paiement par carte n'est pas passé hier sur le site.",
        ],
        "info": [
            "Acceptez-vous les paiements par chèque ?",
            "Pouvez-vous m'envoyer un duplicata de la facture de l'année dernière pour mes archives ?",
            "J'ai changé de mutuelle, je vous transmettrai ma nouvelle carte pour les prochaines factures.",
            "Je voudrais un récapitulatif de mes paiements de l'année pour ma déclaration.",
            "Quels sont les moyens de paiement acceptés à l'accueil ?",
            "Est-ce que vous pratiquez le tiers payant pour toutes les mutuelles ?",
            "Peut-on payer en ligne avec une carte étrangère ?",
            "Quel est le tarif d'une consultation en {service} ?",
            "Combien coûte une nuit en chambre seule ?",
            "Faut-il avancer les frais pour une consultation ?",
            "Envoyez-vous les factures par mail ?",
            "Peut-on payer en trois fois sans frais ?",
            "Les dépassements d'honoraires sont-ils affichés quelque part ?",
            "Pour information, je réglerai la facture le mois prochain comme convenu.",
        ],
        "urg_exp": [
            "J'ai reçu une mise en demeure pour une facture de {montant} € que j'ai déjà réglée, l'huissier passe demain.",
            "Ma prise en charge a été refusée et on me dit que mon opération de demain est annulée, c'est urgent.",
            "On m'a prélevé {montant} € par erreur et je ne peux plus payer mes médicaments, c'est urgent.",
            "Urgent : la facture bloque mon admission de ce soir alors qu'elle est payée.",
        ],
        "urg_imp": [
            "L'accueil refuse de m'admettre pour ma chimiothérapie de jeudi à cause d'une facture que j'ai pourtant réglée.",
            "Mon hospitalisation est prévue après-demain mais l'accord de prise en charge est bloqué par une erreur de facturation.",
            "Ma dialyse de demain matin risque d'être annulée tant que la facture de {montant} € n'est pas régularisée.",
            "Sans l'accord de la mutuelle d'ici ce soir, mon intervention de vendredi sera reportée.",
        ],
    },
    "certificat": {
        "neutre": [
            "Pourriez-vous me fournir un certificat médical pour la reprise du sport de mon fils ?",
            "J'ai besoin d'un certificat d'hospitalisation pour mon employeur concernant mon séjour du {date}.",
            "Mon assurance demande un certificat attestant de mon intervention du {date}.",
            "Je voudrais un certificat de présence pour la consultation du {date}.",
            "Pouvez-vous me délivrer une attestation de soins pour ma mutuelle ?",
            "Il me faudrait un certificat de non contre-indication pour le club de foot.",
            "Mon employeur exige une attestation pour mes absences du mois dernier.",
            "Pouvez-vous rédiger un certificat pour la piscine de ma fille ?",
            "J'ai besoin d'une attestation d'hospitalisation pour la CAF.",
            "Le certificat que j'ai reçu comporte une erreur de date, pouvez-vous en refaire un ?",
            "Je voudrais un certificat médical pour mon dossier de permis de conduire.",
            "Pourriez-vous m'envoyer l'attestation de mon séjour en {service} ?",
            "Mon fils a besoin d'un certificat pour justifier son absence à l'école.",
            "Est-il possible d'obtenir un certificat de reprise du travail ?",
            "L'assurance de mon prêt demande un certificat de mon médecin.",
            "J'aurais besoin d'un justificatif de rendez-vous pour mon employeur.",
            "Pouvez-vous me faire un certificat pour mon assurance voyage ?",
            "J'ai besoin d'un certificat médical pour la crèche de mon fils.",
            "Mon employeur me demande un certificat d'aptitude après mon opération.",
            "Pourriez-vous établir une attestation de suivi pour la sécurité sociale ?",
            "Il me faut un bulletin de situation pour mon employeur.",
            "Pouvez-vous m'envoyer un justificatif de mon passage aux consultations du {date} ?",
            "La fédération sportive réclame un certificat signé par {medecin}.",
            "J'ai perdu mon certificat de sortie, pouvez-vous m'en envoyer un duplicata ?",
            "Mon employeur me demande un justificatif pour les jours où j'étais hospitalisé.",
            "Il me faut un papier signé par le médecin pour que mon fils reprenne le basket.",
            "Pouvez-vous me faire un document prouvant que j'ai accompagné ma mère à sa consultation du {date} ?",
            "La CPAM me réclame une preuve de mon séjour du {date}.",
            "Mon école veut un justificatif d'absence pour la journée du {date}.",
            "La mutuelle demande un document signé par {medecin} pour clore mon dossier.",
            "Le questionnaire médical de mon assurance emprunteur doit être rempli par le chirurgien.",
            "Le club de natation exige un avis du médecin avant l'inscription de ma fille.",
            "La maison de retraite veut un bilan signé par le médecin pour le dossier d'entrée de mon père.",
            "Pouvez-vous me redonner le papier de sortie que j'ai égaré ?",
            "Le nom est mal orthographié sur le justificatif que j'ai reçu, pouvez-vous le refaire ?",
            "Mon patron veut une preuve écrite de la clinique pour mon absence d'hier.",
            "Il me faudrait un document pour l'administration avec mes dates d'hospitalisation.",
        ],
        "info": [
            "Est-ce que la clinique délivre des certificats pour le sport en début de saison ?",
            "Quel est le délai habituel pour obtenir un certificat médical ?",
            "J'aurais besoin un jour d'une copie de mon ancien certificat de vaccination.",
            "Les certificats sont-ils envoyés par courrier ou par mail ?",
            "Faut-il prendre rendez-vous pour obtenir un simple certificat ?",
            "Un certificat est-il payant à la clinique ?",
            "Les certificats peuvent-ils être signés électroniquement ?",
            "Un certificat datant de l'an dernier est-il encore valable pour le sport ?",
            "Faut-il fournir une pièce d'identité pour retirer un certificat ?",
            "Combien de temps faut-il pour obtenir un justificatif d'hospitalisation ?",
            "Un papier du médecin pour le sport, c'est remboursé ?",
            "Peut-on récupérer un justificatif de présence directement à l'accueil ?",
            "Le document pour l'employeur mentionne-t-il la maladie ?",
            "Faut-il revoir le médecin pour un simple papier de reprise ?",
        ],
        "urg_exp": [
            "J'ai besoin du certificat pour mon arrêt de travail avant demain matin sinon je perds mes indemnités, c'est urgent.",
            "Urgent, l'école exige un certificat médical aujourd'hui pour que ma fille parte en voyage demain.",
            "J'ai besoin en urgence du certificat d'hospitalisation, mon employeur menace de me licencier.",
            "C'est urgent : sans certificat ce soir, mon dossier de greffe sera refusé.",
        ],
        "urg_imp": [
            "Mon dossier d'invalidité doit être déposé avant ce soir minuit et il ne manque que le certificat de {medecin}.",
            "Le tribunal attend le certificat médical pour l'audience de jeudi matin.",
            "Le centre de rééducation ne m'accepte demain qu'avec le certificat de sortie, que je n'ai pas reçu.",
            "La maison de retraite refuse d'accueillir ma mère samedi sans le certificat du médecin.",
        ],
    },
    "rectification_dossier": {
        "neutre": [
            "Mon adresse a changé, pouvez-vous mettre à jour mon dossier ?",
            "Il y a une erreur dans l'orthographe de mon nom sur mon dossier, c'est bien {nom}.",
            "Ma date de naissance est incorrecte sur les documents reçus, pouvez-vous la corriger ?",
            "Mon numéro de téléphone n'est plus le bon, merci de modifier mon dossier.",
            "Je voudrais rectifier le nom de mon médecin traitant dans mon dossier patient.",
            "Mon numéro de sécurité sociale est mal enregistré dans votre système.",
            "Je me suis mariée, merci d'ajouter mon nom d'épouse à mon dossier.",
            "Ma mutuelle a changé, pouvez-vous mettre à jour mes informations administratives ?",
            "La personne à prévenir indiquée dans mon dossier n'est plus la bonne.",
            "Mon dossier mentionne un antécédent que je n'ai jamais eu, merci de le retirer.",
            "Il y a une erreur sur mon sexe dans le dossier administratif.",
            "Pouvez-vous supprimer l'ancienne adresse mail de mon dossier ?",
            "Mon dossier contient un compte rendu qui ne me concerne pas.",
            "Le prénom de mon fils est mal écrit dans son dossier, c'est {prenom}.",
            "Merci de corriger mon adresse postale, le courrier ne m'arrive pas.",
            "Je souhaite exercer mon droit de rectification sur les données de mon dossier.",
            "Mon nom de famille a été inversé avec mon prénom dans votre système.",
            "Mon ancienne adresse apparaît encore sur les courriers que je reçois de la clinique.",
            "Le numéro de portable enregistré est celui de mon ex-mari, merci de le changer.",
            "Merci d'indiquer ma fille comme personne de confiance à la place de mon frère.",
            "Votre fichier indique que je suis né en 1958, c'est en réalité 1985.",
            "Je ne suis plus sous tutelle, merci de mettre à jour mes informations.",
            "Mon médecin traitant a pris sa retraite, merci d'enregistrer le nouveau.",
            "Les informations de contact de mon dossier sont obsolètes.",
            "Nous avons déménagé, notre nouvelle adresse est 8 rue des Acacias.",
            "Je ne veux plus que mes parents soient prévenus, mettez mon conjoint à la place.",
            "Mon nom de naissance n'apparaît pas, seulement celui de mon mari.",
            "Sur mon bracelet, le prénom n'est pas le bon.",
            "Le portail affiche les résultats de quelqu'un d'autre dans mon espace.",
            "Il est écrit que je suis fumeur, c'est faux.",
            "Mon téléphone a changé hier, notez le nouveau numéro.",
            "Mes étiquettes portent une mauvaise date de naissance.",
            "Ma fille a changé de nom de famille, il faut le mettre à jour.",
            "Je ne suis plus marié, retirez le nom de mon ex-femme.",
            "Le nom de mon généraliste est faux sur les courriers.",
            "Hier soir on m'a appelée par un autre prénom, mes informations sont-elles justes ?",
        ],
        "info": [
            "Je voudrais savoir comment consulter mon dossier patient en ligne.",
            "J'ai une nouvelle adresse mail, vous pouvez la noter quand vous aurez le temps.",
            "Est-il possible d'ajouter mon deuxième prénom dans mon dossier ?",
            "Combien de temps conservez-vous les dossiers des patients ?",
            "Qui peut modifier les informations de mon dossier ?",
            "Pour information, mon numéro de portable changera le mois prochain.",
            "Sous quel délai les modifications de dossier sont-elles prises en compte ?",
            "Peut-on changer soi-même son adresse sur le portail patient ?",
            "Je déménagerai l'été prochain, je vous enverrai ma nouvelle adresse à ce moment-là.",
            "Comment vérifier les informations que vous avez sur moi ?",
            "Puis-je demander une copie de toutes mes données personnelles ?",
            "Qui dois-je contacter pour changer la personne à prévenir ?",
            "Faut-il une pièce d'identité pour changer d'adresse ?",
        ],
        "urg_exp": [
            "Mon dossier indique que je n'ai aucune allergie alors que je suis allergique à la pénicilline, et je suis opéré demain.",
            "Erreur grave dans mon dossier : le groupe sanguin indiqué n'est pas le mien, je suis hospitalisé cette semaine.",
            "Urgent, les résultats d'un autre patient ont été ajoutés à mon dossier et mon traitement a été modifié.",
            "Mon allergie à l'iode n'apparaît pas dans mon dossier et mon scanner est demain.",
        ],
        "urg_imp": [
            "Le traitement noté dans mon dossier n'est pas celui que je prends, et l'infirmière doit me l'administrer ce soir.",
            "Je suis enregistrée sous le dossier d'une autre patiente qui porte le même nom, et mon intervention est programmée jeudi.",
            "Le dosage d'insuline inscrit dans le dossier de mon père est faux et il sort demain avec cette ordonnance.",
            "Mon dossier dit que je suis diabétique alors que non, et on doit m'endormir après-demain.",
        ],
    },
    "reclamation": {
        "neutre": [
            "Je suis mécontent de l'accueil lors de ma venue du {date}, j'ai attendu plus de deux heures.",
            "Je souhaite déposer une réclamation : le personnel a été désagréable avec ma mère.",
            "Mes affaires personnelles ont été perdues pendant mon hospitalisation du {date}.",
            "Je me plains du bruit et de la propreté de la chambre lors de mon séjour.",
            "On m'a annulé trois rendez-vous de suite sans prévenir, je trouve ça inadmissible.",
            "Le médecin ne m'a donné aucune explication sur mon opération, je suis très déçu.",
            "Les repas servis pendant mon séjour étaient froids tous les jours.",
            "Personne ne répond au téléphone, c'est la quatrième fois que j'essaie.",
            "J'ai été mal reçu à l'accueil, la secrétaire m'a parlé sur un ton méprisant.",
            "Mes lunettes ont été cassées pendant le transfert entre deux services.",
            "Je trouve inacceptable d'avoir attendu une heure dans le couloir sur un brancard.",
            "Je n'ai jamais reçu de réponse à mon courrier du {date}, je suis très mécontente.",
            "Le parking m'a été facturé alors qu'on m'avait dit qu'il était gratuit pour les patients.",
            "Mon père a été réveillé toutes les heures la nuit sans raison, nous voulons des explications.",
            "Le personnel n'a pas respecté notre intimité pendant les soins, je souhaite me plaindre.",
            "Je veux signaler le comportement d'un brancardier envers ma femme.",
            "Je suis scandalisé par la façon dont mon père a été traité lors de son séjour.",
            "L'infirmière de nuit a été très brusque avec ma mère, ce n'est pas normal.",
            "On nous a fait attendre trois heures pour une simple prise de sang, c'est honteux.",
            "Je n'ai pas apprécié qu'on parle de mon état de santé devant d'autres patients.",
            "Ma chambre n'a pas été nettoyée pendant trois jours.",
            "Le chirurgien est arrivé avec quatre heures de retard sans s'excuser.",
            "Je souhaite porter réclamation contre le service des admissions.",
            "On a jeté mes affaires sans me demander mon avis lors de ma sortie.",
            "J'ai écrit à la direction il y a deux mois et toujours rien.",
            "Le téléphone de mon père a disparu de sa chambre.",
            "Deux heures debout dans la salle d'attente, personne ne nous a informés du retard.",
            "Un agent d'accueil m'a répondu de façon très sèche hier.",
            "On nous a renvoyés d'un service à l'autre toute la matinée.",
            "Le standard raccroche à chaque fois que j'appelle.",
            "Ma chambre était sale à mon arrivée hier.",
            "Les explications du chirurgien étaient incompréhensibles et personne n'a pris le temps.",
            "Mes rendez-vous sont déplacés sans arrêt, j'en ai assez.",
            "Je n'accepte pas la façon dont on a parlé à mon fils hier soir.",
        ],
        "info": [
            "Petite remarque : le parking est mal indiqué, ce serait bien d'ajouter des panneaux.",
            "Je voulais juste signaler que le distributeur de la salle d'attente ne marche plus.",
            "Suggestion : il serait pratique de recevoir les rappels de rendez-vous par SMS.",
            "La musique de l'attente téléphonique est un peu forte, pour votre information.",
            "Il manque des chaises dans la salle d'attente du rez-de-chaussée.",
            "Le site internet n'est pas très clair pour trouver les horaires.",
            "Les toilettes du deuxième étage ne ferment pas à clé, pour votre information.",
            "Ce serait bien d'avoir plus de places pour les vélos devant l'entrée.",
            "Je trouve que la signalétique des ascenseurs pourrait être améliorée.",
            "Les distributeurs du hall sont toujours vides, pour info.",
            "Ce serait bien d'avoir un point d'eau dans la salle d'attente.",
            "L'escalier de service est encombré, je le signale.",
        ],
        "urg_exp": [
            "Je veux signaler un incident grave : ma mère est tombée de son lit cette nuit et personne n'est venu.",
            "C'est urgent, mon père hospitalisé n'a pas reçu ses médicaments depuis hier soir.",
            "Plainte urgente : on a donné à mon enfant un médicament auquel il est allergique.",
            "Ma femme a de fortes douleurs depuis ce matin et personne dans le service ne vient la voir.",
        ],
        "urg_imp": [
            "Mon mari est hospitalisé chez vous et on ne l'a pas aidé à manger ni à boire depuis deux jours, il est très affaibli.",
            "Depuis son opération ma mère n'a vu aucun médecin et la sonnette de sa chambre ne fonctionne pas.",
            "La perfusion de mon père est débranchée depuis ce matin et l'infirmière ne passe pas.",
            "Mon fils diabétique n'a pas eu son repas ni son contrôle de glycémie depuis hier midi.",
        ],
    },
    "autre": {
        "neutre": [
            "Comment puis-je obtenir une copie de mon compte rendu d'hospitalisation ?",
            "Pouvez-vous transmettre mes résultats d'analyses à mon médecin traitant ?",
            "J'ai besoin d'un renouvellement d'ordonnance pour mon traitement habituel.",
            "Puis-je venir accompagné de mon fils lors de mon hospitalisation du {date} ?",
            "Quels documents dois-je apporter pour mon admission du {date} ?",
            "Je voudrais récupérer les images de mon scanner sur un CD.",
            "Pouvez-vous m'envoyer le compte rendu opératoire de mon intervention du {date} ?",
            "Mon médecin traitant n'a pas reçu la lettre de sortie, pouvez-vous la renvoyer ?",
            "Faut-il être à jeun pour {examen} ?",
            "Pouvez-vous me rappeler concernant la préparation de mon hospitalisation ?",
            "J'ai oublié mon chargeur dans la chambre 214, comment le récupérer ?",
            "Je voudrais transférer mon dossier médical vers une autre clinique.",
            "Ma mère peut-elle avoir une chambre individuelle lors de son séjour ?",
            "Est-ce que je dois arrêter mon traitement avant {examen} ?",
            "Pouvez-vous me renvoyer l'ordonnance de sortie de mon père ?",
            "J'aimerais obtenir les résultats de ma biopsie.",
            "Pouvez-vous envoyer mon compte rendu de radiologie à mon kiné ?",
            "Je souhaite obtenir une copie de mes clichés d'échographie.",
            "Est-ce que mon mari peut dormir dans ma chambre pendant mon hospitalisation ?",
            "Je voudrais parler à une assistante sociale avant ma sortie.",
            "Comment se préparer pour {examen} ?",
            "Pouvez-vous renouveler la prescription de mes séances de kiné ?",
            "Je voudrais savoir quand les résultats de ma prise de sang seront disponibles.",
            "Pouvez-vous transmettre ma lettre de liaison au centre de rééducation ?",
            "Où récupérer les clichés de ma radio ?",
            "Je souhaite envoyer ma candidature pour un poste d'aide-soignante.",
            "Proposez-vous des stages pour les étudiants infirmiers ?",
            "Il me faut une nouvelle ordonnance pour mes comprimés, il m'en reste peu.",
            "J'ai laissé mes lunettes dans la salle d'attente hier.",
            "Qui peut m'aider à trouver une infirmière à domicile après ma sortie ?",
            "Pouvez-vous envoyer mes résultats au laboratoire de ma ville ?",
            "Je voudrais parler à quelqu'un du service social.",
            "Faut-il apporter mes médicaments pour mon séjour ?",
            "Peut-on faire livrer des fleurs à une patiente ?",
            "Je cherche le numéro du service de radiologie.",
        ],
        "info": [
            "Avez-vous un service de restauration pour les visiteurs ?",
            "Est-ce que la clinique propose des ateliers de prévention ?",
            "Merci beaucoup à toute l'équipe pour mon séjour, tout s'est très bien passé.",
            "Où peut-on se garer quand on vient rendre visite à un patient ?",
            "Quels sont les horaires de visite le dimanche ?",
            "Y a-t-il le wifi dans les chambres ?",
            "Y a-t-il une cafétéria dans la clinique ?",
            "Les animaux sont-ils acceptés lors des visites ?",
            "Bravo au service de {service} pour sa gentillesse.",
            "La boutique de l'entrée vend-elle des journaux ?",
            "Peut-on rendre visite à un proche après 20 h ?",
            "Avez-vous un service d'interprète pour les patients étrangers ?",
            "Les enfants peuvent-ils rendre visite aux patients ?",
            "Est-ce que la clinique recrute en ce moment ?",
            "Quel bus faut-il prendre pour venir à la clinique ?",
        ],
        "urg_exp": [
            "Je n'ai plus de médicaments pour mon traitement cardiaque depuis hier et il me faut une ordonnance, c'est urgent.",
            "C'est urgent, j'ai oublié mon traitement à la clinique en sortant hier et je dois le prendre ce soir.",
            "Mes résultats montrent une valeur anormale et le laboratoire m'a dit de contacter le médecin immédiatement.",
            "Urgent : la pharmacie n'a pas l'ordonnance de sortie et mon père n'a plus d'anticoagulant.",
        ],
        "urg_imp": [
            "Il ne me reste qu'une seule dose d'insuline et la pharmacie refuse de me servir sans nouvelle ordonnance.",
            "Le laboratoire m'a demandé de transmettre un résultat à mon médecin aujourd'hui même, mais il n'a toujours rien reçu.",
            "Mon fils épileptique n'a plus que ses comprimés de ce soir et l'ordonnance est restée chez vous.",
            "Le chirurgien attend le compte rendu de l'IRM pour décider de l'opération de demain matin.",
        ],
    },
}

# ---------------------------------------------------------------------------
# Indices de priorité, communs à toutes les catégories (ajoutés à une phrase « neutre »)
# ---------------------------------------------------------------------------
INDICES = {
    "urg_exp": [
        "C'est urgent, je suis hospitalisé demain.",
        "Merci de traiter ma demande en urgence, mon intervention est prévue demain matin.",
        "J'ai besoin d'une réponse au plus vite, c'est pour mon admission de ce soir.",
        "C'est très urgent, sinon mon opération sera annulée.",
        "Merci de me rappeler dès que possible, c'est urgent.",
        "Il me faut une solution immédiatement, mon traitement en dépend.",
        "URGENT : ma prise en charge de demain en dépend.",
        "C'est une urgence, mon fils est hospitalisé ce soir.",
        "Faites vite svp c'est urgent, je suis opérée après-demain.",
        "Demande urgente : mon père entre au bloc demain matin.",
        "Merci de faire au plus vite, je commence ma chimiothérapie demain.",
        "Urgent, mon état s'est aggravé depuis hier.",
    ],
    "urg_imp": [
        "Je suis opéré après-demain et tout doit être réglé avant.",
        "Mon hospitalisation commence jeudi matin et rien n'est prêt de votre côté.",
        "L'admission est prévue demain à 7 h.",
        "Sans cela, ma chimiothérapie de vendredi ne pourra pas avoir lieu.",
        "Mon traitement s'arrête ce soir si rien n'est fait.",
        "Je rentre au bloc demain matin.",
        "Ma mère sort de réanimation ce soir et son transfert dépend de ce document.",
        "Le chirurgien a besoin de ces informations avant l'intervention de demain.",
        "La dialyse de mon mari est programmée demain et elle risque d'être annulée.",
        "Ma greffe est programmée dans deux jours et le centre attend votre réponse.",
        "On m'endort demain à 8 h et l'anesthésiste n'a toujours rien reçu.",
        "Ma femme accouche par césarienne demain et le dossier n'est pas complet.",
    ],
    "basse": [
        "Ce n'est pas pressé.",
        "Rien d'urgent, c'est juste pour savoir.",
        "Pour information seulement.",
        "Quand vous aurez un moment.",
        "À l'occasion, sans urgence.",
        "C'est pour mes archives.",
        "Je n'en ai pas besoin avant l'année prochaine.",
        "Aucune urgence, prenez votre temps.",
        "Vous pouvez me répondre dans les semaines à venir.",
        "Ce n'est pas du tout urgent.",
        "Rien de pressé de mon côté.",
        "Ça peut attendre la rentrée.",
        "J'y ai pensé hier soir, mais rien ne presse.",
        "Je vous en reparlerai à mon prochain passage.",
    ],
    "normale": [
        "Merci de me répondre cette semaine si possible.",
        "J'en aurais besoin dans les prochains jours.",
        "D'ici la fin du mois idéalement.",
        "Merci de me tenir au courant.",
        "Pouvez-vous me répondre rapidement ?",
        "J'attends votre retour.",
        "Merci de faire le nécessaire.",
        "Je reste disponible par téléphone.",
        "Je vous ai appelé hier sans réponse.",
        "Je vous écris ce soir pour ne pas oublier.",
        "J'ai vu ce problème hier en relisant mes papiers.",
    ],
}

# ---------------------------------------------------------------------------
# Habillage (non informatif, partagé entre entraînement et validation)
# ---------------------------------------------------------------------------
OUVERTURES = ["Bonjour,", "Madame, Monsieur,", "Bonjour madame,", "Bonsoir,", "Bonjour à toute l'équipe,", "Bonjour monsieur,"]
CONTEXTES = [
    "Je suis suivi chez vous depuis plusieurs années.",
    "Je vous écris de la part de ma mère, {nom}.",
    "J'ai déjà appelé mais personne n'a répondu.",
    "Je me permets de vous relancer.",
    "Je vous contacte au sujet de mon dernier passage à la clinique.",
    "J'ai essayé de vous joindre ce matin sans succès.",
    "J'ai reçu votre courrier hier.",
    "Je suis passé à l'accueil hier soir mais c'était fermé.",
    "J'ai vu votre message ce soir en rentrant.",
]
PHRASES_DOSSIER = ["Mon numéro de dossier est {dossier}.", "Dossier : {dossier}.", "(réf. dossier {dossier})", "N° patient {dossier}."]
FERMETURES = ["Merci d'avance.", "Cordialement,", "Bien à vous,", "Merci de votre retour.", "Dans l'attente de votre réponse,", "Merci beaucoup."]

PRENOMS = ["Yasmine", "Karim", "Sophie", "Lucas", "Fatima", "Mehdi", "Claire", "Youssef", "Inès", "Thomas",
           "Nadia", "Hugo", "Salma", "Antoine", "Leïla", "Omar", "Camille", "Rachid", "Julie", "Amine"]
NOMS = ["Benali", "Martin", "Dubois", "El Idrissi", "Moreau", "Haddad", "Laurent", "Bennani", "Petit", "Ouali",
        "Garnier", "Chraibi", "Lefèvre", "Tazi", "Roux", "Alaoui", "Fontaine", "Mansouri", "Girard", "Ziani"]
SERVICES = ["cardiologie", "dermatologie", "orthopédie", "pédiatrie", "gastro-entérologie", "ophtalmologie", "rhumatologie"]
EXAMENS = ["une IRM", "une échographie", "un scanner", "une prise de sang", "une radio du genou", "un électrocardiogramme"]
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "septembre", "octobre", "novembre", "décembre"]

SMS = [
    (r"\bbonjour\b", "bjr"), (r"\bbonsoir\b", "bsr"), (r"\brendez-vous\b", "rdv"), (r"\bs'il vous plaît\b", "svp"),
    (r"\bpourquoi\b", "pk"), (r"\bbeaucoup\b", "bcp"), (r"\bmerci\b", "mrc"), (r"\baujourd'hui\b", "auj"),
    (r"\bquelque\b", "qq"), (r"\bje suis\b", "jsuis"), (r"\bc'est\b", "c"), (r"\bmessage\b", "msg"),
    (r"\bdocteur\b", "dr"), (r"\bquand\b", "qd"), (r"\bpour\b", "pr"), (r"\bvous\b", "vs"),
]

PART_VALIDATION = 0.25


def strip_accents(s: str) -> str:
    s = unicodedata.normalize("NFKD", s)
    return "".join(c for c in s if not unicodedata.combining(c))


def add_typos(text: str, rng: random.Random, rate: float = 0.12) -> str:
    out = []
    for w in text.split(" "):
        if len(w) > 3 and rng.random() < rate:
            i = rng.randrange(1, len(w) - 1)
            op = rng.choice(["swap", "drop", "double", "near"])
            if op == "swap":
                w = w[:i] + w[i + 1] + w[i] + w[i + 2:]
            elif op == "drop":
                w = w[:i] + w[i + 1:]
            elif op == "double":
                w = w[:i] + w[i] + w[i:]
            else:
                w = w[:i] + rng.choice("aeiourstnl") + w[i + 1:]
        out.append(w)
    text = " ".join(out)
    return strip_accents(text) if rng.random() < 0.5 else text


def to_sms(text: str, rng: random.Random) -> str:
    t = text.lower()
    for pat, rep in SMS:
        if rng.random() < 0.8:
            t = re.sub(pat, rep, t)
    t = re.sub(r"[,;:()]", " ", t)
    t = re.sub(r"\.(\s|$)", r" \1", t)
    if rng.random() < 0.6:
        t = strip_accents(t)
    if rng.random() < 0.3:
        t = add_typos(t, rng, rate=0.08)
    return re.sub(r"\s+", " ", t).strip()


def random_slots(rng: random.Random) -> dict:
    prenom, nom = rng.choice(PRENOMS), rng.choice(NOMS)
    date = (f"{rng.randint(1, 28):02d}/{rng.randint(1, 12):02d}" if rng.random() < 0.5
            else f"{rng.randint(1, 28)} {rng.choice(MOIS)}")
    return {"prenom": prenom, "nom": f"{prenom} {nom}", "medecin": f"le Dr {rng.choice(NOMS)}",
            "service": rng.choice(SERVICES), "examen": rng.choice(EXAMENS),
            "montant": f"{rng.randint(25, 1800)}", "date": date, "dossier": f"HT-{rng.randint(100000, 999999)}"}


def split_list(items: list, rng: random.Random) -> dict:
    """Répartit les indices d'une liste entre entraînement et validation (au moins 1 en validation)."""
    idx = list(range(len(items)))
    rng.shuffle(idx)
    n_val = max(1, round(len(items) * PART_VALIDATION))
    return {"validation": sorted(idx[:n_val]), "train": sorted(idx[n_val:])}


def build_splits(seed: int) -> dict:
    rng = random.Random(seed + 1)
    splits = {"coeurs": {}, "indices": {}}
    for cat in CATEGORIES:
        for kind, items in COEURS[cat].items():
            splits["coeurs"][(cat, kind)] = split_list(items, rng)
    for kind, items in INDICES.items():
        splits["indices"][kind] = split_list(items, rng)
    return splits


def compose(cat: str, prio_key: str, split: str, splits: dict, rng: random.Random) -> dict:
    """Choisit une phrase cœur + un éventuel indice de priorité pour (catégorie, priorité)."""
    def pick_coeur(kind):
        i = rng.choice(splits["coeurs"][(cat, kind)][split])
        return COEURS[cat][kind][i], f"{cat}|{kind}|{i}"

    def pick_indice(kind):
        i = rng.choice(splits["indices"][kind][split])
        return INDICES[kind][i], f"indice|{kind}|{i}"

    indice, indice_id = "", ""
    if prio_key in ("urg_exp", "urg_imp"):
        if rng.random() < 0.5:
            coeur, coeur_id = pick_coeur(prio_key)
        else:
            coeur, coeur_id = pick_coeur("neutre")
            indice, indice_id = pick_indice(prio_key)
    elif prio_key == "basse":
        if rng.random() < 0.5:
            coeur, coeur_id = pick_coeur("info")
        else:
            coeur, coeur_id = pick_coeur("neutre")
            indice, indice_id = pick_indice("basse")
    else:  # normale
        coeur, coeur_id = pick_coeur("neutre")
        if rng.random() < 0.5:
            indice, indice_id = pick_indice("normale")
    return {"coeur": coeur, "coeur_id": coeur_id, "indice": indice, "indice_id": indice_id}


def build_request(cat: str, prio_key: str, split: str, splits: dict, rng: random.Random) -> dict:
    c = compose(cat, prio_key, split, splits, rng)
    s = random_slots(rng)
    coeur = c["coeur"].format(**s)
    corps = coeur
    if c["indice"]:
        corps = f"{c['indice']} {coeur}" if rng.random() < 0.35 else f"{coeur} {c['indice']}"

    length = rng.choices(["court", "moyen", "long"], weights=[0.2, 0.6, 0.2])[0]
    parts, has_dossier, has_nom = [], False, "{nom}" in c["coeur"]
    if length != "court":
        parts.append(rng.choice(OUVERTURES))
        n_ctx = (1 if rng.random() < 0.4 else 0) if length == "moyen" else 2
        for ctx in rng.sample(CONTEXTES, k=n_ctx):
            has_nom |= "{nom}" in ctx
            parts.append(ctx.format(**s))
    parts.append(corps)
    if (length != "court" or rng.random() < 0.3) and rng.random() < 0.6:
        parts.append(rng.choice(PHRASES_DOSSIER).format(**s))
        has_dossier = True
    if length != "court":
        parts.append(rng.choice(FERMETURES))
        if rng.random() < 0.7:
            parts.append(s["nom"])
            has_nom = True

    text = " ".join(parts).replace("de le Dr", "du Dr").replace("à le Dr", "au Dr")
    style = rng.choices(["propre", "fautes", "sms"], weights=[0.5, 0.3, 0.2])[0]
    if style == "fautes":
        text = add_typos(text, rng)
    elif style == "sms":
        text = to_sms(text, rng)

    priority = "urgente" if prio_key.startswith("urg") else prio_key
    if priority == "basse" and soin_imminent(text):   # règle 4 du guide : jamais « basse » si un soin est proche
        priority = "normale"
    return {
        "text": text,
        "category": cat,
        "priority": priority,
        "urgence_implicite": prio_key == "urg_imp",
        "split": split,
        "coeur_id": c["coeur_id"],
        "indice_id": c["indice_id"],
        "style": style,
        "longueur": length,
        "gold_date": s["date"] if "{date}" in c["coeur"] else "",
        "gold_dossier": s["dossier"] if has_dossier else "",
        "gold_nom": s["nom"] if has_nom else "",
    }


def check_implicit_cues():
    """Les urgences implicites ne doivent déclencher AUCUNE règle d'alerte."""
    bad = [t for t in INDICES["urg_imp"] if urgency_rules(t)]
    bad += [t for cat in CATEGORIES for t in COEURS[cat]["urg_imp"] if urgency_rules(t)]
    for t in bad:
        print(f"ATTENTION – urgence « implicite » qui déclenche une règle : {t}")


def generate(n: int, seed: int) -> pd.DataFrame:
    rng = random.Random(seed)
    splits = build_splits(seed)
    prio_weights = {"urg_exp": 0.13, "urg_imp": 0.09, "normale": 0.48, "basse": 0.30}
    n_val = round(n * PART_VALIDATION * 0.8)  # 20 % des demandes en validation
    rows = []
    for i in range(n):
        split = "validation" if i < n_val else "train"
        cat = CATEGORIES[i % len(CATEGORIES)]
        prio_key = rng.choices(list(prio_weights), weights=list(prio_weights.values()))[0]
        rows.append(build_request(cat, prio_key, split, splits, rng))
    df = pd.DataFrame(rows).sample(frac=1, random_state=seed).reset_index(drop=True)
    df.insert(0, "id", [f"S-{i + 1:05d}" for i in range(len(df))])
    return df


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    check_implicit_cues()
    df = generate(args.n, args.seed)
    out = ROOT / "data" / "processed" / "synthetic.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False, encoding="utf-8")

    print(f"{len(df)} demandes -> {out.relative_to(ROOT)}  (textes uniques : {df.text.nunique()})")
    print(f"Phrases cœur distinctes : {df.coeur_id.nunique()} | indices distincts : {df.indice_id.nunique() - 1}")
    print("\nRépartition :\n" + pd.crosstab(df.category, df.priority, margins=True).to_string())
    print(f"\nUrgences implicites : {df.urgence_implicite.sum()}")
    print("Split : " + df.split.value_counts().to_string().replace("\n", " | "))
    print("Styles : " + df["style"].value_counts().to_string().replace("\n", " | "))


if __name__ == "__main__":
    main()
