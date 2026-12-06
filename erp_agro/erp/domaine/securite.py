"""Utilisateurs, rôles et matrice des droits (proposition, à confirmer — étape 4, §4.6)."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from .commun import AccesRefuse, Identifiant, nouvel_identifiant


class Role(Enum):
    COMMERCIAL = "commercial"
    RESPONSABLE_STOCKS = "responsable stocks et achats"
    RESPONSABLE_PRODUCTION = "responsable production"
    OPERATEUR_PRODUCTION = "opérateur de production"
    RESPONSABLE_QUALITE = "responsable qualité"
    ADMINISTRATEUR = "administrateur"


class Permission(Enum):
    GERER_CONTACTS = "gérer les contacts CRM"
    GERER_TARIFS = "gérer les tarifs clients"
    GERER_ARTICLES = "gérer les articles"
    RECEPTIONNER_LOT = "réceptionner un lot"
    ENREGISTRER_FABRICATION = "enregistrer une fabrication"
    MODIFIER_DATE_CONSERVATION = "modifier la date de conservation"
    DECIDER_QUALITE = "bloquer / libérer un lot"
    CONSULTER_TRACABILITE = "consulter la traçabilité"


# Matrice rôle -> permissions. Point ouvert « Droits d'accès » (US-T01, US-25).
MATRICE_DROITS: dict[Role, frozenset[Permission]] = {
    Role.COMMERCIAL: frozenset({Permission.GERER_CONTACTS, Permission.GERER_TARIFS}),
    Role.RESPONSABLE_STOCKS: frozenset({
        Permission.GERER_ARTICLES, Permission.RECEPTIONNER_LOT,
        Permission.MODIFIER_DATE_CONSERVATION, Permission.CONSULTER_TRACABILITE,
    }),
    Role.RESPONSABLE_PRODUCTION: frozenset({
        Permission.GERER_ARTICLES, Permission.RECEPTIONNER_LOT,
        Permission.ENREGISTRER_FABRICATION, Permission.CONSULTER_TRACABILITE,
    }),
    Role.OPERATEUR_PRODUCTION: frozenset({Permission.ENREGISTRER_FABRICATION}),
    Role.RESPONSABLE_QUALITE: frozenset({
        Permission.DECIDER_QUALITE, Permission.CONSULTER_TRACABILITE,
    }),
    Role.ADMINISTRATEUR: frozenset(Permission),
}


@dataclass
class Utilisateur:
    identifiant_connexion: str
    role: Role
    id: Identifiant = field(default_factory=nouvel_identifiant)

    def peut(self, permission: Permission) -> bool:
        return permission in MATRICE_DROITS.get(self.role, frozenset())

    def exiger(self, permission: Permission) -> None:
        if not self.peut(permission):
            raise AccesRefuse(
                f"Accès refusé : le rôle « {self.role.value} » ne permet pas de "
                f"{permission.value}."
            )
