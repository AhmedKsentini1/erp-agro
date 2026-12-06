"""ServiceCRM (US-38, US-39, tâches) et ServiceClient (US-33 : clients et tarifs)."""
from __future__ import annotations

from datetime import datetime

from ..domaine.commun import CodeDevise, ElementDejaExistant, ElementIntrouvable, ErreurValidation
from ..domaine.crm import (
    CompteCommercial, InteractionCRM, Interlocuteur, StatutCompte, TacheCommerciale,
    TarifClient, TypeInteraction,
)
from ..domaine.securite import Permission, Utilisateur
from ..repositories import DepotComptes, DepotTarifs
from .stock import ServiceStock


class _AccesComptes:
    def __init__(self, comptes: DepotComptes):
        self._comptes = comptes

    def compte(self, nom: str) -> CompteCommercial:
        c = self._comptes.par_nom(nom)
        if c is None:
            raise ElementIntrouvable(f"Le contact « {nom} » n'existe pas.")
        return c

    def compte_par_id(self, id_: int) -> CompteCommercial:
        c = self._comptes.obtenir(id_)
        if c is None:
            raise ElementIntrouvable("Ce contact n'existe pas.")
        return c

    def _codes_utilises(self) -> set[str]:
        return {c.code_client.casefold() for c in self._comptes.lister() if c.code_client}

    def _generer_code_client(self) -> str:
        """Prochain CLI-NNNN libre (un code saisi à la main peut déjà occuper le suivant)."""
        utilises = self._codes_utilises()
        n = sum(1 for c in self._comptes.lister() if c.est_client) + 1
        while f"cli-{n:04d}" in utilises:
            n += 1
        return f"CLI-{n:04d}"

    def _code_client(self, code: str | None) -> str:
        """Code saisi (vérifié unique) ou généré."""
        if not code or not code.strip():
            return self._generer_code_client()
        if code.strip().casefold() in self._codes_utilises():
            raise ElementDejaExistant(f"Le code client « {code.strip()} » est déjà utilisé.")
        return code.strip()


class ServiceCRM(_AccesComptes):
    # ------------------------------------------------------ contacts (US-38)
    def creer_contact(self, utilisateur: Utilisateur, nom: str, statut: StatutCompte,
                      ville: str | None = None, code_client: str | None = None) -> CompteCommercial:
        """CA-38-1 : un contact a un nom et un type (client ou prospect)."""
        utilisateur.exiger(Permission.GERER_CONTACTS)
        if self._comptes.par_nom(nom):
            raise ElementDejaExistant(f"Un contact nommé « {nom} » existe déjà.")
        if statut is StatutCompte.CLIENT:
            code_client = self._code_client(code_client)
        return self._comptes.ajouter(CompteCommercial(nom, ville, statut, code_client))

    def qualifier_client(self, utilisateur: Utilisateur, nom: str, code_client: str | None = None) -> CompteCommercial:
        utilisateur.exiger(Permission.GERER_CONTACTS)
        c = self.compte(nom)
        c.qualifier_client(self._code_client(code_client))
        return c

    def ajouter_interlocuteur(self, utilisateur: Utilisateur, nom_compte: str, nom: str,
                              email: str, telephone: str | None = None) -> Interlocuteur:
        utilisateur.exiger(Permission.GERER_CONTACTS)
        return self.compte(nom_compte).ajouter_interlocuteur(nom, email, telephone)

    def rechercher_contacts(self, utilisateur: Utilisateur, nom: str | None = None,
                            statut: StatutCompte | None = None, ville: str | None = None) -> list[CompteCommercial]:
        """CA-38-2 : critères combinables. Liste vide si rien ne correspond (CA-38-3)."""
        utilisateur.exiger(Permission.GERER_CONTACTS)
        return self._comptes.trouver_par_criteres(nom=nom, statut=statut, ville=ville)

    # ---------------------------------------------- historique (US-39)
    def ajouter_echange(self, utilisateur: Utilisateur, nom_compte: str, date_heure: datetime | None,
                        type_: TypeInteraction, resume: str, email_participant: str | None = None) -> InteractionCRM:
        utilisateur.exiger(Permission.GERER_CONTACTS)
        compte = self.compte(nom_compte)
        participant = None
        if email_participant:
            participant = next((i for i in compte.interlocuteurs if i.email == email_participant.lower()), None)
            if participant is None:
                raise ErreurValidation(f"« {email_participant} » n'est pas un interlocuteur de « {compte.nom} ».")
        return compte.ajouter_interaction(date_heure, type_, resume, participant)

    def historique(self, utilisateur: Utilisateur, nom_compte: str) -> list[InteractionCRM]:
        utilisateur.exiger(Permission.GERER_CONTACTS)
        return self.compte(nom_compte).historique()

    # ------------------------------------------- tâches commerciales (S4+)
    def creer_tache(self, utilisateur: Utilisateur, nom_compte: str, objet: str, echeance: datetime) -> TacheCommerciale:
        utilisateur.exiger(Permission.GERER_CONTACTS)
        return self.compte(nom_compte).creer_tache(objet, echeance)


class ServiceClient(_AccesComptes):
    """Clients et tarifs (US-33). Coordonne le tarif comme le « service » du diagramme."""

    def __init__(self, comptes: DepotComptes, tarifs: DepotTarifs, stock: ServiceStock):
        super().__init__(comptes)
        self._tarifs = tarifs
        self._stock = stock

    def creer_client(self, utilisateur: Utilisateur, nom: str, ville: str | None = None,
                     code_client: str | None = None) -> CompteCommercial:
        """CA-33-1 : création directe d'un client avec au minimum un nom."""
        utilisateur.exiger(Permission.GERER_TARIFS)
        if self._comptes.par_nom(nom):
            raise ElementDejaExistant(f"Un contact nommé « {nom} » existe déjà.")
        code = self._code_client(code_client)
        return self._comptes.ajouter(CompteCommercial(nom, ville, StatutCompte.CLIENT, code))

    def definir_tarif(self, utilisateur: Utilisateur, nom_client: str, article: str, prix,
                      devise: CodeDevise = CodeDevise.TND) -> TarifClient:
        """CA-33-2 (création) et CA-33-3 (modification) : un tarif courant par couple."""
        utilisateur.exiger(Permission.GERER_TARIFS)
        compte = self.compte(nom_client)
        art = self._stock.article(article)
        existant = self._tarifs.courant(compte.id, art.id)
        if existant:
            existant.modifier_prix(prix)
            existant.devise = devise
            return existant
        return self._tarifs.ajouter(TarifClient(compte, art, prix, devise))

    def tarif(self, nom_client: str, article: str) -> TarifClient:
        compte = self.compte(nom_client)
        art = self._stock.article(article)
        t = self._tarifs.courant(compte.id, art.id)
        if t is None:
            raise ElementIntrouvable(f"Aucun tarif pour « {art.designation} » chez « {compte.nom} ».")
        return t

    def tarifs_du_client(self, nom_client: str) -> list[TarifClient]:
        return self._tarifs.du_compte(self.compte(nom_client).id)
