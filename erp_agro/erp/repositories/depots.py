"""Couche « repository » des diagrammes de séquence de conception.

Chaque dépôt expose une interface (classe abstraite) et une implémentation en
mémoire. Pour passer à une vraie base (SQLite, PostgreSQL), il suffit d'écrire
une autre implémentation de la même interface : les services ne changent pas
(principe d'inversion des dépendances).
"""
from __future__ import annotations

import unicodedata
from abc import ABC, abstractmethod
from typing import Generic, Iterable, TypeVar

from ..domaine.articles import Article, StadeArticle
from ..domaine.commun import ElementDejaExistant, Identifiant
from ..domaine.crm import CompteCommercial, StatutCompte, TarifClient
from ..domaine.fabrication import OrdreFabrication
from ..domaine.lots import Lot

T = TypeVar("T")


def normaliser(texte: str | None) -> str:
    """Minuscules sans accents : « Épicerie » == « epicerie »."""
    if not texte:
        return ""
    sans_accents = unicodedata.normalize("NFKD", texte).encode("ascii", "ignore").decode()
    return sans_accents.casefold().strip()


# --------------------------------------------------------------------------- #
# Interfaces
# --------------------------------------------------------------------------- #


class Depot(ABC, Generic[T]):
    @abstractmethod
    def ajouter(self, element: T) -> T: ...

    @abstractmethod
    def obtenir(self, id_: Identifiant) -> T | None: ...

    @abstractmethod
    def lister(self) -> list[T]: ...


class DepotArticles(Depot[Article], ABC):
    @abstractmethod
    def par_code(self, code: str) -> Article | None: ...

    @abstractmethod
    def par_designation(self, designation: str) -> Article | None: ...


class DepotLots(Depot[Lot], ABC):
    @abstractmethod
    def par_numero(self, numero: str) -> list[Lot]: ...


class DepotComptes(Depot[CompteCommercial], ABC):
    @abstractmethod
    def par_nom(self, nom: str) -> CompteCommercial | None: ...

    @abstractmethod
    def trouver_par_criteres(
        self, nom: str | None = None, statut: StatutCompte | None = None, ville: str | None = None,
    ) -> list[CompteCommercial]: ...


class DepotTarifs(Depot[TarifClient], ABC):
    @abstractmethod
    def courant(self, compte_id: Identifiant, article_id: Identifiant) -> TarifClient | None: ...

    @abstractmethod
    def du_compte(self, compte_id: Identifiant) -> list[TarifClient]: ...


class DepotOrdres(Depot[OrdreFabrication], ABC):
    @abstractmethod
    def par_numero(self, numero: str) -> OrdreFabrication | None: ...


# --------------------------------------------------------------------------- #
# Implémentations en mémoire
# --------------------------------------------------------------------------- #


class _Memoire(Generic[T]):
    def __init__(self) -> None:
        self._elements: dict[Identifiant, T] = {}

    def ajouter(self, element: T) -> T:
        self._elements[element.id] = element  # type: ignore[attr-defined]
        return element

    def obtenir(self, id_: Identifiant) -> T | None:
        return self._elements.get(id_)

    def lister(self) -> list[T]:
        return list(self._elements.values())

    def _filtrer(self, predicat) -> Iterable[T]:
        return (e for e in self._elements.values() if predicat(e))


class DepotArticlesMemoire(_Memoire[Article], DepotArticles):
    def ajouter(self, article: Article) -> Article:
        if self.par_code(article.code):
            raise ElementDejaExistant(f"Le code article « {article.code} » existe déjà.")
        return super().ajouter(article)

    def par_code(self, code: str) -> Article | None:
        return next(self._filtrer(lambda a: normaliser(a.code) == normaliser(code)), None)

    def par_designation(self, designation: str) -> Article | None:
        return next(self._filtrer(lambda a: normaliser(a.designation) == normaliser(designation)), None)

    def par_stade(self, stade: StadeArticle) -> list[Article]:
        return list(self._filtrer(lambda a: a.stade is stade))


class DepotLotsMemoire(_Memoire[Lot], DepotLots):
    def par_numero(self, numero: str) -> list[Lot]:
        return list(self._filtrer(lambda l: normaliser(l.numero) == normaliser(numero)))


class DepotComptesMemoire(_Memoire[CompteCommercial], DepotComptes):
    def par_nom(self, nom: str) -> CompteCommercial | None:
        return next(self._filtrer(lambda c: normaliser(c.nom) == normaliser(nom)), None)

    def trouver_par_criteres(self, nom=None, statut=None, ville=None) -> list[CompteCommercial]:
        """Critères combinables (ET logique). Nom : recherche partielle."""
        def correspond(c: CompteCommercial) -> bool:
            return (
                (not nom or normaliser(nom) in normaliser(c.nom))
                and (statut is None or c.statut is statut)
                and (not ville or normaliser(ville) == normaliser(c.ville))
            )
        return sorted(self._filtrer(correspond), key=lambda c: normaliser(c.nom))


class DepotTarifsMemoire(_Memoire[TarifClient], DepotTarifs):
    def courant(self, compte_id, article_id) -> TarifClient | None:
        return next(self._filtrer(lambda t: t.compte.id == compte_id and t.article.id == article_id), None)

    def du_compte(self, compte_id) -> list[TarifClient]:
        return list(self._filtrer(lambda t: t.compte.id == compte_id))


class DepotOrdresMemoire(_Memoire[OrdreFabrication], DepotOrdres):
    def par_numero(self, numero: str) -> OrdreFabrication | None:
        return next(self._filtrer(lambda o: normaliser(o.numero) == normaliser(numero)), None)
