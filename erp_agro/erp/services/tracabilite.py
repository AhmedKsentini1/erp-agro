"""« service » ServiceTracabilite — retracerOrigines(lot) : GrapheLots.  (US-23 / RF-23)

Parcours en profondeur : lot produit -> fabrication -> lots consommés -> leur
propre fabrication (cas des semi-finis, CA-23-2), etc. Un ensemble « visités »
protège contre une donnée corrompue qui formerait un cycle.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from decimal import Decimal

from ..domaine.articles import StadeArticle
from ..domaine.commun import Unite
from ..domaine.lots import Lot
from ..domaine.securite import Permission, Utilisateur
from .stock import ServiceStock


@dataclass(frozen=True)
class LienTracabilite:
    """Arête du graphe : `parent` a consommé `quantite` `unite` du lot `composant`."""
    parent: Lot
    composant: Lot
    quantite: Decimal
    unite: Unite
    profondeur: int  # 1 = consommé directement par le lot recherché


@dataclass
class GrapheLots:
    racine: Lot
    liens: list[LienTracabilite] = field(default_factory=list)

    @property
    def lots(self) -> list[Lot]:
        vus: dict[int, Lot] = {self.racine.id: self.racine}
        for l in self.liens:
            vus.setdefault(l.composant.id, l.composant)
        return list(vus.values())

    def matieres_premieres(self) -> list[LienTracabilite]:
        """CA-23-1 / CA-23-2 : lots de matières premières, directs ou via un semi-fini."""
        return [l for l in self.liens if l.composant.article.stade is StadeArticle.MATIERE_PREMIERE]

    def produits_finis(self) -> list[LienTracabilite]:
        """Sens descendant : lots finis qui ont utilisé la racine (directement ou via un semi-fini)."""
        return [l for l in self.liens if l.composant.article.stade is StadeArticle.FINI]

    def afficher(self) -> str:
        lignes = [f"{self.racine.numero}  [{self.racine.article.designation}]"]
        for l in self.liens:
            indent = "    " * l.profondeur
            lignes.append(f"{indent}└─ {l.composant.numero}  [{l.composant.article.designation}]"
                          f"  {l.quantite.normalize():f} {l.unite}")
        return "\n".join(lignes)


class ServiceTracabilite:
    def __init__(self, stock: ServiceStock):
        self._stock = stock

    def retracer_origines(self, utilisateur: Utilisateur, numero_lot: str,
                          code_article: str | None = None) -> GrapheLots:
        utilisateur.exiger(Permission.CONSULTER_TRACABILITE)
        racine = self._stock.trouver_lot(numero_lot, code_article)  # CA-23-3 : ElementIntrouvable
        graphe = GrapheLots(racine)
        self._explorer(racine, 1, graphe, visites={racine.id})
        return graphe

    def retracer_utilisations(self, utilisateur: Utilisateur, numero_lot: str,
                              code_article: str | None = None) -> GrapheLots:
        """Traçabilité descendante (rappel) : quels lots ont consommé ce lot, puis leurs propres
        utilisations. Dans les liens, `parent` = lot amont, `composant` = lot qui l'a consommé."""
        utilisateur.exiger(Permission.CONSULTER_TRACABILITE)
        racine = self._stock.trouver_lot(numero_lot, code_article)
        # ponytail: full scan of lots per search; a reverse index in the repository if volume grows
        utilisations: dict[int, list[tuple[Lot, object]]] = defaultdict(list)
        for lot in self._stock.lister_lots():
            if lot.fabrication:
                for conso in lot.fabrication.consommations:
                    utilisations[conso.lot.id].append((lot, conso))
        graphe = GrapheLots(racine)
        visites = {racine.id}

        def descendre(lot: Lot, profondeur: int) -> None:
            for consommateur, conso in utilisations[lot.id]:
                graphe.liens.append(LienTracabilite(lot, consommateur, conso.quantite, conso.unite, profondeur))
                if consommateur.id not in visites:
                    visites.add(consommateur.id)
                    descendre(consommateur, profondeur + 1)

        descendre(racine, 1)
        return graphe

    def _explorer(self, lot: Lot, profondeur: int, graphe: GrapheLots, visites: set[int]) -> None:
        if lot.fabrication is None:  # lot réceptionné : feuille du graphe
            return
        for conso in lot.fabrication.consommations:
            graphe.liens.append(LienTracabilite(lot, conso.lot, conso.quantite, conso.unite, profondeur))
            if conso.lot.id not in visites:
                visites.add(conso.lot.id)
                self._explorer(conso.lot, profondeur + 1, graphe, visites)
