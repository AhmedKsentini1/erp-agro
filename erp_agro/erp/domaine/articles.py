"""Article (diagramme v0.2, page 3) — RF-20 / US-20."""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum
from typing import TYPE_CHECKING

from .commun import (
    Dimension, ElementDejaExistant, ErreurValidation, Identifiant, Unite,
    en_decimal, nouvel_identifiant, texte_obligatoire,
)

if TYPE_CHECKING:  # évite l'import circulaire Article <-> Lot
    from .lots import Lot


class StadeArticle(Enum):
    MATIERE_PREMIERE = "matière première"
    SEMI_FINI = "semi-fini"
    FINI = "fini"


# CA-20-1 : un semi-fini ou un fini est géré « par colis ou par unité ».
UNITES_PRODUITS = frozenset({Unite.COLIS, Unite.UNITE})


@dataclass(eq=False)
class Article:
    code: str
    designation: str
    stade: StadeArticle
    unite_stock: Unite
    unites_par_colis: int | None = None  # nécessaire pour convertir colis <-> unité
    id: Identifiant = field(default_factory=nouvel_identifiant)
    _lots: dict[str, "Lot"] = field(default_factory=dict, repr=False)

    def __post_init__(self) -> None:
        self.code = texte_obligatoire(self.code, "code")
        self.designation = texte_obligatoire(self.designation, "désignation")
        if self.stade is not StadeArticle.MATIERE_PREMIERE and self.unite_stock not in UNITES_PRODUITS:
            raise ErreurValidation(
                f"Un article {self.stade.value} doit être géré en colis ou en unité "
                f"(reçu : {self.unite_stock})."
            )
        if self.unites_par_colis is not None and self.unites_par_colis <= 0:
            raise ErreurValidation("Le nombre d'unités par colis doit être positif.")

    # ---------------------------------------------------------------- lots
    def ajouter_lot(self, lot: "Lot") -> None:
        """Rattache un lot ; garantit l'unicité du numéro pour cet article (CA-22-3)."""
        if lot.numero in self._lots:
            raise ElementDejaExistant(
                f"Le numéro de lot « {lot.numero} » existe déjà pour l'article "
                f"« {self.designation} »."
            )
        self._lots[lot.numero] = lot

    @property
    def lots(self) -> list["Lot"]:
        return list(self._lots.values())

    def lot(self, numero: str) -> "Lot | None":
        return self._lots.get(numero)

    # ------------------------------------------------------- /stockPhysique
    @property
    def stock_physique(self) -> Decimal:
        """Attribut dérivé : somme des stocks de ses lots, en unité de stock."""
        return sum((lot.stock_physique for lot in self._lots.values()), Decimal("0"))

    # ----------------------------------------------------------- unités
    def convertir_vers_stock(self, quantite, unite: Unite) -> Decimal:
        """Convertit une quantité saisie vers l'unité de stock de l'article."""
        q = en_decimal(quantite, "quantité")
        if unite is self.unite_stock:
            return q
        return self._depuis_base(self._vers_base(q, unite))

    def _vers_base(self, q: Decimal, unite: Unite) -> tuple[Decimal, Dimension]:
        if unite is Unite.COLIS:
            return q * self._facteur_colis(), Dimension.COMPTAGE
        return q * unite.facteur, unite.dimension

    def _depuis_base(self, base: tuple[Decimal, Dimension]) -> Decimal:
        q, dimension = base
        cible = self.unite_stock
        if dimension is not cible.dimension:
            raise ErreurValidation(
                f"Unité incompatible avec « {self.designation} » "
                f"(géré en {cible})."
            )
        if cible is Unite.COLIS:
            return q / self._facteur_colis()
        return q / cible.facteur

    def _facteur_colis(self) -> Decimal:
        if not self.unites_par_colis:
            raise ErreurValidation(
                f"Conversion colis/unité impossible : nombre d'unités par colis "
                f"non renseigné pour « {self.designation} »."
            )
        return Decimal(self.unites_par_colis)

    def __str__(self) -> str:
        return f"{self.code} — {self.designation}"
