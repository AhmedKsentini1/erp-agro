"""Couche « contrôleur » des diagrammes de séquence de conception.

Le contrôleur reçoit la demande de l'IHM, appelle le service, et renvoie une
`Reponse` uniforme : jamais d'exception vers l'écran, toujours un message clair
(CA-23-3, CA-38-3, CA-33-4, CA-39-4, CA-25-3...).
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from functools import wraps
from typing import Any, Callable

from ..domaine.articles import StadeArticle
from ..domaine.commun import CodeDevise, ErreurMetier, Unite
from ..domaine.crm import StatutCompte, TypeInteraction
from ..domaine.lots import TypeConservation
from ..domaine.securite import Utilisateur
from ..services import (
    DonneesFabrication, ServiceClient, ServiceCRM, ServiceFabrication, ServiceQualite,
    ServiceStock, ServiceTracabilite,
)


@dataclass(frozen=True)
class Reponse:
    succes: bool
    message: str
    donnees: Any = None


def _securiser(methode: Callable[..., Reponse]) -> Callable[..., Reponse]:
    """Transforme toute ErreurMetier en Reponse d'échec lisible."""
    @wraps(methode)
    def enveloppe(*args, **kwargs) -> Reponse:
        try:
            return methode(*args, **kwargs)
        except ErreurMetier as erreur:
            return Reponse(False, str(erreur))
    return enveloppe


class ControleurCRM:
    def __init__(self, service: ServiceCRM):
        self._service = service

    @_securiser
    def creer_contact(self, u: Utilisateur, nom: str, type_: str, ville: str | None = None) -> Reponse:
        compte = self._service.creer_contact(u, nom, StatutCompte(type_), ville)
        return Reponse(True, f"Contact « {compte.nom} » créé ({compte.statut.value}).", compte)

    @_securiser
    def rechercher(self, u: Utilisateur, nom: str | None = None, type_: str | None = None,
                   ville: str | None = None) -> Reponse:
        statut = StatutCompte(type_) if type_ else None
        resultats = self._service.rechercher_contacts(u, nom=nom, statut=statut, ville=ville)
        if not resultats:
            return Reponse(True, "Aucun contact ne correspond aux critères.", [])
        return Reponse(True, f"{len(resultats)} contact(s) trouvé(s).", resultats)

    @_securiser
    def ajouter_echange(self, u: Utilisateur, nom_compte: str, date_heure: datetime | None,
                        type_: TypeInteraction, resume: str, email_participant: str | None = None) -> Reponse:
        echange = self._service.ajouter_echange(u, nom_compte, date_heure, type_, resume, email_participant)
        return Reponse(True, "Échange ajouté à l'historique.", echange)

    @_securiser
    def ajouter_interlocuteur(self, u: Utilisateur, nom_compte: str, nom: str, email: str,
                              telephone: str | None = None) -> Reponse:
        i = self._service.ajouter_interlocuteur(u, nom_compte, nom, email, telephone)
        return Reponse(True, f"Interlocuteur « {i.nom} » ajouté.", i)

    @_securiser
    def historique(self, u: Utilisateur, nom_compte: str) -> Reponse:
        h = self._service.historique(u, nom_compte)
        return Reponse(True, f"{len(h)} échange(s), du plus récent au plus ancien.", h)

    @_securiser
    def qualifier_client(self, u: Utilisateur, nom: str, code_client: str | None = None) -> Reponse:
        c = self._service.qualifier_client(u, nom, code_client)
        return Reponse(True, f"« {c.nom} » est maintenant client ({c.code_client}).", c)


class ControleurClients:
    def __init__(self, service: ServiceClient):
        self._service = service

    @_securiser
    def creer_client(self, u: Utilisateur, nom: str, ville: str | None = None) -> Reponse:
        c = self._service.creer_client(u, nom, ville)
        return Reponse(True, f"Client « {c.nom} » créé ({c.code_client}).", c)

    @_securiser
    def definir_tarif(self, u: Utilisateur, nom_client: str, article: str, prix, devise: str = "TND") -> Reponse:
        t = self._service.definir_tarif(u, nom_client, article, prix, CodeDevise(devise))
        return Reponse(True, f"Tarif de « {t.article.designation} » pour « {t.compte.nom} » : "
                             f"{t.prix_unitaire.normalize():f} {t.devise.value}.", t)

    @_securiser
    def consulter_tarif(self, nom_client: str, article: str) -> Reponse:
        t = self._service.tarif(nom_client, article)
        return Reponse(True, f"{t.prix_unitaire.normalize():f} {t.devise.value}", t)


class ControleurStock:
    def __init__(self, stock: ServiceStock, fabrication: ServiceFabrication):
        self._stock = stock
        self._fabrication = fabrication

    @_securiser
    def creer_article(self, u: Utilisateur, code: str, designation: str, stade: StadeArticle,
                      unite: Unite, par_colis: int | None = None) -> Reponse:
        a = self._stock.creer_article(u, code, designation, stade, unite, par_colis)
        return Reponse(True, f"Article « {a} » créé.", a)

    @_securiser
    def creer_ordre(self, u: Utilisateur, numero: str, code_article: str) -> Reponse:
        o = self._fabrication.creer_ordre(u, numero, code_article)
        return Reponse(True, f"OF « {o.numero} » créé pour « {o.article.designation} ».", o)

    @_securiser
    def consulter_stock(self, article: str) -> Reponse:
        quantite, unite = self._stock.consulter_stock(article)
        return Reponse(True, f"{quantite.normalize():f} {unite}", (quantite, unite))

    @_securiser
    def receptionner(self, u: Utilisateur, article: str, numero_lot: str, quantite,
                     unite: Unite | None = None) -> Reponse:
        lot = self._stock.receptionner_lot(u, article, numero_lot, quantite, unite)
        return Reponse(True, f"Lot « {lot.numero} » réceptionné.", lot)

    @_securiser
    def enregistrer_fabrication(self, u: Utilisateur, numero_of: str, donnees: DonneesFabrication) -> Reponse:
        lot = self._fabrication.enregistrer_fabrication(u, numero_of, donnees)
        return Reponse(True, f"Lot « {lot.numero} » produit ({lot.stock_physique.normalize():f} "
                             f"{lot.article.unite_stock}).", lot)

    @_securiser
    def consulter_lot(self, numero: str, article: str | None = None) -> Reponse:
        fiche = self._stock.consulter_lot(numero, article)
        return Reponse(True, str(fiche), fiche)

    @_securiser
    def definir_date(self, u: Utilisateur, numero: str, type_date: str, jour: date,
                     article: str | None = None) -> Reponse:
        lot = self._stock.definir_date_conservation(u, numero, TypeConservation(type_date), jour, article)
        return Reponse(True, f"{lot.type_date.value} du lot « {lot.numero} » : {lot.date_conservation:%d/%m/%Y}.", lot)


class ControleurQualite:
    def __init__(self, qualite: ServiceQualite, tracabilite: ServiceTracabilite):
        self._qualite = qualite
        self._tracabilite = tracabilite

    @_securiser
    def bloquer(self, u: Utilisateur, numero_lot: str, motif: str, article: str | None = None) -> Reponse:
        lot = self._qualite.bloquer(u, numero_lot, motif, article)
        return Reponse(True, f"Lot « {lot.numero} » bloqué.", lot)

    @_securiser
    def liberer(self, u: Utilisateur, numero_lot: str, motif: str = "Libération", article: str | None = None) -> Reponse:
        lot = self._qualite.liberer(u, numero_lot, motif, article)
        return Reponse(True, f"Lot « {lot.numero} » libéré.", lot)

    @_securiser
    def rechercher_tracabilite(self, u: Utilisateur, numero_lot: str, article: str | None = None) -> Reponse:
        graphe = self._tracabilite.retracer_origines(u, numero_lot, article)
        return Reponse(True, graphe.afficher(), graphe)

    @_securiser
    def retracer_utilisations(self, u: Utilisateur, numero_lot: str, article: str | None = None) -> Reponse:
        graphe = self._tracabilite.retracer_utilisations(u, numero_lot, article)
        n = len({l.composant.id for l in graphe.produits_finis()})
        return Reponse(True, f"{n} lot(s) fini(s) utilisent « {graphe.racine.numero} ».", graphe)
