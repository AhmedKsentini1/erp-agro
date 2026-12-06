"""OrdreFabrication, FabricationLot, ConsommationLot (diagramme v0.2, page 3).

Base de la traçabilité ascendante (RF-22, RF-23) : chaque fabrication produit un
seul lot et porte (composition) les consommations de lots qui lui sont attribuées.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal

from .articles import Article
from .commun import ErreurValidation, Identifiant, Unite, en_decimal, nouvel_identifiant, texte_obligatoire
from .lots import Lot


@dataclass(frozen=True)
class ConsommationLot:
    lot: Lot                 # « lot consommé »
    quantite: Decimal        # garde l'unité de saisie
    unite: Unite
    id: Identifiant = field(default_factory=nouvel_identifiant)

    @property
    def quantite_en_unite_stock(self) -> Decimal:
        return self.lot.article.convertir_vers_stock(self.quantite, self.unite)


@dataclass(eq=False)
class FabricationLot:
    date_heure: datetime
    quantite_produite: Decimal
    lot_produit: Lot
    ordre: "OrdreFabrication | None" = None
    id: Identifiant = field(default_factory=nouvel_identifiant)
    _consommations: list[ConsommationLot] = field(default_factory=list, repr=False)

    def ajouter_consommation(self, lot: Lot, quantite, unite: Unite) -> ConsommationLot:
        q = en_decimal(quantite, "quantité consommée")
        if q <= 0:
            raise ErreurValidation("La quantité consommée doit être strictement positive.")
        if lot is self.lot_produit:
            raise ErreurValidation("Un lot ne peut pas se consommer lui-même.")
        conso = ConsommationLot(lot, q, unite)
        conso.quantite_en_unite_stock  # valide la compatibilité d'unité dès la saisie
        self._consommations.append(conso)
        return conso

    @property
    def consommations(self) -> list[ConsommationLot]:
        return list(self._consommations)


@dataclass(eq=False)
class OrdreFabrication:
    numero: str
    article: Article  # article à produire (non détaillé sur le diagramme v0.2)
    id: Identifiant = field(default_factory=nouvel_identifiant)
    _fabrications: list[FabricationLot] = field(default_factory=list, repr=False)

    def __post_init__(self) -> None:
        self.numero = texte_obligatoire(self.numero, "numéro d'OF")

    def rattacher(self, fabrication: FabricationLot) -> None:
        if fabrication.lot_produit.article is not self.article:
            raise ErreurValidation(
                f"L'OF « {self.numero} » produit « {self.article.designation} », "
                f"pas « {fabrication.lot_produit.article.designation} »."
            )
        fabrication.ordre = self
        self._fabrications.append(fabrication)

    @property
    def fabrications(self) -> list[FabricationLot]:
        return list(self._fabrications)

    @property
    def quantite_totale_produite(self) -> Decimal:
        return sum((f.quantite_produite for f in self._fabrications), Decimal("0"))
