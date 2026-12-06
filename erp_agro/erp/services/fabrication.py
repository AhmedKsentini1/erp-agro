"""« service » ServiceFabrication — enregistrerFabrication(ordre, données) : Lot.

Vérifie les lots et le stock, puis enregistre la fabrication, le lot produit et
les mouvements associés « dans une même transaction » (diagramme v0.2, page 3) :
toutes les validations sont faites AVANT la moindre écriture, donc une erreur
ne laisse jamais de données partielles. CA-22-2, CA-20-3, CA-25-2.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from ..domaine.articles import StadeArticle
from ..domaine.commun import (
    ElementDejaExistant, ElementIntrouvable, ErreurMetier, ErreurValidation,
    Horloge, Unite, en_decimal,
)
from ..domaine.fabrication import FabricationLot, OrdreFabrication
from ..domaine.lots import Lot, TypeConservation, TypeMouvement
from ..domaine.securite import Permission, Utilisateur
from ..repositories import DepotLots, DepotOrdres
from .stock import ServiceStock


@dataclass(frozen=True)
class LigneConsommation:
    """Une pesée / consommation saisie par l'opérateur."""
    numero_lot: str
    quantite: Decimal | float | int | str
    unite: Unite
    code_article: str | None = None  # pour lever l'ambiguïté d'un numéro de lot


@dataclass
class DonneesFabrication:
    numero_lot: str
    quantite_produite: Decimal | float | int | str
    consommations: list[LigneConsommation] = field(default_factory=list)
    unite: Unite | None = None  # par défaut : unité de stock de l'article produit
    type_date: TypeConservation | None = None
    date_conservation: date | None = None


class ServiceFabrication:
    def __init__(self, ordres: DepotOrdres, lots: DepotLots, stock: ServiceStock, horloge: Horloge):
        self._ordres = ordres
        self._lots = lots
        self._stock = stock
        self._horloge = horloge

    def creer_ordre(self, utilisateur: Utilisateur, numero: str, code_article: str) -> OrdreFabrication:
        utilisateur.exiger(Permission.ENREGISTRER_FABRICATION)
        if self._ordres.par_numero(numero):
            raise ElementDejaExistant(f"L'OF « {numero} » existe déjà.")
        article = self._stock.article(code_article)
        if article.stade is StadeArticle.MATIERE_PREMIERE:
            raise ErreurValidation("Un OF produit un semi-fini ou un fini, pas une matière première.")
        return self._ordres.ajouter(OrdreFabrication(numero, article))

    def ordre(self, numero: str) -> OrdreFabrication:
        o = self._ordres.par_numero(numero)
        if o is None:
            raise ElementIntrouvable(f"L'OF « {numero} » n'existe pas.")
        return o

    def lister_ordres(self) -> list[OrdreFabrication]:
        return sorted(self._ordres.lister(), key=lambda o: o.numero)

    def enregistrer_fabrication(self, utilisateur: Utilisateur, numero_ordre: str,
                                donnees: DonneesFabrication) -> Lot:
        utilisateur.exiger(Permission.ENREGISTRER_FABRICATION)
        ordre = self.ordre(numero_ordre)
        article = ordre.article
        jour = self._horloge.aujourd_hui()

        # ---------- 1. Validations (aucune écriture) -------------------------
        quantite = article.convertir_vers_stock(
            en_decimal(donnees.quantite_produite, "quantité produite"), donnees.unite or article.unite_stock)
        if quantite <= 0:
            raise ErreurValidation("La quantité produite doit être strictement positive.")
        if article.lot(donnees.numero_lot) is not None:
            raise ElementDejaExistant(
                f"Le numéro de lot « {donnees.numero_lot} » existe déjà pour l'article « {article.designation} ».")
        if not donnees.consommations:
            raise ErreurValidation("Une fabrication doit consommer au moins un lot (traçabilité).")

        besoins: dict[Lot, Decimal] = defaultdict(Decimal)
        lignes: list[tuple[Lot, Decimal, Unite]] = []
        for ligne in donnees.consommations:
            lot = self._stock.trouver_lot(ligne.numero_lot, ligne.code_article)
            raison = lot.raison_inutilisable(jour)                      # CA-25-2 / CA-24-4
            if raison:
                raise ErreurMetier(f"Consommation refusée : {raison}")
            q = en_decimal(ligne.quantite, "quantité consommée")
            if q <= 0:
                raise ErreurValidation("La quantité consommée doit être strictement positive.")
            besoins[lot] += lot.article.convertir_vers_stock(q, ligne.unite)
            lignes.append((lot, q, ligne.unite))
        for lot, besoin in besoins.items():
            if besoin > lot.stock_physique:
                raise ErreurMetier(
                    f"Stock insuffisant sur le lot « {lot.numero} » : besoin {besoin.normalize():f}, "
                    f"disponible {lot.stock_physique.normalize():f} {lot.article.unite_stock}.")

        # ---------- 2. Écritures --------------------------------------------
        maintenant = self._horloge.maintenant()
        lot_produit = Lot(donnees.numero_lot, article, maintenant, donnees.type_date, donnees.date_conservation)
        fabrication = FabricationLot(maintenant, quantite, lot_produit)
        for lot, q, unite in lignes:
            fabrication.ajouter_consommation(lot, q, unite)
        lot_produit.fabrication = fabrication
        ordre.rattacher(fabrication)                                    # CA-22-2
        article.ajouter_lot(lot_produit)

        for lot, besoin in besoins.items():
            lot.enregistrer_mouvement(TypeMouvement.CONSOMMATION, -besoin, maintenant)
        lot_produit.enregistrer_mouvement(TypeMouvement.PRODUCTION, quantite, maintenant)  # CA-20-3
        return self._lots.ajouter(lot_produit)
