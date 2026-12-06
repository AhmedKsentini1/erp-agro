"""Types partagés par tout le domaine : identifiants, unités, devises, horloge, erreurs.

Ces éléments correspondent aux types « abrégés » du diagramme de classes v0.2
(Identifiant, Unité, CodeDevise, DateHeure).
"""
from __future__ import annotations

import itertools
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from enum import Enum
from typing import Callable

# --------------------------------------------------------------------------- #
# Erreurs métier
# --------------------------------------------------------------------------- #


class ErreurMetier(Exception):
    """Règle métier violée. Le message est destiné à l'utilisateur final."""


class ErreurValidation(ErreurMetier):
    """Donnée saisie invalide (prix négatif, date manquante...)."""


class ElementIntrouvable(ErreurMetier):
    """L'élément demandé n'existe pas (lot inconnu, contact inconnu...)."""


class ElementDejaExistant(ErreurMetier):
    """Contrainte d'unicité violée (numéro de lot déjà utilisé...)."""


class AccesRefuse(ErreurMetier):
    """Le rôle de l'utilisateur ne permet pas l'action (CA-25-3)."""


# --------------------------------------------------------------------------- #
# Identifiants
# --------------------------------------------------------------------------- #

Identifiant = int
_compteur = itertools.count(1)


def nouvel_identifiant() -> Identifiant:
    """Génère un identifiant technique unique pendant l'exécution."""
    return next(_compteur)


# --------------------------------------------------------------------------- #
# Unités
# --------------------------------------------------------------------------- #


class Dimension(Enum):
    MASSE = "masse"
    VOLUME = "volume"
    COMPTAGE = "comptage"


class Unite(Enum):
    """Unités de gestion et de saisie.

    Chaque unité a une dimension et un facteur vers l'unité de base de sa
    dimension (kg, L, unité). COLIS est un cas particulier : son facteur dépend
    de l'article (nombre d'unités par colis), il est donc converti par l'article.
    """

    KG = ("kg", Dimension.MASSE, Decimal("1"))
    G = ("g", Dimension.MASSE, Decimal("0.001"))
    L = ("L", Dimension.VOLUME, Decimal("1"))
    ML = ("mL", Dimension.VOLUME, Decimal("0.001"))
    UNITE = ("unité", Dimension.COMPTAGE, Decimal("1"))
    COLIS = ("colis", Dimension.COMPTAGE, None)

    def __init__(self, symbole: str, dimension: Dimension, facteur: Decimal | None):
        self.symbole = symbole
        self.dimension = dimension
        self.facteur = facteur

    def __str__(self) -> str:
        return self.symbole


class CodeDevise(str, Enum):
    TND = "TND"
    EUR = "EUR"
    USD = "USD"


# --------------------------------------------------------------------------- #
# Aides de validation
# --------------------------------------------------------------------------- #


def en_decimal(valeur, nom_champ: str = "valeur") -> Decimal:
    """Convertit int/float/str en Decimal (str('4,20') accepté)."""
    if isinstance(valeur, Decimal):
        return valeur
    try:
        if isinstance(valeur, str):
            valeur = valeur.replace(",", ".").strip()
        return Decimal(str(valeur))
    except (InvalidOperation, ValueError) as exc:
        raise ErreurValidation(f"{nom_champ} invalide : {valeur!r}") from exc


def texte_obligatoire(valeur: str | None, nom_champ: str) -> str:
    if valeur is None or not str(valeur).strip():
        raise ErreurValidation(f"Le champ « {nom_champ} » est obligatoire.")
    return str(valeur).strip()


# --------------------------------------------------------------------------- #
# Horloge injectable (rend les tests de péremption déterministes : CA-24-4)
# --------------------------------------------------------------------------- #


class Horloge:
    def __init__(self, fournisseur: Callable[[], datetime] = datetime.now):
        self._fournisseur = fournisseur

    def maintenant(self) -> datetime:
        return self._fournisseur()

    def aujourd_hui(self) -> date:
        return self.maintenant().date()


class HorlogeFixe(Horloge):
    """Horloge réglable, utilisée par les tests et la démo."""

    def __init__(self, instant: datetime):
        self.instant = instant
        super().__init__(lambda: self.instant)

    def regler(self, instant: datetime) -> None:
        self.instant = instant
