"""Racine de composition : assemble dépôts -> services -> contrôleurs.

C'est le seul endroit qui connaît les implémentations concrètes ; remplacer
les dépôts « Memoire » par des dépôts SQL se fait ici, sans toucher au reste.
"""
from __future__ import annotations

from dataclasses import dataclass

from .controleurs import ControleurClients, ControleurCRM, ControleurQualite, ControleurStock
from .domaine.commun import Horloge
from .repositories import (
    DepotArticlesMemoire, DepotComptesMemoire, DepotLotsMemoire,
    DepotOrdresMemoire, DepotTarifsMemoire,
)
from .services import (
    ServiceClient, ServiceCRM, ServiceFabrication, ServiceQualite, ServiceStock, ServiceTracabilite,
)


@dataclass
class Application:
    stock: ServiceStock
    fabrication: ServiceFabrication
    tracabilite: ServiceTracabilite
    qualite: ServiceQualite
    crm: ServiceCRM
    clients: ServiceClient
    ctrl_stock: ControleurStock
    ctrl_qualite: ControleurQualite
    ctrl_crm: ControleurCRM
    ctrl_clients: ControleurClients


def construire_application(horloge: Horloge | None = None) -> Application:
    horloge = horloge or Horloge()
    articles, lots = DepotArticlesMemoire(), DepotLotsMemoire()
    comptes, tarifs, ordres = DepotComptesMemoire(), DepotTarifsMemoire(), DepotOrdresMemoire()

    stock = ServiceStock(articles, lots, horloge)
    fabrication = ServiceFabrication(ordres, lots, stock, horloge)
    tracabilite = ServiceTracabilite(stock)
    qualite = ServiceQualite(stock, horloge)
    crm = ServiceCRM(comptes)
    clients = ServiceClient(comptes, tarifs, stock)

    return Application(
        stock, fabrication, tracabilite, qualite, crm, clients,
        ctrl_stock=ControleurStock(stock, fabrication),
        ctrl_qualite=ControleurQualite(qualite, tracabilite),
        ctrl_crm=ControleurCRM(crm),
        ctrl_clients=ControleurClients(clients),
    )
