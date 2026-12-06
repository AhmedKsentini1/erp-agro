"""Fixtures communes : application neuve, horloge fixe, un utilisateur par rôle."""
from datetime import datetime

import pytest

from erp import construire_application
from erp.domaine import HorlogeFixe, Role, StadeArticle, Unite, Utilisateur


@pytest.fixture
def horloge():
    return HorlogeFixe(datetime(2027, 1, 20, 9, 0))


@pytest.fixture
def app(horloge):
    return construire_application(horloge)


@pytest.fixture
def commercial():
    return Utilisateur("commercial1", Role.COMMERCIAL)


@pytest.fixture
def resp_stocks():
    return Utilisateur("stocks1", Role.RESPONSABLE_STOCKS)


@pytest.fixture
def resp_production():
    return Utilisateur("prod1", Role.RESPONSABLE_PRODUCTION)


@pytest.fixture
def operateur():
    return Utilisateur("op1", Role.OPERATEUR_PRODUCTION)


@pytest.fixture
def resp_qualite():
    return Utilisateur("qualite1", Role.RESPONSABLE_QUALITE)


@pytest.fixture
def catalogue(app, resp_stocks):
    """Articles utilisés dans les scénarios Gherkin de l'étape 4."""
    s = app.stock
    s.creer_article(resp_stocks, "MP-PIM", "Piment oiseau", StadeArticle.MATIERE_PREMIERE, Unite.KG)
    s.creer_article(resp_stocks, "MP-VIN", "Vinaigre blanc", StadeArticle.MATIERE_PREMIERE, Unite.L)
    s.creer_article(resp_stocks, "SF-BASE", "Base piment", StadeArticle.SEMI_FINI, Unite.UNITE)
    s.creer_article(resp_stocks, "PF-SP90", "Sauce piquante 90 g", StadeArticle.FINI, Unite.COLIS, unites_par_colis=24)
    s.creer_article(resp_stocks, "PF-CO90", "Confit d'oignon 90 g", StadeArticle.FINI, Unite.UNITE)
    return s
