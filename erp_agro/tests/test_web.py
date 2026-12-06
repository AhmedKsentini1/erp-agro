"""IHM web : chaque page répond pour chaque rôle, les droits se voient à l'écran et restent vérifiés."""
from decimal import Decimal

import pytest

from erp.domaine import Role, StatutLot
from web import serveur


@pytest.fixture
def client():
    serveur.web.config["TESTING"] = True
    return serveur.web.test_client()


def connecter(client, role: Role, identifiant: str = ""):
    client.post("/", data={"role": role.name, "identifiant": identifiant})
    client.post("/reinitialiser")  # données de démo neuves pour chaque test


def lot(numero: str):
    return next(l for l in serveur.erp.stock.lister_lots() if l.numero == numero)


@pytest.mark.parametrize("role", list(Role))
def test_toutes_les_pages_repondent_pour_chaque_role(client, role):
    connecter(client, role)
    contact = serveur.erp.crm.compte("Hôtel Les Jasmins")
    pages = ["/tableau-de-bord", "/crm", f"/crm/contacts/{contact.id}", "/stock", "/production", "/qualite",
             "/qualite?lot=LOT-PF-002", "/qualite?lot=LOT-MP-001&sens=aval"]
    pages += [f"/lots/{l.id}" for l in serveur.erp.stock.lister_lots()]
    for page in pages:
        assert client.get(page).status_code == 200, page


def test_role_inconnu_refuse_sans_erreur_500(client):
    rep = client.post("/", data={"role": "PIRATE"})
    assert rep.status_code == 200
    assert "Choisissez un rôle" in rep.get_data(as_text=True)


def test_blocage_par_formulaire_montre_auteur_et_lots_impactes(client):
    connecter(client, Role.RESPONSABLE_QUALITE, "nadia")
    mp = lot("LOT-MP-001")
    client.post(f"/lots/{mp.id}/decision", data={"action": "bloquer", "motif": "Résidus de pesticides"})
    assert mp.statut_qualite is StatutLot.BLOQUE
    page = client.get(f"/lots/{mp.id}").get_data(as_text=True)
    assert "nadia" in page and "Résidus de pesticides" in page
    assert "finis impactés" in page and "LOT-PF-002" in page


def test_lot_bloque_propose_en_production_avec_sa_raison(client):
    connecter(client, Role.ADMINISTRATEUR)
    mp = lot("LOT-MP-001")
    client.post(f"/lots/{mp.id}/decision", data={"action": "bloquer", "motif": "rappel"})
    page = client.get("/production").get_data(as_text=True)
    refus = page.split("Non utilisables (refus attendu)")[1]
    assert f'value="{mp.id}"' in refus and "— bloqué" in refus
    assert "LOT-PF-002" not in page.split("Lots utilisables")[1].split("</select>")[0]  # pas de produit fini
    rep = client.post("/production/fabrications", follow_redirects=True, data={
        "of": "OF-PF-01", "numero_lot": "LOT-PF-098", "quantite": "1", "unite": "",
        "c_lot": [str(mp.id)], "c_qte": ["1"], "c_unite": [""]})
    assert "est bloqué" in rep.get_data(as_text=True)


def test_commercial_voit_le_verrou_et_le_serveur_refuse(client):
    connecter(client, Role.COMMERCIAL)
    mp = lot("LOT-MP-001")
    page = client.get(f"/lots/{mp.id}").get_data(as_text=True)
    assert "Réservé à" in page and "responsable qualité" in page
    client.post(f"/lots/{mp.id}/decision", data={"action": "bloquer", "motif": "essai"})
    assert mp.statut_qualite is not StatutLot.BLOQUE


def test_fabrication_par_identifiant_de_lot(client):
    connecter(client, Role.RESPONSABLE_PRODUCTION)
    vinaigre = lot("LOT-MP-007")
    client.post("/production/fabrications", data={
        "of": "OF-PF-01", "numero_lot": "LOT-PF-099", "quantite": "1", "unite": "",
        "c_lot": [str(vinaigre.id), ""], "c_qte": ["2", ""], "c_unite": ["", ""]})
    produit = lot("LOT-PF-099")
    assert produit.fabrication.consommations[0].lot is vinaigre


def test_filtre_qte():
    assert serveur.qte(Decimal("1234567")) == "1234567"
    assert serveur.qte(Decimal("4.350")) == "4.35"
    assert serveur.qte(Decimal("0.000")) == "0"
