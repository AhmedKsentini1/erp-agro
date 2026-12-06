"""« service » ServiceQualite — bloquer / libérer un lot (US-25 / RF-25).

CA-25-1 bloquer puis libérer ; CA-25-3 réservé au responsable qualité ;
CA-25-4 chaque changement conserve date, auteur et motif (DecisionQualite).
"""
from __future__ import annotations

from ..domaine.commun import Horloge, texte_obligatoire
from ..domaine.lots import DecisionQualite, Lot, StatutLot
from ..domaine.securite import Permission, Utilisateur
from .stock import ServiceStock


class ServiceQualite:
    def __init__(self, stock: ServiceStock, horloge: Horloge):
        self._stock = stock
        self._horloge = horloge

    def bloquer(self, utilisateur: Utilisateur, numero_lot: str, motif: str,
                code_article: str | None = None) -> Lot:
        return self._decider(utilisateur, numero_lot, StatutLot.BLOQUE,
                             texte_obligatoire(motif, "motif du blocage"), code_article)

    def liberer(self, utilisateur: Utilisateur, numero_lot: str, motif: str = "Libération",
                code_article: str | None = None) -> Lot:
        return self._decider(utilisateur, numero_lot, StatutLot.LIBERE, motif or "Libération", code_article)

    def _decider(self, utilisateur: Utilisateur, numero_lot: str, statut: StatutLot,
                 motif: str, code_article: str | None) -> Lot:
        utilisateur.exiger(Permission.DECIDER_QUALITE)   # vérifié AVANT toute lecture/écriture
        lot = self._stock.trouver_lot(numero_lot, code_article)
        lot.appliquer_decision(DecisionQualite(self._horloge.maintenant(), statut, motif, utilisateur.id,
                                                 utilisateur.identifiant_connexion))
        return lot

    def historique(self, numero_lot: str, code_article: str | None = None) -> list[DecisionQualite]:
        return self._stock.trouver_lot(numero_lot, code_article).decisions
