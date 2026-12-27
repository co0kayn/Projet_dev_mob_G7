"""Stockage SQLite (Partie 4) : les demandes, et le journal de chaque décision de la secrétaire.

    from healthtri.storage import Base
    base = Base("data/healthtri.db")
    base.enregistrer(demande, infos)          # après healthtri.pipeline.traiter()
    base.file_attente()                       # urgentes d'abord, puis par date de réception
    base.decider(id, "valider", par="Mme Roux", category="facture", priority="normale", draft_reply="...")

Le journal garde la proposition du système ET la décision finale : les corrections deviennent des données
d'entraînement pour une prochaine version (export CSV de l'onglet Journal), et servent au rapport (taux de correction).
"""
import json
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path

from .schema import CATEGORIES, PRIORITES, Demande, Explication, Extraction

ORDRE_PRIORITE = {"urgente": 0, "normale": 1, "basse": 2}
ACTIONS = ["valider", "corriger", "tri_manuel"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS demandes (
    id TEXT PRIMARY KEY,
    text TEXT NOT NULL,
    received_at TEXT,
    extracted TEXT,            -- JSON : date, dossier, nom
    category TEXT,
    priority TEXT,
    confidence REAL,
    explanation TEXT,          -- JSON : top_words, rules_fired
    draft_reply TEXT,
    status TEXT NOT NULL DEFAULT 'a_valider',
    validated_by TEXT,
    infos TEXT                 -- JSON : alerte, passages et remarques du brouillon, erreurs éventuelles
);
CREATE TABLE IF NOT EXISTS journal (
    num INTEGER PRIMARY KEY AUTOINCREMENT,
    demande_id TEXT NOT NULL REFERENCES demandes(id),
    horodatage TEXT NOT NULL,
    action TEXT NOT NULL,      -- valider / corriger / tri_manuel
    par TEXT,
    category_proposee TEXT, priority_proposee TEXT, confidence REAL,
    category_finale TEXT, priority_finale TEXT,
    brouillon_propose TEXT, brouillon_final TEXT
);
"""


def maintenant() -> str:
    return datetime.now().isoformat(timespec="seconds")


class Base:
    def __init__(self, chemin="data/healthtri.db"):
        self.chemin = str(chemin)
        if self.chemin != ":memory:":
            Path(self.chemin).parent.mkdir(parents=True, exist_ok=True)
        self._cx = sqlite3.connect(self.chemin, check_same_thread=False)
        self._cx.row_factory = sqlite3.Row
        with self._cx:
            self._cx.executescript(SCHEMA)

    def fermer(self):
        self._cx.close()

    # ---- demandes ----
    def enregistrer(self, d: Demande, infos: dict = None):
        with self._cx:
            self._cx.execute(
                "INSERT OR REPLACE INTO demandes VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (d.id, d.text, d.received_at, json.dumps(vars(d.extracted), ensure_ascii=False), d.category,
                 d.priority, d.confidence, json.dumps(vars(d.explanation), ensure_ascii=False), d.draft_reply,
                 d.status, d.validated_by, json.dumps(infos or {}, ensure_ascii=False)))

    def existe(self, demande_id: str) -> bool:
        return self._cx.execute("SELECT 1 FROM demandes WHERE id=?", (demande_id,)).fetchone() is not None

    @staticmethod
    def _demande(row) -> tuple:
        d = Demande(id=row["id"], text=row["text"], received_at=row["received_at"],
                    extracted=Extraction(**json.loads(row["extracted"] or "{}")), category=row["category"],
                    priority=row["priority"], confidence=row["confidence"],
                    explanation=Explication(**json.loads(row["explanation"] or "{}")), draft_reply=row["draft_reply"],
                    status=row["status"], validated_by=row["validated_by"])
        return d, json.loads(row["infos"] or "{}")

    def lire(self, demande_id: str) -> tuple:
        row = self._cx.execute("SELECT * FROM demandes WHERE id=?", (demande_id,)).fetchone()
        if row is None:
            raise KeyError(demande_id)
        return self._demande(row)

    def file_attente(self, statuts=("a_valider", "tri_manuel")) -> list:
        """Demandes à traiter : urgentes d'abord (puis normales, basses), les plus anciennes en premier."""
        marques = ",".join("?" * len(statuts))
        rows = self._cx.execute(f"SELECT * FROM demandes WHERE status IN ({marques})", tuple(statuts)).fetchall()
        demandes = [self._demande(r) for r in rows]
        return sorted(demandes, key=lambda x: (ORDRE_PRIORITE.get(x[0].priority, 1), x[0].received_at or ""))

    def mettre_a_jour(self, demande_id: str, **champs):
        """Met à jour des colonnes simples d'une demande (ex. draft_reply et infos après génération du brouillon)."""
        if "infos" in champs:
            champs["infos"] = json.dumps(champs["infos"], ensure_ascii=False)
        cols = ", ".join(f"{c}=?" for c in champs)
        with self._cx:
            self._cx.execute(f"UPDATE demandes SET {cols} WHERE id=?", (*champs.values(), demande_id))

    # ---- décisions de la secrétaire ----
    def decider(self, demande_id: str, action: str, par: str, category: str = None, priority: str = None,
                draft_reply: str = None):
        """valider : la proposition est acceptée (éventuellement avec un brouillon modifié) ;
        corriger : catégorie ou priorité changée ; tri_manuel : la demande est remise en tri manuel."""
        if action not in ACTIONS:
            raise ValueError(f"Action inconnue : {action}")
        if not par:
            raise ValueError("Le nom de la personne qui décide est obligatoire (traçabilité).")
        d, _ = self.lire(demande_id)
        category, priority = category or d.category, priority or d.priority
        if category not in CATEGORIES or priority not in PRIORITES:
            raise ValueError(f"Catégorie ou priorité inconnue : {category}, {priority}")
        if action == "valider" and (category != d.category or priority != d.priority):
            action = "corriger"
        statut = "tri_manuel" if action == "tri_manuel" else "valide"
        brouillon = d.draft_reply if draft_reply is None else draft_reply
        with self._cx:
            self._cx.execute(
                "INSERT INTO journal (demande_id, horodatage, action, par, category_proposee, priority_proposee, "
                "confidence, category_finale, priority_finale, brouillon_propose, brouillon_final) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (demande_id, maintenant(), action, par, d.category, d.priority, d.confidence, category, priority,
                 d.draft_reply, brouillon))
            self._cx.execute("UPDATE demandes SET status=?, validated_by=?, category=?, priority=?, draft_reply=? "
                             "WHERE id=?", (statut, par, category, priority, brouillon, demande_id))

    def journal(self) -> list:
        return [dict(r) for r in self._cx.execute(
            "SELECT j.*, d.text FROM journal j JOIN demandes d ON d.id = j.demande_id ORDER BY j.num DESC")]

    def statistiques(self) -> dict:
        with closing(self._cx.cursor()) as c:
            par_statut = dict(c.execute("SELECT status, COUNT(*) FROM demandes GROUP BY status").fetchall())
            n, corr_cat, corr_prio, modif = c.execute(
                "SELECT COUNT(*), SUM(category_finale != category_proposee), SUM(priority_finale != priority_proposee), "
                "SUM(COALESCE(brouillon_final, '') != COALESCE(brouillon_propose, '')) "
                "FROM journal WHERE action != 'tri_manuel'").fetchone()
        return {"par_statut": par_statut, "decisions": n or 0, "categorie_corrigee": corr_cat or 0,
                "priorite_corrigee": corr_prio or 0, "brouillon_modifie": modif or 0}
