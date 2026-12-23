"""Contrat partagé entre les 4 parties du projet HealthTri.

Toutes les parties lisent et remplissent le même objet « demande ».
Ne pas modifier les listes CATEGORIES / PRIORITES sans prévenir tout le groupe :
le générateur, les modèles, l'interface et le rapport en dépendent.
"""
from dataclasses import dataclass, field, asdict
from typing import Optional

CATEGORIES = [
    "rdv",                    # prise, modification, annulation de rendez-vous
    "facture",                # factures, paiements, remboursements, mutuelle
    "certificat",             # certificats, attestations
    "rectification_dossier",  # correction / mise à jour du dossier patient
    "reclamation",            # plaintes, mécontentement, signalement d'incident
    "autre",                  # tout le reste (ordonnance, compte rendu, infos pratiques…)
]

PRIORITES = ["urgente", "normale", "basse"]

STATUTS = ["a_valider", "valide", "tri_manuel"]


@dataclass
class Extraction:
    date: Optional[str] = None
    dossier: Optional[str] = None
    nom: Optional[str] = None


@dataclass
class Explication:
    top_words: list = field(default_factory=list)
    rules_fired: list = field(default_factory=list)


@dataclass
class Demande:
    id: str
    text: str
    received_at: Optional[str] = None
    extracted: Extraction = field(default_factory=Extraction)
    category: Optional[str] = None
    priority: Optional[str] = None
    confidence: Optional[float] = None
    explanation: Explication = field(default_factory=Explication)
    draft_reply: Optional[str] = None
    status: str = "a_valider"
    validated_by: Optional[str] = None

    def to_dict(self) -> dict:
        return asdict(self)
