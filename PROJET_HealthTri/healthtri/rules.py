"""Règles à base de mots-clés.

- `urgency_rules(text)` : filet de sécurité pour l'urgence (utilisé par le système final).
- `baseline_predict(text)` : tri par mots-clés seul, sert de baseline à battre.
"""
import re
import unicodedata


def normalize(text: str) -> str:
    """Minuscules, sans accents, espaces simples."""
    text = unicodedata.normalize("NFKD", text.lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = text.replace("’", "'")
    return re.sub(r"\s+", " ", text).strip()


# Expressions qui annulent une alerte (« ce n'est pas urgent », « pas grave »…)
NEGATIONS = [
    r"(?:ce n'est |c'est )?pas (?:du tout )?(?:urgent|presse|grave)",
    r"rien (?:d'urgent|de presse|de grave)",
    r"(?:pas d'|aucune |sans )urgence",
    r"non urgent",
]

# Mots d'alerte : volontairement précis (on préfère rater un cas implicite,
# que le ML rattrapera, plutôt que de tout marquer urgent).
ALERTES = {
    "urgence": r"\burgen(?:t|te|ts|ce|ces)\b|\burgt\b",
    "au plus vite": r"\bau plus vite\b|\bimmediatement\b|\bdes que possible\b",
    "symptome": (r"\bdouleurs?\b|\bsaign\w*|\bfievre\b|\bmalaise\b|\bessouffle\w*|mal a la poitrine"
                 # signes d'infection d'une plaie, détresse respiratoire, perte de connaissance, vomissements
                 r"|\binfect\w*|\bpus\b|(?:cicatrice|plaie|pansement|suture)s?\b(?:\W+\w+){0,6}?\W+"
                 r"(?:rouge|chaude?|gonfle\w*|enfle\w*|coule|suinte|s'ouvre|ouverte?)\b"
                 r"|du mal a respirer|respire mal|n'arrive (?:plus )?pas a respirer|evanoui\w*|perdu connaissance"
                 r"|\bvomi\w*"),
    "aggravation": r"\baggrav\w*|\bs'empire\b",
    "allergie": r"\ballerg\w*",
    "incident grave": r"\bgrave\b|\btombee?\b|\bchute\b",
    "plus de traitement": r"plus de medicaments?\b|plus de traitement\b",
    "contentieux": r"\bhuissier\b|mise en demeure",
}


def urgency_rules(text: str) -> list:
    """Renvoie la liste des règles d'alerte déclenchées (vide si aucune)."""
    t = normalize(text)
    for neg in NEGATIONS:
        t = re.sub(neg, " ", t)
    return [name for name, pattern in ALERTES.items() if re.search(pattern, t)]


# Règle 4 du guide d'annotation : jamais « basse » si un soin / une intervention / un traitement
# est mentionné dans les prochains jours. Ne force pas « urgente » (au pire « normale »).
PROCHE = (r"\bdemain\b|apres-demain|ce soir|cette nuit|ce matin|cette semaine|dans (?:deux|2|trois|3) jours"
          r"|\b(?:lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche)\b")
SOIN = (r"intervention|operation|\bopere\w*|\bbloc\b|hospitalis\w*|traitement|chimio\w*|dialyse|admission"
        r"|greffe|anesthes\w*|perfusion|insuline|accouch\w*|cesarienne|endort|\bscanner\b|\birm\b")


def soin_imminent(text: str) -> bool:
    t = normalize(text)
    return bool(re.search(PROCHE, t) and re.search(SOIN, t))


# --------------------------------------------------------------------------
# Baseline : tri uniquement par mots-clés
# --------------------------------------------------------------------------
MOTS_CATEGORIE = {
    "rdv": [r"rendez-vous", r"\brdv\b", r"consultation", r"creneau", r"disponibilit"],
    "facture": [r"factur", r"paie", r"payer", r"paiement", r"rembours", r"mutuelle", r"€", r"\beuros?\b"],
    "certificat": [r"certificat", r"attestation"],
    "rectification_dossier": [r"mon dossier", r"corrig", r"modifier", r"mettre a jour", r"rectifi", r"adresse"],
    "reclamation": [r"plainte", r"reclamation", r"mecontent", r"inadmissible", r"signaler", r"inacceptable"],
}

MOTS_BASSE = [r"pour information", r"pas (?:urgent|presse)", r"rien de presse", r"a l'occasion",
              r"quand vous aurez le temps", r"\bhoraires?\b", r"suggestion"]


def baseline_predict(text: str) -> tuple:
    t = normalize(text)
    scores = {cat: sum(bool(re.search(p, t)) for p in pats) for cat, pats in MOTS_CATEGORIE.items()}
    best = max(scores, key=scores.get)
    category = best if scores[best] > 0 else "autre"
    if urgency_rules(text):
        priority = "urgente"
    elif any(re.search(p, t) for p in MOTS_BASSE):
        priority = "basse"
    else:
        priority = "normale"
    return category, priority
