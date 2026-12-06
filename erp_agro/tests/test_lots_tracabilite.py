"""Scénarios Gherkin US-20, US-22, US-24, US-23, US-25 (étape 4) automatisés."""
from datetime import date, datetime
from decimal import Decimal

import pytest

from erp.domaine import (
    AccesRefuse, ElementDejaExistant, ElementIntrouvable, ErreurMetier, ErreurValidation,
    StadeArticle, StatutLot, TypeConservation, Unite,
)
from erp.services import DonneesFabrication, LigneConsommation


def produire(app, user, of, numero_lot, quantite, consommations, unite=None):
    return app.fabrication.enregistrer_fabrication(
        user, of, DonneesFabrication(numero_lot, quantite, consommations, unite=unite))


@pytest.fixture
def matieres(app, catalogue, resp_stocks):
    app.stock.receptionner_lot(resp_stocks, "Piment oiseau", "LOT-MP-001", 40)
    app.stock.receptionner_lot(resp_stocks, "Vinaigre blanc", "LOT-MP-007", 100)
    return app


# ------------------------------------------------------------------ US-20
class TestUS20Articles:
    @pytest.mark.parametrize("designation,unite", [("Sauce piquante 90 g", Unite.COLIS),
                                                   ("Confit d'oignon 90 g", Unite.UNITE)])
    def test_CA_20_1_article_avec_unite_de_gestion(self, catalogue, designation, unite):
        assert catalogue.article(designation).unite_stock is unite

    def test_CA_20_1_refuse_un_fini_gere_en_kg(self, app, resp_stocks):
        with pytest.raises(ErreurValidation):
            app.stock.creer_article(resp_stocks, "PF-X", "Produit X", StadeArticle.FINI, Unite.KG)

    def test_CA_20_2_et_20_3_stock_puis_entree_de_production(self, matieres, resp_production):
        app = matieres
        app.fabrication.creer_ordre(resp_production, "OF-001", "PF-SP90")
        produire(app, resp_production, "OF-001", "LOT-PF-A", 12, [LigneConsommation("LOT-MP-001", 2, Unite.KG)])
        assert app.ctrl_stock.consulter_stock("Sauce piquante 90 g").message == "12 colis"
        produire(app, resp_production, "OF-001", "LOT-PF-B", 10, [LigneConsommation("LOT-MP-001", 2, Unite.KG)])
        assert app.stock.consulter_stock("Sauce piquante 90 g") == (Decimal("22"), Unite.COLIS)


# ------------------------------------------------------------------ US-22
class TestUS22Lots:
    def test_CA_22_1_lot_cree_a_la_reception(self, matieres):
        fiche = matieres.stock.consulter_lot("LOT-MP-001")
        assert (fiche.article, fiche.quantite, fiche.unite) == ("Piment oiseau", Decimal("40"), Unite.KG)

    def test_CA_22_2_lot_cree_a_la_fin_d_un_OF(self, matieres, resp_production):
        app = matieres
        app.fabrication.creer_ordre(resp_production, "OF-001", "PF-SP90")
        # 480 unités = 20 colis de 24 (conversion colis/unité : point à valider)
        produire(app, resp_production, "OF-001", "LOT-PF-001", 480,
                 [LigneConsommation("LOT-MP-001", 5, Unite.KG)], unite=Unite.UNITE)
        fiche = app.stock.consulter_lot("LOT-PF-001")
        assert fiche.quantite == 20 and fiche.unite is Unite.COLIS
        assert fiche.origine_of == "OF-001"

    def test_CA_22_3_numero_deja_utilise_pour_l_article(self, matieres, resp_stocks):
        with pytest.raises(ElementDejaExistant, match="existe déjà"):
            matieres.stock.receptionner_lot(resp_stocks, "Piment oiseau", "LOT-MP-001", 10)

    def test_CA_22_3_meme_numero_autorise_pour_un_autre_article(self, matieres, resp_stocks):
        matieres.stock.receptionner_lot(resp_stocks, "Vinaigre blanc", "LOT-MP-001", 10)
        with pytest.raises(ErreurValidation, match="précisez l'article"):
            matieres.stock.trouver_lot("LOT-MP-001")
        assert matieres.stock.trouver_lot("LOT-MP-001", "MP-VIN").article.code == "MP-VIN"

    def test_CA_22_4_consulter_un_lot(self, matieres):
        rep = matieres.ctrl_stock.consulter_lot("LOT-MP-007")
        assert rep.succes and "Vinaigre blanc" in rep.message and "100 L" in rep.message

    def test_fabrication_atomique_si_stock_insuffisant(self, matieres, resp_production):
        app = matieres
        app.fabrication.creer_ordre(resp_production, "OF-001", "PF-SP90")
        with pytest.raises(ErreurMetier, match="Stock insuffisant"):
            produire(app, resp_production, "OF-001", "LOT-PF-X", 5, [
                LigneConsommation("LOT-MP-007", 10, Unite.L),
                LigneConsommation("LOT-MP-001", 41, Unite.KG)])
        assert app.stock.trouver_lot("LOT-MP-007").stock_physique == 100   # rien n'a bougé
        with pytest.raises(ElementIntrouvable):
            app.stock.trouver_lot("LOT-PF-X")

    def test_saisie_en_grammes_convertie_en_kg(self, matieres, resp_production):
        app = matieres
        app.fabrication.creer_ordre(resp_production, "OF-001", "PF-SP90")
        produire(app, resp_production, "OF-001", "LOT-PF-G", 1, [LigneConsommation("LOT-MP-001", 500, Unite.G)])
        assert app.stock.trouver_lot("LOT-MP-001").stock_physique == Decimal("39.5")


# ------------------------------------------------------------------ US-24
class TestUS24DatesConservation:
    @pytest.fixture
    def lot_pf(self, matieres, resp_production):
        matieres.fabrication.creer_ordre(resp_production, "OF-001", "PF-SP90")
        produire(matieres, resp_production, "OF-001", "LOT-PF-001", 10, [LigneConsommation("LOT-MP-001", 1, Unite.KG)])
        return matieres

    def test_CA_24_1_et_24_2_renseigner_une_DLUO(self, lot_pf, resp_stocks):
        rep = lot_pf.ctrl_stock.definir_date(resp_stocks, "LOT-PF-001", "DLUO", date(2029, 1, 20))
        assert rep.succes
        assert "DLUO 20/01/2029" in lot_pf.ctrl_stock.consulter_lot("LOT-PF-001").message

    def test_CA_24_3_date_anterieure_a_la_creation(self, lot_pf, resp_stocks):
        rep = lot_pf.ctrl_stock.definir_date(resp_stocks, "LOT-PF-001", "DLUO", date(2027, 1, 19))
        assert not rep.succes and "antérieure à la création" in rep.message

    def test_CA_24_4_lot_perime(self, lot_pf, resp_stocks, horloge):
        lot_pf.stock.definir_date_conservation(resp_stocks, "LOT-PF-001", TypeConservation.DLUO, date(2029, 1, 20))
        horloge.regler(datetime(2029, 1, 20, 18))
        assert not lot_pf.stock.consulter_lot("LOT-PF-001").perime
        horloge.regler(datetime(2029, 1, 21, 8))
        assert lot_pf.stock.consulter_lot("LOT-PF-001").perime
        assert [l.numero for l in lot_pf.stock.lots_perimes()] == ["LOT-PF-001"]


# ------------------------------------------------------------------ US-23
class TestUS23Tracabilite:
    def test_CA_23_1_lots_de_matieres_d_un_lot_fini(self, matieres, resp_production, resp_qualite):
        app = matieres
        app.fabrication.creer_ordre(resp_production, "OF-001", "PF-SP90")
        produire(app, resp_production, "OF-001", "LOT-PF-001", 20, [
            LigneConsommation("LOT-MP-001", 5, Unite.KG), LigneConsommation("LOT-MP-007", 12, Unite.L)])
        mp = app.tracabilite.retracer_origines(resp_qualite, "LOT-PF-001").matieres_premieres()
        assert {(l.composant.numero, l.quantite, l.unite) for l in mp} == {
            ("LOT-MP-001", Decimal(5), Unite.KG), ("LOT-MP-007", Decimal(12), Unite.L)}

    def test_CA_23_2_a_travers_un_semi_fini(self, matieres, resp_production, resp_qualite):
        app = matieres
        app.fabrication.creer_ordre(resp_production, "OF-SF", "SF-BASE")
        produire(app, resp_production, "OF-SF", "LOT-SF-010", 50, [LigneConsommation("LOT-MP-001", 3, Unite.KG)])
        app.fabrication.creer_ordre(resp_production, "OF-PF", "PF-SP90")
        produire(app, resp_production, "OF-PF", "LOT-PF-002", 10, [LigneConsommation("LOT-SF-010", 50, Unite.UNITE)])
        graphe = app.tracabilite.retracer_origines(resp_qualite, "LOT-PF-002")
        assert [l.composant.numero for l in graphe.matieres_premieres()] == ["LOT-MP-001"]
        assert {l.numero for l in graphe.lots} == {"LOT-PF-002", "LOT-SF-010", "LOT-MP-001"}

    def test_CA_23_3_lot_inconnu(self, matieres, resp_qualite):
        rep = matieres.ctrl_qualite.rechercher_tracabilite(resp_qualite, "LOT-INCONNU")
        assert not rep.succes and rep.donnees is None
        assert "n'existe pas" in rep.message


# ------------------------------------------------------------------ US-25
class TestUS25BlocageLiberation:
    def test_CA_25_1_et_25_4_bloquer_puis_liberer(self, matieres, resp_qualite, horloge):
        app = matieres
        assert app.ctrl_qualite.bloquer(resp_qualite, "LOT-MP-001", "Suspicion aflatoxines").succes
        lot = app.stock.trouver_lot("LOT-MP-001")
        assert lot.statut_qualite is StatutLot.BLOQUE
        decision = lot.decisions[-1]
        assert decision.auteur_id == resp_qualite.id and decision.date_heure == horloge.maintenant()
        assert app.ctrl_qualite.liberer(resp_qualite, "LOT-MP-001").succes
        assert lot.statut_qualite is StatutLot.LIBERE

    def test_CA_25_2_pesee_refusee_sur_lot_bloque(self, matieres, resp_qualite, resp_production, operateur):
        app = matieres
        app.qualite.bloquer(resp_qualite, "LOT-MP-001", "Analyse en cours")
        app.fabrication.creer_ordre(resp_production, "OF-001", "PF-SP90")
        rep = app.ctrl_stock.enregistrer_fabrication(
            operateur, "OF-001", DonneesFabrication("LOT-PF-001", 5, [LigneConsommation("LOT-MP-001", 5, Unite.KG)]))
        assert not rep.succes and "bloqué" in rep.message

    def test_CA_25_3_blocage_refuse_a_un_commercial(self, matieres, commercial):
        rep = matieres.ctrl_qualite.bloquer(commercial, "LOT-MP-001", "test")
        assert not rep.succes and "Accès refusé" in rep.message
        assert matieres.stock.trouver_lot("LOT-MP-001").statut_qualite is StatutLot.EN_ATTENTE

    def test_lot_perime_inutilisable_en_fabrication(self, matieres, resp_stocks, resp_production, horloge):
        app = matieres
        app.stock.definir_date_conservation(resp_stocks, "LOT-MP-001", TypeConservation.DLC, date(2027, 2, 1))
        horloge.regler(datetime(2027, 2, 2))
        app.fabrication.creer_ordre(resp_production, "OF-001", "PF-SP90")
        with pytest.raises(ErreurMetier, match="périmé"):
            produire(app, resp_production, "OF-001", "LOT-PF-001", 5, [LigneConsommation("LOT-MP-001", 1, Unite.KG)])


# ------------------------------------------------- rappel, auteur, aides UI
class TestTracabiliteDescendanteEtAides:
    @pytest.fixture
    def deux_niveaux(self, matieres, resp_production):
        app = matieres
        app.fabrication.creer_ordre(resp_production, "OF-SF", "SF-BASE")
        produire(app, resp_production, "OF-SF", "LOT-SF-010", 50, [LigneConsommation("LOT-MP-001", 3, Unite.KG)])
        app.fabrication.creer_ordre(resp_production, "OF-PF", "PF-SP90")
        produire(app, resp_production, "OF-PF", "LOT-PF-002", 10, [LigneConsommation("LOT-SF-010", 50, Unite.UNITE)])
        produire(app, resp_production, "OF-PF", "LOT-PF-003", 5, [LigneConsommation("LOT-MP-001", 2, Unite.KG)])
        return app

    def test_lots_finis_utilisant_une_matiere_direct_et_via_semi_fini(self, deux_niveaux, resp_qualite):
        rep = deux_niveaux.ctrl_qualite.retracer_utilisations(resp_qualite, "LOT-MP-001")
        assert rep.succes and "2 lot(s) fini(s)" in rep.message
        assert {l.composant.numero for l in rep.donnees.produits_finis()} == {"LOT-PF-002", "LOT-PF-003"}
        profondeurs = {l.composant.numero: l.profondeur for l in rep.donnees.liens}
        assert profondeurs == {"LOT-SF-010": 1, "LOT-PF-002": 2, "LOT-PF-003": 1}

    def test_lot_non_utilise(self, matieres, resp_qualite):
        assert matieres.tracabilite.retracer_utilisations(resp_qualite, "LOT-MP-007").liens == []

    def test_utilisations_refusees_sans_droit(self, deux_niveaux, commercial):
        assert not deux_niveaux.ctrl_qualite.retracer_utilisations(commercial, "LOT-MP-001").succes

    def test_decision_garde_le_nom_de_l_auteur(self, matieres, resp_qualite):
        matieres.qualite.bloquer(resp_qualite, "LOT-MP-001", "Analyse en cours")
        assert matieres.stock.trouver_lot("LOT-MP-001").decisions[-1].auteur == "qualite1"

    def test_lots_utilisables_et_bientot_perimes(self, matieres, resp_stocks, resp_qualite):
        app = matieres
        app.stock.definir_date_conservation(resp_stocks, "LOT-MP-007", TypeConservation.DLC, date(2027, 1, 25))
        app.qualite.bloquer(resp_qualite, "LOT-MP-001", "Analyse en cours")
        assert [l.numero for l in app.stock.lots_utilisables()] == ["LOT-MP-007"]
        assert [l.numero for l in app.stock.lots_bientot_perimes(7)] == ["LOT-MP-007"]
        assert app.stock.lots_bientot_perimes(3) == []

    def test_activite_recente_du_plus_recent_au_plus_ancien(self, matieres, resp_qualite, horloge):
        horloge.regler(datetime(2027, 1, 21, 9))
        matieres.qualite.bloquer(resp_qualite, "LOT-MP-001", "Analyse en cours")
        activite = matieres.stock.activite_recente(2)
        assert activite[0].type == "blocage" and "qualite1" in activite[0].detail
        assert len(activite) == 2
