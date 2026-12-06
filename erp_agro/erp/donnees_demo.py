"""Données de démonstration partagées (menu console et interface web).

Elles reprennent les identifiants des scénarios Gherkin de l'étape 4
(MP-PIM, LOT-MP-001, OF-SF-01, LOT-PF-002...) et racontent trois semaines
d'activité d'un atelier de sauces : réceptions, fabrications, décisions
qualité et suivi commercial. Toutes les dates sont relatives au « jour »
de l'horloge au moment du chargement.
"""
from __future__ import annotations

from datetime import datetime, time, timedelta

from .domaine import (
    CodeDevise, HorlogeFixe, Role, StadeArticle, StatutCompte, TypeConservation,
    TypeInteraction, Unite, Utilisateur,
)
from .services import DonneesFabrication, LigneConsommation

DLC, DLUO = TypeConservation.DLC, TypeConservation.DLUO
MP, SF, PF = StadeArticle.MATIERE_PREMIERE, StadeArticle.SEMI_FINI, StadeArticle.FINI


def charger_donnees_demo(app, horloge: HorlogeFixe) -> None:
    """Remonte l'horloge pour dater l'historique, puis la remet à l'instant initial."""
    origine = horloge.maintenant()
    jour = origine.date()

    def il_y_a(jours: int, h: int, m: int = 0) -> datetime:
        return datetime.combine(jour - timedelta(days=jours), time(h, m))

    def dans(jours: int):
        return jour + timedelta(days=jours)

    try:
        _historique(app, horloge, il_y_a, dans)
    finally:
        horloge.regler(origine)
    _crm(app, il_y_a)


def _historique(app, horloge, il_y_a, dans) -> None:
    admin = Utilisateur("admin", Role.ADMINISTRATEUR)
    sonia = Utilisateur("sonia", Role.RESPONSABLE_STOCKS)
    karim = Utilisateur("karim", Role.RESPONSABLE_PRODUCTION)
    leila = Utilisateur("leila", Role.RESPONSABLE_QUALITE)
    s, f, q = app.stock, app.fabrication, app.qualite

    # --- Paramétrage des articles ------------------------------------------
    horloge.regler(il_y_a(30, 9))
    for code, designation, stade, unite, par_colis in [
        ("MP-PIM", "Piment oiseau", MP, Unite.KG, None),
        ("MP-VIN", "Vinaigre blanc", MP, Unite.L, None),
        ("MP-OIG", "Oignon", MP, Unite.KG, None),
        ("MP-SEL", "Sel de mer", MP, Unite.KG, None),
        ("MP-SUC", "Sucre blanc", MP, Unite.KG, None),
        ("MP-AIL", "Ail", MP, Unite.KG, None),
        ("SF-BASE", "Base piment", SF, Unite.UNITE, None),
        ("PF-SP90", "Sauce piquante 90 g", PF, Unite.COLIS, 24),
        ("PF-CO90", "Confit d'oignon 90 g", PF, Unite.UNITE, None),
    ]:
        s.creer_article(admin, code, designation, stade, unite, par_colis)

    # --- Réceptions de matières premières (sonia) --------------------------
    def reception(instant, article, lot, qte, type_date, date_cons):
        horloge.regler(instant)
        s.receptionner_lot(sonia, article, lot, qte, None, type_date, date_cons)

    reception(il_y_a(24, 8, 15), "MP-PIM", "LOT-MP-004", 15, DLC, dans(-2))     # périmé, reste en stock
    reception(il_y_a(21, 8, 30), "MP-PIM", "LOT-MP-001", 40, DLC, dans(25))
    reception(il_y_a(21, 9, 10), "MP-VIN", "LOT-MP-007", 100, DLUO, dans(540))
    reception(il_y_a(20, 10, 0), "MP-SEL", "LOT-MP-011", 50, DLUO, dans(720))
    reception(il_y_a(18, 8, 45), "MP-OIG", "LOT-MP-020", 60, DLC, dans(5))      # périme bientôt
    reception(il_y_a(18, 9, 20), "MP-SUC", "LOT-MP-012", 50, DLUO, dans(365))
    reception(il_y_a(3, 8, 40), "MP-AIL", "LOT-MP-015", 20, DLC, dans(12))

    horloge.regler(il_y_a(21, 11, 0))
    q.liberer(leila, "LOT-MP-001", "Contrôle à réception conforme : aspect, calibre, 4 °C à cœur.")
    horloge.regler(il_y_a(21, 11, 20))
    q.liberer(leila, "LOT-MP-007", "Certificat d'analyse fournisseur conforme (acidité 8 %).")

    # --- Fabrications (karim) ----------------------------------------------
    def fabriquer(instant, of, article, lot, qte, consommations, type_date, date_cons):
        horloge.regler(instant)
        f.creer_ordre(karim, of, article)
        f.enregistrer_fabrication(karim, of, DonneesFabrication(
            lot, qte, [LigneConsommation(*c) for c in consommations], None, type_date, date_cons))

    fabriquer(il_y_a(14, 9), "OF-SF-01", "SF-BASE", "LOT-SF-010", 50, [
        ("LOT-MP-001", 3, Unite.KG), ("LOT-MP-011", 600, Unite.G)], DLC, dans(16))
    fabriquer(il_y_a(13, 10), "OF-PF-01", "PF-SP90", "LOT-PF-002", 20, [
        ("LOT-SF-010", 30, Unite.UNITE), ("LOT-MP-001", 5, Unite.KG),
        ("LOT-MP-007", 12, Unite.L)], DLUO, dans(350))
    fabriquer(il_y_a(9, 9, 30), "OF-PF-02", "PF-SP90", "LOT-PF-003", 15, [
        ("LOT-SF-010", 20, Unite.UNITE), ("LOT-MP-007", 8, Unite.L),
        ("LOT-MP-011", 400, Unite.G)], DLUO, dans(355))
    fabriquer(il_y_a(7, 8, 30), "OF-PF-03", "PF-CO90", "LOT-PF-005", 400, [
        ("LOT-MP-020", 25, Unite.KG), ("LOT-MP-012", 8, Unite.KG),
        ("LOT-MP-007", 4, Unite.L)], DLUO, dans(270))

    # --- Décisions qualité (leila) -----------------------------------------
    horloge.regler(il_y_a(12, 14, 0))
    q.bloquer(leila, "LOT-PF-002", "pH mesuré à 4,3 (limite 4,2) : contre-analyse demandée au laboratoire.")
    horloge.regler(il_y_a(10, 16, 30))
    q.liberer(leila, "LOT-PF-002", "Contre-analyse du laboratoire conforme (pH 3,9) : lot libéré.")
    horloge.regler(il_y_a(8, 15, 0))
    q.liberer(leila, "LOT-PF-003", "Contrôles libératoires conformes : pH 3,8, étanchéité, étiquetage.")
    horloge.regler(il_y_a(2, 15, 30))
    q.bloquer(leila, "LOT-MP-015", "Moisissures visibles sur plusieurs têtes d'ail au contrôle d'entrée : "
                                   "lot isolé en attente de la réponse du fournisseur.")
    # LOT-PF-005 reste « en attente » : contrôle libératoire en cours.


def _crm(app, il_y_a) -> None:
    amine = Utilisateur("amine", Role.COMMERCIAL)
    c = app.crm

    contacts = [
        ("Hôtel Les Jasmins", StatutCompte.CLIENT, "Hammamet"),
        ("Sahel Distribution Alimentaire", StatutCompte.CLIENT, "Sousse"),
        ("Restaurant Dar El Yasmine", StatutCompte.CLIENT, "Tunis"),
        ("Comptoir Méditerranée Export", StatutCompte.CLIENT, "Sfax"),
        ("Épicerie fine El Medina", StatutCompte.PROSPECT, "Nabeul"),
        ("Supérette Le Panier Frais", StatutCompte.PROSPECT, "Sfax"),
        ("Résidence Hôtelière Les Oliviers", StatutCompte.PROSPECT, "Sousse"),
        ("Café-Restaurant La Corniche", StatutCompte.PROSPECT, "Tunis"),
    ]
    for nom, statut, ville in contacts:
        c.creer_contact(amine, nom, statut, ville)

    for compte, nom, email, tel in [
        ("Hôtel Les Jasmins", "Mehdi Trabelsi", "m.trabelsi@hotel-lesjasmins.tn", "+216 72 280 114"),
        ("Hôtel Les Jasmins", "Rim Jlassi", "achats@hotel-lesjasmins.tn", "+216 72 280 100"),
        ("Sahel Distribution Alimentaire", "Nadia Gharbi", "n.gharbi@sahel-distrib.tn", "+216 73 225 640"),
        ("Sahel Distribution Alimentaire", "Walid Mansour", "logistique@sahel-distrib.tn", "+216 98 412 377"),
        ("Restaurant Dar El Yasmine", "Sofiane Ben Romdhane", "sofiane@dar-elyasmine.tn", "+216 71 563 908"),
        ("Comptoir Méditerranée Export", "Hela Kammoun", "h.kammoun@comptoir-medexport.com", "+216 74 401 552"),
        ("Épicerie fine El Medina", "Amel Bouaziz", "amel@epicerie-elmedina.tn", "+216 22 816 430"),
        ("Supérette Le Panier Frais", "Fathi Chaabane", "f.chaabane@lepanierfrais.tn", None),
        ("Café-Restaurant La Corniche", "Yassine Hammami", "contact@lacorniche-tunis.tn", "+216 55 307 291"),
    ]:
        c.ajouter_interlocuteur(amine, compte, nom, email, tel)

    for compte, quand, type_, resume, email in [
        ("Hôtel Les Jasmins", il_y_a(20, 11), TypeInteraction.VISITE,
         "Dégustation de la sauce piquante et du confit d'oignon avec le chef ; intérêt pour le "
         "format 90 g au buffet et en room service.", "m.trabelsi@hotel-lesjasmins.tn"),
        ("Hôtel Les Jasmins", il_y_a(15, 9, 30), TypeInteraction.EMAIL,
         "Envoi de la grille tarifaire 2027 et des fiches techniques (allergènes, conservation).",
         "achats@hotel-lesjasmins.tn"),
        ("Hôtel Les Jasmins", il_y_a(4, 10, 15), TypeInteraction.APPEL,
         "Commande de 10 colis de sauce piquante pour la saison des séminaires ; livraison "
         "souhaitée sous 10 jours.", "achats@hotel-lesjasmins.tn"),
        ("Sahel Distribution Alimentaire", il_y_a(18, 14), TypeInteraction.RENDEZ_VOUS,
         "Négociation annuelle : remise de 5 % au-delà de 50 colis, paiement à 60 jours fin de mois.",
         "n.gharbi@sahel-distrib.tn"),
        ("Sahel Distribution Alimentaire", il_y_a(11, 16), TypeInteraction.EMAIL,
         "Confirmation du référencement de la sauce piquante dans 12 points de vente du Sahel.",
         "n.gharbi@sahel-distrib.tn"),
        ("Sahel Distribution Alimentaire", il_y_a(6, 8, 45), TypeInteraction.APPEL,
         "Planification des livraisons du mois : deux tournées par semaine vers l'entrepôt de Sousse.",
         "logistique@sahel-distrib.tn"),
        ("Restaurant Dar El Yasmine", il_y_a(9, 15), TypeInteraction.APPEL,
         "Bon retour des clients sur la sauce piquante ; demande un format 250 g à étudier avec la production.",
         "sofiane@dar-elyasmine.tn"),
        ("Comptoir Méditerranée Export", il_y_a(12, 10), TypeInteraction.EMAIL,
         "Demande d'échantillons pour un importateur à Marseille ; prix export en EUR, départ usine.",
         "h.kammoun@comptoir-medexport.com"),
        ("Comptoir Méditerranée Export", il_y_a(5, 11, 30), TypeInteraction.RENDEZ_VOUS,
         "Visite de l'atelier et validation du cahier des charges export (étiquetage bilingue).",
         "h.kammoun@comptoir-medexport.com"),
        ("Épicerie fine El Medina", il_y_a(10, 17), TypeInteraction.VISITE,
         "Présentation de la gamme en boutique ; la gérante souhaite tester 2 colis en dépôt-vente.",
         "amel@epicerie-elmedina.tn"),
        ("Épicerie fine El Medina", il_y_a(3, 9, 15), TypeInteraction.APPEL,
         "Relance : accord de principe, attend nos conditions de paiement pour passer commande.",
         "amel@epicerie-elmedina.tn"),
        ("Supérette Le Panier Frais", il_y_a(8, 14, 30), TypeInteraction.EMAIL,
         "Premier contact après le salon de Sfax ; envoi du catalogue et des prix indicatifs.",
         "f.chaabane@lepanierfrais.tn"),
        ("Café-Restaurant La Corniche", il_y_a(1, 12), TypeInteraction.APPEL,
         "Appel entrant : recherche une sauce piquante artisanale pour ses sandwichs, rendez-vous à fixer.",
         "contact@lacorniche-tunis.tn"),
    ]:
        c.ajouter_echange(amine, compte, quand, type_, resume, email)

    for compte, article, prix, devise in [
        ("Hôtel Les Jasmins", "PF-SP90", "4.350", CodeDevise.TND),
        ("Hôtel Les Jasmins", "PF-CO90", "5.200", CodeDevise.TND),
        ("Sahel Distribution Alimentaire", "PF-SP90", "3.900", CodeDevise.TND),
        ("Sahel Distribution Alimentaire", "PF-CO90", "4.600", CodeDevise.TND),
        ("Restaurant Dar El Yasmine", "PF-SP90", "4.500", CodeDevise.TND),
        ("Comptoir Méditerranée Export", "PF-SP90", "1.350", CodeDevise.EUR),
        ("Comptoir Méditerranée Export", "PF-CO90", "1.600", CodeDevise.EUR),
    ]:
        app.clients.definir_tarif(amine, compte, article, prix, devise)
