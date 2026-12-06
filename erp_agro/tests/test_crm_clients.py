"""Scénarios Gherkin US-33, US-38, US-39 (étape 4) automatisés."""
from datetime import datetime
from decimal import Decimal

import pytest

from erp.domaine import ErreurMetier, StatutCompte, StatutTache, TypeInteraction


# ------------------------------------------------------------------ US-33
class TestUS33ClientsEtTarifs:
    def test_CA_33_1_creer_un_client(self, app, commercial):
        assert app.ctrl_clients.creer_client(commercial, "Client Test").succes
        assert [c.nom for c in app.crm.rechercher_contacts(commercial, statut=StatutCompte.CLIENT)] == ["Client Test"]

    def test_CA_33_2_et_33_3_associer_puis_modifier_un_tarif(self, app, catalogue, commercial):
        app.clients.creer_client(commercial, "Client Test")
        app.ctrl_clients.definir_tarif(commercial, "Client Test", "Sauce piquante 90 g", "4,20", "EUR")
        assert app.ctrl_clients.consulter_tarif("Client Test", "Sauce piquante 90 g").message == "4.2 EUR"
        app.ctrl_clients.definir_tarif(commercial, "Client Test", "Sauce piquante 90 g", 4.50, "EUR")
        assert app.clients.tarif("Client Test", "Sauce piquante 90 g").prix_unitaire == Decimal("4.5")
        assert len(app.clients.tarifs_du_client("Client Test")) == 1     # un tarif courant par couple

    def test_CA_33_4_prix_negatif_refuse(self, app, catalogue, commercial):
        app.clients.creer_client(commercial, "Client Test")
        rep = app.ctrl_clients.definir_tarif(commercial, "Client Test", "Sauce piquante 90 g", -1, "EUR")
        assert not rep.succes and "positif" in rep.message

    def test_pas_de_tarif_pour_un_prospect(self, app, catalogue, commercial):
        app.crm.creer_contact(commercial, "Épicerie Test", StatutCompte.PROSPECT, "Sousse")
        rep = app.ctrl_clients.definir_tarif(commercial, "Épicerie Test", "Sauce piquante 90 g", 3)
        assert not rep.succes and "prospect" in rep.message


# ------------------------------------------------------------------ US-38
class TestUS38Contacts:
    @pytest.fixture
    def contacts(self, app, commercial):
        app.ctrl_crm.creer_contact(commercial, "Épicerie Test", "prospect", "Sousse")
        app.ctrl_crm.creer_contact(commercial, "Client Test", "client", "Sousse")
        app.ctrl_crm.creer_contact(commercial, "Boutique Test", "client", "Tunis")
        return app

    def test_CA_38_1_creer_un_prospect(self, contacts, commercial):
        c = contacts.crm.compte("Épicerie Test")
        assert c.statut is StatutCompte.PROSPECT and c.code_client is None

    @pytest.mark.parametrize("type_,ville,attendu", [
        ("client", "Sousse", ["Client Test"]),
        ("client", "Tunis", ["Boutique Test"]),
        ("prospect", "Sousse", ["Épicerie Test"]),
    ])
    def test_CA_38_2_criteres_combines(self, contacts, commercial, type_, ville, attendu):
        rep = contacts.ctrl_crm.rechercher(commercial, type_=type_, ville=ville)
        assert [c.nom for c in rep.donnees] == attendu

    def test_CA_38_2_recherche_insensible_aux_accents(self, contacts, commercial):
        assert [c.nom for c in contacts.ctrl_crm.rechercher(commercial, nom="epicerie").donnees] == ["Épicerie Test"]

    def test_CA_38_3_recherche_sans_resultat(self, contacts, commercial):
        rep = contacts.ctrl_crm.rechercher(commercial, type_="prospect", ville="Tunis")
        assert rep.donnees == [] and rep.message == "Aucun contact ne correspond aux critères."

    def test_qualifier_un_prospect(self, contacts, commercial):
        rep = contacts.ctrl_crm.qualifier_client(commercial, "Épicerie Test")
        assert rep.succes and contacts.crm.compte("Épicerie Test").code_client.startswith("CLI-")

    def test_code_client_genere_jamais_en_double(self, contacts, commercial):
        # 2 clients existent (CLI-0001, CLI-0002) ; un code saisi occupe le suivant
        contacts.clients.creer_client(commercial, "Hôtel Manuel", code_client="CLI-0003")
        contacts.ctrl_crm.qualifier_client(commercial, "Épicerie Test")
        codes = [c.code_client for c in contacts.crm.rechercher_contacts(commercial, statut=StatutCompte.CLIENT)]
        assert len(codes) == len(set(codes)) == 4

    def test_code_client_saisi_deja_utilise(self, contacts, commercial):
        rep = contacts.ctrl_clients.creer_client(commercial, "Autre", None)
        code = rep.donnees.code_client
        rep = contacts.ctrl_crm.qualifier_client(commercial, "Épicerie Test", code.lower())
        assert not rep.succes and "déjà utilisé" in rep.message


# ------------------------------------------------------------------ US-39
class TestUS39Historique:
    @pytest.fixture
    def client(self, app, commercial):
        app.clients.creer_client(commercial, "Client Test")
        return app

    def test_CA_39_1_ajouter_un_echange(self, client, commercial):
        client.ctrl_crm.ajouter_echange(commercial, "Client Test", datetime(2027, 1, 10),
                                        TypeInteraction.APPEL, "Demande de tarifs")
        h = client.crm.historique(commercial, "Client Test")
        assert (h[0].date_heure.date().isoformat(), h[0].resume) == ("2027-01-10", "Demande de tarifs")

    def test_CA_39_2_compte_rendu_de_rendez_vous(self, client, commercial):
        client.crm.ajouter_interlocuteur(commercial, "Client Test", "Sami Ben Ali", "sami@client.tn")
        client.crm.ajouter_echange(commercial, "Client Test", datetime(2027, 1, 15, 10),
                                   TypeInteraction.RENDEZ_VOUS, "Présentation gamme 2027", "sami@client.tn")
        h = client.crm.historique(commercial, "Client Test")
        assert h[0].type is TypeInteraction.RENDEZ_VOUS and h[0].participant.nom == "Sami Ben Ali"

    def test_CA_39_3_plus_recent_d_abord(self, client, commercial):
        client.crm.ajouter_echange(commercial, "Client Test", datetime(2027, 1, 10), TypeInteraction.APPEL, "A")
        client.crm.ajouter_echange(commercial, "Client Test", datetime(2027, 1, 15), TypeInteraction.EMAIL, "B")
        assert [i.resume for i in client.ctrl_crm.historique(commercial, "Client Test").donnees] == ["B", "A"]

    def test_CA_39_4_echange_sans_date_refuse(self, client, commercial):
        rep = client.ctrl_crm.ajouter_echange(commercial, "Client Test", None, TypeInteraction.APPEL, "x")
        assert not rep.succes and "date" in rep.message and "obligatoire" in rep.message

    def test_CA_39_4_echange_sans_contact_refuse(self, client, commercial):
        rep = client.ctrl_crm.ajouter_echange(commercial, "Inconnu", datetime(2027, 1, 1), TypeInteraction.APPEL, "x")
        assert not rep.succes and "n'existe pas" in rep.message

    def test_tache_commerciale(self, client, commercial):
        t = client.crm.creer_tache(commercial, "Client Test", "Relancer devis", datetime(2027, 2, 1))
        t.terminer()
        assert t.etat is StatutTache.TERMINEE
        with pytest.raises(ErreurMetier):
            t.terminer()
