"""IHM en console : menu interactif pour tester le prototype ERP.

    python menu.py

L'IHM ne contient aucune règle métier : elle lit les saisies, appelle les
contrôleurs et affiche leur Reponse (comme l'« Écran » des diagrammes de séquence).
"""
from __future__ import annotations

from datetime import date, datetime

from erp import construire_application
from erp.donnees_demo import charger_donnees_demo
from erp.domaine import (
    HorlogeFixe, Role, StadeArticle, StatutCompte, TypeInteraction, Unite, Utilisateur,
)
from erp.services import DonneesFabrication, LigneConsommation

# --------------------------------------------------------------------------- #
# Saisie et affichage
# --------------------------------------------------------------------------- #


def afficher(rep) -> None:
    symbole = "✔" if rep.succes else "✘"
    print(f"\n  {symbole} " + rep.message.replace("\n", "\n    "))


def demander(libelle: str, defaut: str | None = None, obligatoire: bool = True) -> str | None:
    suffixe = f" [{defaut}]" if defaut else ""
    while True:
        valeur = input(f"  {libelle}{suffixe} : ").strip()
        if not valeur and defaut is not None:
            return defaut
        if valeur or not obligatoire:
            return valeur or None
        print("    Ce champ est obligatoire.")


def choisir(libelle: str, options: list, nom=str, facultatif: bool = False):
    """Affiche une liste numérotée et renvoie l'option choisie (ou None si facultatif)."""
    print(f"  {libelle} :")
    for i, opt in enumerate(options, 1):
        print(f"    {i}. {nom(opt)}")
    if facultatif:
        print("    (Entrée = aucun)")
    while True:
        saisie = input("  Votre choix : ").strip()
        if not saisie and facultatif:
            return None
        if saisie.isdigit() and 1 <= int(saisie) <= len(options):
            return options[int(saisie) - 1]
        print("    Choix invalide.")


def demander_date(libelle: str, obligatoire: bool = True) -> date | None:
    while True:
        saisie = input(f"  {libelle} (jj/mm/aaaa) : ").strip()
        if not saisie:
            if obligatoire:
                print("    Date obligatoire.")
                continue
            return None
        try:
            return datetime.strptime(saisie, "%d/%m/%Y").date()
        except ValueError:
            print("    Format attendu : jj/mm/aaaa.")


def demander_nombre(libelle: str) -> str:
    return demander(libelle).replace(",", ".")


def choisir_unite(defaut: Unite | None = None) -> Unite:
    unites = list(Unite)
    if defaut:
        print(f"  Unité (Entrée = {defaut}) :")
        for i, u in enumerate(unites, 1):
            print(f"    {i}. {u}")
        saisie = input("  Votre choix : ").strip()
        if not saisie:
            return defaut
        if saisie.isdigit() and 1 <= int(saisie) <= len(unites):
            return unites[int(saisie) - 1]
        print("    Choix invalide, unité par défaut utilisée.")
        return defaut
    return choisir("Unité", unites)


# --------------------------------------------------------------------------- #
# Actions du menu
# --------------------------------------------------------------------------- #


class Console:
    def __init__(self):
        self.horloge = HorlogeFixe(datetime.now().replace(second=0, microsecond=0))
        self.app = construire_application(self.horloge)
        charger_donnees_demo(self.app, self.horloge)
        self.utilisateur: Utilisateur | None = None

    # -------------------------------------------------------- session
    def connexion(self) -> None:
        print("\n=== Connexion (simulée) ===")
        role = choisir("Choisissez votre rôle", list(Role), nom=lambda r: r.value)
        nom = demander("Identifiant", defaut=role.name.lower())
        self.utilisateur = Utilisateur(nom, role)
        print(f"\n  Connecté : {nom} ({role.value})")

    def changer_date(self) -> None:
        jour = demander_date("Nouvelle date du jour")
        self.horloge.regler(datetime.combine(jour, datetime.now().time()).replace(second=0, microsecond=0))
        print(f"\n  ✔ Date du jour : {self.horloge.aujourd_hui():%d/%m/%Y}")

    # ------------------------------------------------------------ CRM
    def creer_contact(self):
        nom = demander("Nom")
        type_ = choisir("Type", ["prospect", "client"])
        ville = demander("Ville", obligatoire=False)
        afficher(self.app.ctrl_crm.creer_contact(self.utilisateur, nom, type_, ville))

    def rechercher_contacts(self):
        print("  (laissez vide un critère pour l'ignorer)")
        nom = demander("Nom contient", obligatoire=False)
        type_ = choisir("Type", ["prospect", "client"], facultatif=True)
        ville = demander("Ville", obligatoire=False)
        rep = self.app.ctrl_crm.rechercher(self.utilisateur, nom=nom, type_=type_, ville=ville)
        afficher(rep)
        for c in rep.donnees or []:
            code = f"  [{c.code_client}]" if c.code_client else ""
            print(f"    - {c.nom:<20} {c.statut.value:<9} {c.ville or '':<10}{code}")

    def ajouter_echange(self):
        compte = demander("Nom du contact")
        jour = demander_date("Date de l'échange (Entrée = sans date)", obligatoire=False)
        type_ = choisir("Type d'échange", list(TypeInteraction), nom=lambda t: t.value)
        resume = demander("Résumé / compte rendu")
        email = demander("E-mail de l'interlocuteur présent", obligatoire=False)
        quand = datetime.combine(jour, datetime.min.time()) if jour else None
        afficher(self.app.ctrl_crm.ajouter_echange(self.utilisateur, compte, quand, type_, resume, email))

    def historique(self):
        compte = demander("Nom du contact")
        rep = self.app.ctrl_crm.historique(self.utilisateur, compte)
        afficher(rep)
        for e in rep.donnees or []:
            qui = f" (avec {e.participant.nom})" if e.participant else ""
            print(f"    {e.date_heure:%d/%m/%Y}  {e.type.value:<28} {e.resume}{qui}")

    def qualifier(self):
        compte = demander("Nom du prospect")
        code = demander("Code client (Entrée = automatique)", obligatoire=False)
        afficher(self.app.ctrl_crm.qualifier_client(self.utilisateur, compte, code))

    def ajouter_interlocuteur(self):
        compte = demander("Nom du contact (organisation)")
        nom = demander("Nom de l'interlocuteur")
        email = demander("E-mail")
        tel = demander("Téléphone", obligatoire=False)
        try:
            i = self.app.crm.ajouter_interlocuteur(self.utilisateur, compte, nom, email, tel)
            print(f"\n  ✔ Interlocuteur « {i.nom} » ajouté.")
        except Exception as e:  # l'IHM affiche le message métier
            print(f"\n  ✘ {e}")

    # ------------------------------------------------- clients et tarifs
    def creer_client(self):
        nom = demander("Nom du client")
        ville = demander("Ville", obligatoire=False)
        afficher(self.app.ctrl_clients.creer_client(self.utilisateur, nom, ville))

    def definir_tarif(self):
        client = demander("Nom du client")
        article = self._choisir_article(stades=(StadeArticle.FINI, StadeArticle.SEMI_FINI))
        prix = demander_nombre("Prix unitaire")
        devise = choisir("Devise", ["TND", "EUR", "USD"])
        afficher(self.app.ctrl_clients.definir_tarif(self.utilisateur, client, article.code, prix, devise))

    def tarifs_client(self):
        client = demander("Nom du client")
        try:
            tarifs = self.app.clients.tarifs_du_client(client)
        except Exception as e:
            print(f"\n  ✘ {e}")
            return
        if not tarifs:
            print("\n  Aucun tarif pour ce client.")
        for t in tarifs:
            print(f"    - {t.article.designation:<25} {t.prix_unitaire.normalize():f} {t.devise.value}")

    # ---------------------------------------------- articles et lots
    def _choisir_article(self, stades=None):
        articles = [a for a in self.app.stock.lister_articles() if not stades or a.stade in stades]
        return choisir("Article", articles, nom=lambda a: f"{a.code:<8} {a.designation} ({a.stade.value})")

    def lister_articles(self):
        print()
        for a in self.app.stock.lister_articles():
            print(f"    {a.code:<8} {a.designation:<24} {a.stade.value:<17} "
                  f"stock : {a.stock_physique.normalize():f} {a.unite_stock}")

    def creer_article(self):
        code = demander("Code")
        designation = demander("Désignation")
        stade = choisir("Stade", list(StadeArticle), nom=lambda s: s.value)
        unite = choisir_unite()
        par_colis = None
        if unite is Unite.COLIS:
            par_colis = int(demander("Nombre d'unités par colis"))
        try:
            a = self.app.stock.creer_article(self.utilisateur, code, designation, stade, unite, par_colis)
            print(f"\n  ✔ Article « {a} » créé.")
        except Exception as e:
            print(f"\n  ✘ {e}")

    def receptionner(self):
        article = self._choisir_article(stades=(StadeArticle.MATIERE_PREMIERE,))
        numero = demander("Numéro de lot")
        quantite = demander_nombre("Quantité")
        unite = choisir_unite(article.unite_stock)
        afficher(self.app.ctrl_stock.receptionner(self.utilisateur, article.code, numero, quantite, unite))

    def lister_lots(self):
        print()
        jour = self.horloge.aujourd_hui()
        for l in self.app.stock.lister_lots():
            etat = "PÉRIMÉ" if l.est_perime(jour) else l.statut_qualite.value
            print(f"    {l.numero:<12} {l.article.designation:<24} "
                  f"{l.stock_physique.normalize():f} {l.article.unite_stock:<6} {etat}")

    def consulter_lot(self):
        numero = demander("Numéro de lot")
        article = demander("Code article (si numéro partagé)", obligatoire=False)
        afficher(self.app.ctrl_stock.consulter_lot(numero, article))

    def definir_date(self):
        numero = demander("Numéro de lot")
        type_ = choisir("Type de date", ["DLC", "DLUO"])
        jour = demander_date("Date de conservation")
        afficher(self.app.ctrl_stock.definir_date(self.utilisateur, numero, type_, jour))

    def creer_of(self):
        numero = demander("Numéro d'OF")
        article = self._choisir_article(stades=(StadeArticle.SEMI_FINI, StadeArticle.FINI))
        try:
            o = self.app.fabrication.creer_ordre(self.utilisateur, numero, article.code)
            print(f"\n  ✔ OF « {o.numero} » créé pour « {o.article.designation} ».")
        except Exception as e:
            print(f"\n  ✘ {e}")

    def fabriquer(self):
        of = demander("Numéro d'OF")
        numero = demander("Numéro du lot produit")
        quantite = demander_nombre("Quantité produite")
        try:
            article = self.app.fabrication.ordre(of).article
            unite = choisir_unite(article.unite_stock)
        except Exception as e:
            print(f"\n  ✘ {e}")
            return
        consommations = []
        print("  Lots consommés (pesées) — numéro vide pour terminer :")
        while True:
            lot = demander(f"  Lot consommé n°{len(consommations) + 1}", obligatoire=False)
            if not lot:
                break
            q = demander_nombre("    Quantité")
            u = choisir_unite(Unite.KG)
            consommations.append(LigneConsommation(lot, q, u))
        donnees = DonneesFabrication(numero, quantite, consommations, unite=unite)
        afficher(self.app.ctrl_stock.enregistrer_fabrication(self.utilisateur, of, donnees))

    # ------------------------------------------------------- qualité
    def bloquer(self):
        numero = demander("Numéro de lot")
        motif = demander("Motif")
        afficher(self.app.ctrl_qualite.bloquer(self.utilisateur, numero, motif))

    def liberer(self):
        numero = demander("Numéro de lot")
        motif = demander("Motif", defaut="Libération")
        afficher(self.app.ctrl_qualite.liberer(self.utilisateur, numero, motif))

    def tracabilite(self):
        numero = demander("Numéro du lot (fini ou semi-fini)")
        rep = self.app.ctrl_qualite.rechercher_tracabilite(self.utilisateur, numero)
        afficher(rep)
        if rep.succes:
            mp = rep.donnees.matieres_premieres()
            print("\n    Lots de matières premières utilisés :")
            for l in mp:
                print(f"      - {l.composant.numero} ({l.composant.article.designation}) "
                      f"{l.quantite.normalize():f} {l.unite}")

    def perimes(self):
        lots = self.app.stock.lots_perimes()
        print(f"\n  Date du jour : {self.horloge.aujourd_hui():%d/%m/%Y}")
        if not lots:
            print("  Aucun lot périmé en stock.")
        for l in lots:
            print(f"    - {l.numero} ({l.article.designation}) — {l.type_date.value} {l.date_conservation:%d/%m/%Y}")

    # --------------------------------------------------------- boucle
    def menu(self) -> None:
        sections = [
            ("CRM (US-38, US-39)", [
                ("Créer un contact (client / prospect)", self.creer_contact),
                ("Rechercher des contacts", self.rechercher_contacts),
                ("Ajouter un interlocuteur", self.ajouter_interlocuteur),
                ("Ajouter un échange / compte rendu", self.ajouter_echange),
                ("Voir l'historique d'un contact", self.historique),
                ("Qualifier un prospect en client", self.qualifier),
            ]),
            ("Clients et tarifs (US-33)", [
                ("Créer un client", self.creer_client),
                ("Définir / modifier un tarif", self.definir_tarif),
                ("Voir les tarifs d'un client", self.tarifs_client),
            ]),
            ("Articles, lots et fabrication (US-20, US-22, US-24)", [
                ("Lister les articles et leur stock", self.lister_articles),
                ("Créer un article", self.creer_article),
                ("Réceptionner un lot de matière", self.receptionner),
                ("Lister les lots", self.lister_lots),
                ("Consulter un lot", self.consulter_lot),
                ("Définir une DLC / DLUO", self.definir_date),
                ("Créer un ordre de fabrication", self.creer_of),
                ("Enregistrer une fabrication", self.fabriquer),
            ]),
            ("Qualité et traçabilité (US-23, US-25)", [
                ("Bloquer un lot", self.bloquer),
                ("Libérer un lot", self.liberer),
                ("Tracer les origines d'un lot", self.tracabilite),
                ("Lister les lots périmés", self.perimes),
            ]),
        ]
        actions = {}
        print("\nDonnées de démonstration chargées (3 semaines d'historique) :")
        print("  lots LOT-MP-001 (piment), LOT-MP-007 (vinaigre), LOT-SF-010, LOT-PF-002/003/005,")
        print("  LOT-MP-020 (oignon, DLC proche), LOT-MP-004 (piment périmé), LOT-MP-015 (ail bloqué) ;")
        print("  contacts « Hôtel Les Jasmins », « Sahel Distribution Alimentaire »,")
        print("  prospect « Épicerie fine El Medina »...")
        self.connexion()
        while True:
            print(f"\n{'=' * 64}\n ERP agroalimentaire — {self.utilisateur.identifiant_connexion} "
                  f"({self.utilisateur.role.value}) — {self.horloge.aujourd_hui():%d/%m/%Y}\n{'=' * 64}")
            n = 0
            for titre, items in sections:
                print(f"\n {titre}")
                for libelle, action in items:
                    n += 1
                    actions[str(n)] = action
                    print(f"   {n:>2}. {libelle}")
            print("\n   u. Changer d'utilisateur    d. Changer la date du jour    q. Quitter")
            choix = input("\n Votre choix : ").strip().lower()
            if choix == "q":
                print("Au revoir.")
                return
            if choix == "u":
                self.connexion()
            elif choix == "d":
                self.changer_date()
            elif choix in actions:
                print()
                actions[choix]()
                input("\n  (Entrée pour continuer)")
            else:
                print("  Choix invalide.")


if __name__ == "__main__":
    try:
        Console().menu()
    except (KeyboardInterrupt, EOFError):
        print("\nAu revoir.")
