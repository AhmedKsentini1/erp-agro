"""CRM et tarifs clients (diagramme v0.2, page 1).

CompteCommercial, Interlocuteur, InteractionCRM, TacheCommerciale, TarifClient.
RF-33 / US-33 (clients et tarifs), RF-38 / US-38 (contacts), RF-39 / US-39 (historique).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from enum import Enum

from .articles import Article
from .commun import (
    CodeDevise, ErreurMetier, ErreurValidation, Identifiant, en_decimal,
    nouvel_identifiant, texte_obligatoire,
)

_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class StatutCompte(Enum):
    PROSPECT = "prospect"
    CLIENT = "client"


class TypeInteraction(Enum):
    APPEL = "appel téléphonique"
    EMAIL = "e-mail"
    RENDEZ_VOUS = "compte rendu de rendez-vous"  # CA-39-2
    VISITE = "visite"
    AUTRE = "autre"


class StatutTache(Enum):
    A_FAIRE = "à faire"
    TERMINEE = "terminée"


# --------------------------------------------------------------------------- #


@dataclass(eq=False)
class Interlocuteur:
    nom: str
    email: str
    compte_id: Identifiant
    telephone: str | None = None
    id: Identifiant = field(default_factory=nouvel_identifiant)

    def __post_init__(self) -> None:
        self.nom = texte_obligatoire(self.nom, "nom de l'interlocuteur")
        self.email = texte_obligatoire(self.email, "e-mail").lower()
        if not _EMAIL.match(self.email):
            raise ErreurValidation(f"Adresse e-mail invalide : {self.email}")


@dataclass(frozen=True)
class InteractionCRM:
    date_heure: datetime
    type: TypeInteraction
    resume: str
    compte_id: Identifiant
    participant: Interlocuteur | None = None
    id: Identifiant = field(default_factory=nouvel_identifiant)


@dataclass(eq=False)
class TacheCommerciale:
    objet: str
    echeance: datetime
    compte_id: Identifiant
    etat: StatutTache = StatutTache.A_FAIRE
    id: Identifiant = field(default_factory=nouvel_identifiant)

    def __post_init__(self) -> None:
        self.objet = texte_obligatoire(self.objet, "objet de la tâche")

    def terminer(self) -> None:
        if self.etat is StatutTache.TERMINEE:
            raise ErreurMetier("Cette tâche est déjà terminée.")
        self.etat = StatutTache.TERMINEE


@dataclass(eq=False)
class CompteCommercial:
    """Organisation suivie : prospect, puis client après qualification."""

    nom: str
    ville: str | None = None
    statut: StatutCompte = StatutCompte.PROSPECT
    code_client: str | None = None
    id: Identifiant = field(default_factory=nouvel_identifiant)
    _interlocuteurs: list[Interlocuteur] = field(default_factory=list, repr=False)
    _interactions: list[InteractionCRM] = field(default_factory=list, repr=False)
    _taches: list[TacheCommerciale] = field(default_factory=list, repr=False)

    def __post_init__(self) -> None:
        self.nom = texte_obligatoire(self.nom, "nom")          # CA-33-1, CA-38-1
        self.ville = self.ville.strip() if self.ville else None
        if self.statut is StatutCompte.CLIENT:
            self.code_client = texte_obligatoire(self.code_client, "code client")

    @property
    def est_client(self) -> bool:
        return self.statut is StatutCompte.CLIENT

    def qualifier_client(self, code: str) -> None:
        """Passage PROSPECT -> CLIENT ; le code client devient obligatoire."""
        if self.est_client:
            raise ErreurMetier(f"« {self.nom} » est déjà client.")
        self.code_client = texte_obligatoire(code, "code client")
        self.statut = StatutCompte.CLIENT

    # ------------------------------------------------------- interlocuteurs
    def ajouter_interlocuteur(self, nom: str, email: str, telephone: str | None = None) -> Interlocuteur:
        inter = Interlocuteur(nom, email, self.id, telephone)
        self._interlocuteurs.append(inter)
        return inter

    @property
    def interlocuteurs(self) -> list[Interlocuteur]:
        return list(self._interlocuteurs)

    # ----------------------------------------------- historique (RF-39)
    def ajouter_interaction(
        self, date_heure: datetime | None, type_: TypeInteraction, resume: str,
        participant: Interlocuteur | None = None,
    ) -> InteractionCRM:
        if date_heure is None:                                   # CA-39-4
            raise ErreurValidation("La date de l'échange est obligatoire.")
        resume = texte_obligatoire(resume, "résumé")
        if participant is not None and participant.compte_id != self.id:
            raise ErreurValidation("L'interlocuteur doit appartenir à ce même compte.")
        interaction = InteractionCRM(date_heure, type_, resume, self.id, participant)
        self._interactions.append(interaction)
        return interaction

    def historique(self) -> list[InteractionCRM]:
        """CA-39-3 : du plus récent au plus ancien."""
        return sorted(self._interactions, key=lambda i: i.date_heure, reverse=True)

    # ------------------------------------------------------------ tâches
    def creer_tache(self, objet: str, echeance: datetime) -> TacheCommerciale:
        tache = TacheCommerciale(objet, echeance, self.id)
        self._taches.append(tache)
        return tache

    @property
    def taches(self) -> list[TacheCommerciale]:
        return list(self._taches)

    def __str__(self) -> str:
        return f"{self.nom} ({self.statut.value}{', ' + self.ville if self.ville else ''})"


@dataclass(eq=False)
class TarifClient:
    """Un tarif courant par couple compte client – article (hypothèse du prototype)."""

    compte: CompteCommercial
    article: Article
    prix_unitaire: Decimal
    devise: CodeDevise = CodeDevise.TND
    id: Identifiant = field(default_factory=nouvel_identifiant)

    def __post_init__(self) -> None:
        if not self.compte.est_client:
            raise ErreurMetier(f"« {self.compte.nom} » est un prospect : qualifiez-le en client avant de lui associer un tarif.")
        self.prix_unitaire = self._valider(self.prix_unitaire)

    def modifier_prix(self, prix) -> None:                        # CA-33-3
        self.prix_unitaire = self._valider(prix)

    @staticmethod
    def _valider(prix) -> Decimal:                                # CA-33-4
        p = en_decimal(prix, "prix")
        if p < 0:
            raise ErreurValidation("Le prix doit être positif.")
        return p.quantize(Decimal("0.001"))
