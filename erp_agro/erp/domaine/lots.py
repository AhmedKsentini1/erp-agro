"""Lot, MouvementStock, DecisionQualite (diagramme v0.2, pages 3 et 4).

RF-22 (lots), RF-24 (DLC / DLUO), RF-25 (libération / blocage).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import TYPE_CHECKING

from .commun import (
    ErreurMetier, ErreurValidation, Identifiant, en_decimal,
    nouvel_identifiant, texte_obligatoire,
)

if TYPE_CHECKING:
    from .articles import Article
    from .fabrication import FabricationLot


class TypeConservation(Enum):
    DLC = "DLC"     # date limite de consommation
    DLUO = "DLUO"   # date limite d'utilisation optimale (DDM : terme à confirmer)


class StatutLot(Enum):
    EN_ATTENTE = "en attente"
    LIBERE = "libéré"
    BLOQUE = "bloqué"


class TypeMouvement(Enum):
    RECEPTION = "réception"          # entrée de matière (+)
    PRODUCTION = "production"        # entrée de production (+)
    CONSOMMATION = "consommation"    # sortie vers une fabrication (−)
    AJUSTEMENT = "ajustement"        # inventaire (±)


_SIGNE_ATTENDU = {
    TypeMouvement.RECEPTION: 1,
    TypeMouvement.PRODUCTION: 1,
    TypeMouvement.CONSOMMATION: -1,
}


@dataclass(frozen=True)
class MouvementStock:
    date_heure: datetime
    type: TypeMouvement
    quantite_signee: Decimal  # exprimée dans l'unité de stock de l'article
    id: Identifiant = field(default_factory=nouvel_identifiant)

    def __post_init__(self) -> None:
        if self.quantite_signee == 0:
            raise ErreurValidation("Un mouvement de stock ne peut pas être nul.")
        signe = _SIGNE_ATTENDU.get(self.type)
        if signe is not None and (self.quantite_signee > 0) != (signe > 0):
            raise ErreurValidation(f"Signe incohérent pour un mouvement de {self.type.value}.")


@dataclass(frozen=True)
class DecisionQualite:
    date_heure: datetime
    nouveau_statut: StatutLot
    motif: str
    auteur_id: Identifiant
    auteur: str = ""  # identifiant de connexion, affiché à l'écran (CA-25-4)
    id: Identifiant = field(default_factory=nouvel_identifiant)


@dataclass(eq=False)
class Lot:
    numero: str
    article: "Article"
    date_creation: datetime
    type_date: TypeConservation | None = None
    date_conservation: date | None = None
    fabrication: "FabricationLot | None" = None  # « lot produit » (0..1)
    id: Identifiant = field(default_factory=nouvel_identifiant)
    _mouvements: list[MouvementStock] = field(default_factory=list, repr=False)
    _decisions: list[DecisionQualite] = field(default_factory=list, repr=False)

    def __post_init__(self) -> None:
        self.numero = texte_obligatoire(self.numero, "numéro de lot")
        if self.date_conservation is not None:
            self.definir_date_conservation(self.type_date, self.date_conservation)

    # ------------------------------------------------------------ stock
    @property
    def mouvements(self) -> list[MouvementStock]:
        return list(self._mouvements)

    def enregistrer_mouvement(self, type_: TypeMouvement, quantite_signee, date_heure: datetime) -> MouvementStock:
        q = en_decimal(quantite_signee, "quantité")
        if q < 0 and self.stock_physique + q < 0:
            raise ErreurMetier(
                f"Stock insuffisant sur le lot « {self.numero} » : "
                f"{self.stock_physique} {self.article.unite_stock} disponible(s)."
            )
        mouvement = MouvementStock(date_heure, type_, q)
        self._mouvements.append(mouvement)
        return mouvement

    @property
    def stock_physique(self) -> Decimal:
        """Attribut dérivé : somme des mouvements, en unité de stock."""
        return sum((m.quantite_signee for m in self._mouvements), Decimal("0"))

    # ------------------------------------------------- dates de conservation
    def definir_date_conservation(self, type_date: TypeConservation | None, date_conservation: date) -> None:
        """CA-24-1 / CA-24-3."""
        if type_date is None:
            raise ErreurValidation("Le type de date (DLC ou DLUO) est obligatoire.")
        if date_conservation is None:
            raise ErreurValidation("La date de conservation est obligatoire.")
        if date_conservation < self.date_creation.date():
            raise ErreurValidation(
                f"La date {date_conservation:%d/%m/%Y} est antérieure à la création "
                f"du lot ({self.date_creation:%d/%m/%Y})."
            )
        self.type_date = type_date
        self.date_conservation = date_conservation

    def est_perime(self, aujourd_hui: date) -> bool:
        """CA-24-4 : périmé dès le lendemain de la date de conservation."""
        return self.date_conservation is not None and aujourd_hui > self.date_conservation

    # ------------------------------------------------------------ qualité
    @property
    def decisions(self) -> list[DecisionQualite]:
        return list(self._decisions)

    @property
    def statut_qualite(self) -> StatutLot:
        """Attribut dérivé : statut de la dernière décision, EN_ATTENTE sinon."""
        return self._decisions[-1].nouveau_statut if self._decisions else StatutLot.EN_ATTENTE

    def appliquer_decision(self, decision: DecisionQualite) -> None:
        if decision.nouveau_statut is StatutLot.EN_ATTENTE:
            raise ErreurValidation("Une décision qualité ne peut que bloquer ou libérer un lot.")
        if decision.nouveau_statut is self.statut_qualite:
            raise ErreurMetier(
                f"Le lot « {self.numero} » est déjà {self.statut_qualite.value}."
            )
        self._decisions.append(decision)

    def est_utilisable(self, aujourd_hui: date) -> bool:
        """Un lot bloqué (CA-25-2) ou périmé (CA-24-4) n'est pas utilisable."""
        return self.statut_qualite is not StatutLot.BLOQUE and not self.est_perime(aujourd_hui)

    def raison_inutilisable(self, aujourd_hui: date) -> str | None:
        if self.statut_qualite is StatutLot.BLOQUE:
            return f"Le lot « {self.numero} » est bloqué."
        if self.est_perime(aujourd_hui):
            return f"Le lot « {self.numero} » est périmé ({self.type_date.value} {self.date_conservation:%d/%m/%Y})."
        return None

    def __str__(self) -> str:
        return f"{self.numero} ({self.article.designation})"
