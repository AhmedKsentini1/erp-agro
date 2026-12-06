"""Démo en console : parcourt les 3 modules à travers les contrôleurs (comme l'IHM).

    python demo.py
"""
from datetime import date, datetime

from erp import construire_application
from erp.domaine import HorlogeFixe, Role, StadeArticle, TypeInteraction, Unite, Utilisateur
from erp.services import DonneesFabrication, LigneConsommation


def titre(t: str) -> None:
    print(f"\n{'=' * 70}\n{t}\n{'=' * 70}")


def afficher(rep) -> None:
    print(("  ✔ " if rep.succes else "  ✘ ") + rep.message.replace("\n", "\n    "))


horloge = HorlogeFixe(datetime(2027, 1, 20, 9, 0))
app = construire_application(horloge)
commercial = Utilisateur("amine", Role.COMMERCIAL)
stocks = Utilisateur("sonia", Role.RESPONSABLE_STOCKS)
prod = Utilisateur("karim", Role.RESPONSABLE_PRODUCTION)
qualite = Utilisateur("leila", Role.RESPONSABLE_QUALITE)

titre("1. Articles et lots de matières (US-20, US-22)")
app.stock.creer_article(stocks, "MP-PIM", "Piment oiseau", StadeArticle.MATIERE_PREMIERE, Unite.KG)
app.stock.creer_article(stocks, "MP-VIN", "Vinaigre blanc", StadeArticle.MATIERE_PREMIERE, Unite.L)
app.stock.creer_article(stocks, "SF-BASE", "Base piment", StadeArticle.SEMI_FINI, Unite.UNITE)
app.stock.creer_article(stocks, "PF-SP90", "Sauce piquante 90 g", StadeArticle.FINI, Unite.COLIS, 24)
afficher(app.ctrl_stock.receptionner(stocks, "MP-PIM", "LOT-MP-001", 40))
afficher(app.ctrl_stock.receptionner(stocks, "MP-VIN", "LOT-MP-007", 100))
afficher(app.ctrl_stock.receptionner(stocks, "MP-PIM", "LOT-MP-001", 10))  # doublon refusé

titre("2. Fabrication semi-fini puis fini (traçabilité à 2 niveaux)")
app.fabrication.creer_ordre(prod, "OF-SF-01", "SF-BASE")
afficher(app.ctrl_stock.enregistrer_fabrication(prod, "OF-SF-01", DonneesFabrication(
    "LOT-SF-010", 50, [LigneConsommation("LOT-MP-001", 3, Unite.KG)])))
app.fabrication.creer_ordre(prod, "OF-PF-01", "PF-SP90")
afficher(app.ctrl_stock.enregistrer_fabrication(prod, "OF-PF-01", DonneesFabrication(
    "LOT-PF-002", 480, unite=Unite.UNITE, consommations=[
        LigneConsommation("LOT-SF-010", 50, Unite.UNITE),
        LigneConsommation("LOT-MP-001", 5, Unite.KG),
        LigneConsommation("LOT-MP-007", 12000, Unite.ML)])))
afficher(app.ctrl_stock.consulter_stock("Sauce piquante 90 g"))
afficher(app.ctrl_stock.definir_date(stocks, "LOT-PF-002", "DLUO", date(2029, 1, 20)))
afficher(app.ctrl_stock.consulter_lot("LOT-PF-002"))

titre("3. Traçabilité ascendante (US-23)")
afficher(app.ctrl_qualite.rechercher_tracabilite(qualite, "LOT-PF-002"))
afficher(app.ctrl_qualite.rechercher_tracabilite(qualite, "LOT-INCONNU"))

titre("4. Blocage / libération (US-25)")
afficher(app.ctrl_qualite.bloquer(commercial, "LOT-MP-001", "test"))  # rôle refusé
afficher(app.ctrl_qualite.bloquer(qualite, "LOT-MP-001", "Suspicion de contamination"))
afficher(app.ctrl_stock.enregistrer_fabrication(prod, "OF-SF-01", DonneesFabrication(
    "LOT-SF-011", 10, [LigneConsommation("LOT-MP-001", 1, Unite.KG)])))
afficher(app.ctrl_qualite.liberer(qualite, "LOT-MP-001", "Analyse conforme"))

titre("5. CRM : contacts, recherche, historique (US-38, US-39)")
afficher(app.ctrl_crm.creer_contact(commercial, "Épicerie Test", "prospect", "Sousse"))
afficher(app.ctrl_crm.creer_contact(commercial, "Boutique Test", "client", "Tunis"))
afficher(app.ctrl_crm.rechercher(commercial, type_="client", ville="Tunis"))
afficher(app.ctrl_crm.rechercher(commercial, type_="prospect", ville="Tunis"))
afficher(app.ctrl_crm.ajouter_echange(commercial, "Boutique Test", datetime(2027, 1, 10), TypeInteraction.APPEL, "Demande de tarifs"))
afficher(app.ctrl_crm.ajouter_echange(commercial, "Boutique Test", datetime(2027, 1, 15), TypeInteraction.RENDEZ_VOUS, "Présentation gamme"))
afficher(app.ctrl_crm.ajouter_echange(commercial, "Boutique Test", None, TypeInteraction.APPEL, "sans date"))
for e in app.crm.historique(commercial, "Boutique Test"):
    print(f"    {e.date_heure:%d/%m/%Y}  {e.type.value:<28} {e.resume}")

titre("6. Clients et tarifs (US-33)")
afficher(app.ctrl_clients.definir_tarif(commercial, "Boutique Test", "PF-SP90", "4,20", "EUR"))
afficher(app.ctrl_clients.definir_tarif(commercial, "Boutique Test", "PF-SP90", 4.50, "EUR"))
afficher(app.ctrl_clients.definir_tarif(commercial, "Boutique Test", "PF-SP90", -1, "EUR"))
afficher(app.ctrl_clients.definir_tarif(commercial, "Épicerie Test", "PF-SP90", 3))
afficher(app.ctrl_crm.qualifier_client(commercial, "Épicerie Test"))
afficher(app.ctrl_clients.definir_tarif(commercial, "Épicerie Test", "PF-SP90", 3))
