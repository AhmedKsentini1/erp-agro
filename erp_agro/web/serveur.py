"""IHM web (Flask) du prototype ERP.

    py -3.11 -m pip install flask
    py -3.11 web/serveur.py      puis ouvrir http://127.0.0.1:5000

Comme menu.py, cette couche ne contient aucune règle métier : chaque route lit
le formulaire, appelle un contrôleur et affiche le message de sa Reponse. Les
formulaires qu'un rôle ne peut pas utiliser sont remplacés par « Réservé à : … »
(calculé depuis MATRICE_DROITS), mais le serveur vérifie quand même chaque droit.
"""
from __future__ import annotations

import os
import sys
from datetime import date, datetime
from decimal import Decimal
from functools import wraps
from pathlib import Path

from flask import Flask, flash, redirect, render_template, request, session, url_for

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from erp import construire_application  # noqa: E402
from erp.domaine import (  # noqa: E402
    ErreurMetier, HorlogeFixe, Permission, Role, StadeArticle, StatutLot,
    TypeConservation, TypeInteraction, Unite, Utilisateur,
)
from erp.domaine.securite import MATRICE_DROITS  # noqa: E402
from erp.donnees_demo import charger_donnees_demo  # noqa: E402
from erp.services import DonneesFabrication, LigneConsommation  # noqa: E402

web = Flask(__name__)
web.secret_key = os.environ.get("ERP_SECRET_KEY") or os.urandom(24)


def _maintenant() -> datetime:
    return datetime.now().replace(second=0, microsecond=0)


horloge = HorlogeFixe(_maintenant())
erp = construire_application(horloge)
charger_donnees_demo(erp, horloge)

# Un objet Utilisateur stable par (identifiant, rôle). Authentification SIMULÉE.
_utilisateurs: dict[tuple[str, str], Utilisateur] = {}


def utilisateur_courant() -> Utilisateur | None:
    if session.get("role") not in Role.__members__:
        return None
    cle = (session["identifiant"], session["role"])
    if cle not in _utilisateurs:
        _utilisateurs[cle] = Utilisateur(session["identifiant"], Role[session["role"]])
    return _utilisateurs[cle]


def connexion_requise(vue):
    @wraps(vue)
    def enveloppe(*args, **kwargs):
        if utilisateur_courant() is None:
            return redirect(url_for("connexion"))
        return vue(*args, **kwargs)
    return enveloppe


def notifier(rep) -> None:
    flash(rep.message, "succes" if rep.succes else "erreur")


def champ(nom: str) -> str | None:
    valeur = request.form.get(nom, "").strip()
    return valeur or None


def champ_date(nom: str) -> date | None:
    valeur = champ(nom)
    return date.fromisoformat(valeur) if valeur else None


def retour():
    return redirect(request.referrer or url_for("tableau_de_bord"))


def roles_autorises(permission: Permission) -> str:
    """Rôles qui ont la permission, lus dans la matrice des droits (affichés sur les verrous)."""
    return ", ".join(r.value for r, perms in MATRICE_DROITS.items() if permission in perms)


@web.template_filter("qte")
def qte(valeur) -> str:
    """Quantité lisible : 1234567 -> « 1234567 », 4.350 -> « 4.35 » (au lieu de '%g')."""
    return f"{Decimal(str(valeur)).normalize():f}"


@web.errorhandler(ErreurMetier)
def erreur_metier(erreur):
    """Filet de sécurité : une règle métier violée n'affiche jamais une page 500."""
    flash(str(erreur), "erreur")
    return redirect(url_for("tableau_de_bord"))


@web.context_processor
def contexte():
    u = utilisateur_courant()
    return {"utilisateur": u, "aujourd_hui": horloge.aujourd_hui(), "Unite": Unite,
            "StadeArticle": StadeArticle, "StatutLot": StatutLot, "P": Permission,
            "peut": (lambda p: u is not None and u.peut(p)), "roles_autorises": roles_autorises}


# --------------------------------------------------------------------------- #
# Session, date simulée, réinitialisation
# --------------------------------------------------------------------------- #


@web.route("/", methods=["GET", "POST"])
def connexion():
    if request.method == "POST":
        role = request.form.get("role", "")
        if role not in Role.__members__:
            flash("Choisissez un rôle dans la liste.", "erreur")
        else:
            session["role"] = role
            session["identifiant"] = champ("identifiant") or Role[role].name.lower()
            return redirect(url_for("tableau_de_bord"))
    elif utilisateur_courant():
        return redirect(url_for("tableau_de_bord"))
    # Chaque carte de rôle affiche ses droits, lus dans la matrice (même source que les verrous).
    roles = [(r, "tous les droits" if MATRICE_DROITS[r] == frozenset(Permission)
              else " · ".join(p.value for p in Permission if p in MATRICE_DROITS[r])) for r in Role]
    return render_template("connexion.html", roles=roles)


@web.route("/deconnexion")
def deconnexion():
    session.clear()
    return redirect(url_for("connexion"))


@web.post("/date")
@connexion_requise
def changer_date():
    jour = champ_date("jour")
    if jour:
        horloge.regler(datetime.combine(jour, _maintenant().time()))
        flash(f"Date du jour réglée au {jour:%d/%m/%Y}.", "succes")
    return retour()


@web.post("/reinitialiser")
@connexion_requise
def reinitialiser():
    global erp
    horloge.regler(_maintenant())
    erp = construire_application(horloge)
    charger_donnees_demo(erp, horloge)
    flash("Données de démonstration rechargées, date remise à aujourd'hui.", "succes")
    return redirect(url_for("tableau_de_bord"))


# --------------------------------------------------------------------------- #
# Tableau de bord
# --------------------------------------------------------------------------- #


@web.route("/tableau-de-bord")
@connexion_requise
def tableau_de_bord():
    u = utilisateur_courant()
    lots = erp.stock.lister_lots()
    contacts = (erp.ctrl_crm.rechercher(u).donnees or []) if u.peut(Permission.GERER_CONTACTS) else []
    return render_template(
        "tableau_de_bord.html",
        voit_lots=u.role is not Role.COMMERCIAL,
        bloques=[l for l in lots if l.statut_qualite is StatutLot.BLOQUE and l.stock_physique > 0],
        en_attente=[l for l in lots if l.statut_qualite is StatutLot.EN_ATTENTE and l.stock_physique > 0
                    and not l.est_perime(horloge.aujourd_hui())],
        perimes=erp.stock.lots_perimes(), bientot=erp.stock.lots_bientot_perimes(30),
        activite=erp.stock.activite_recente(10),
        echanges=sorted(((e, c) for c in contacts for e in c.historique()),
                        key=lambda ec: ec[0].date_heure, reverse=True)[:8],
        clients=[c for c in contacts if c.est_client],
        prospects=[c for c in contacts if not c.est_client])


# --------------------------------------------------------------------------- #
# CRM et clients
# --------------------------------------------------------------------------- #


@web.route("/crm")
@connexion_requise
def crm():
    u = utilisateur_courant()
    criteres = {k: request.args.get(k) or None for k in ("nom", "type_", "ville")}
    contacts = []
    if u.peut(Permission.GERER_CONTACTS):
        rep = erp.ctrl_crm.rechercher(u, **criteres)
        contacts = rep.donnees or []
        if any(criteres.values()) or not rep.succes:
            notifier(rep)
    return render_template("crm.html", contacts=contacts, criteres=criteres)


@web.post("/crm/contacts")
@connexion_requise
def creer_contact():
    notifier(erp.ctrl_crm.creer_contact(utilisateur_courant(), champ("nom"), champ("type_") or "prospect",
                                        champ("ville")))
    return redirect(url_for("crm"))


def _nom(id_: int) -> str:
    return erp.crm.compte_par_id(id_).nom


@web.route("/crm/contacts/<int:id_>")
@connexion_requise
def contact(id_: int):
    u = utilisateur_courant()
    compte = erp.crm.compte_par_id(id_)
    historique = []
    if u.peut(Permission.GERER_CONTACTS):
        rep = erp.ctrl_crm.historique(u, compte.nom)
        historique = rep.donnees or []
    tarifs = erp.clients.tarifs_du_client(compte.nom) if compte.est_client else []
    produits = [a for a in erp.stock.lister_articles() if a.stade is not StadeArticle.MATIERE_PREMIERE]
    return render_template("contact.html", compte=compte, historique=historique,
                           tarifs=tarifs, produits=produits, types=list(TypeInteraction))


@web.post("/crm/contacts/<int:id_>/echanges")
@connexion_requise
def ajouter_echange(id_: int):
    jour = champ_date("date")
    quand = datetime.combine(jour, datetime.min.time()) if jour else None
    notifier(erp.ctrl_crm.ajouter_echange(utilisateur_courant(), _nom(id_), quand,
                                          TypeInteraction[request.form["type"]], champ("resume"),
                                          champ("email")))
    return redirect(url_for("contact", id_=id_))


@web.post("/crm/contacts/<int:id_>/interlocuteurs")
@connexion_requise
def ajouter_interlocuteur(id_: int):
    notifier(erp.ctrl_crm.ajouter_interlocuteur(utilisateur_courant(), _nom(id_), champ("nom_i"),
                                                champ("email"), champ("telephone")))
    return redirect(url_for("contact", id_=id_))


@web.post("/crm/contacts/<int:id_>/qualifier")
@connexion_requise
def qualifier(id_: int):
    notifier(erp.ctrl_crm.qualifier_client(utilisateur_courant(), _nom(id_), champ("code")))
    return redirect(url_for("contact", id_=id_))


@web.post("/crm/contacts/<int:id_>/tarifs")
@connexion_requise
def definir_tarif(id_: int):
    notifier(erp.ctrl_clients.definir_tarif(utilisateur_courant(), _nom(id_), request.form["article"],
                                            champ("prix") or "", request.form["devise"]))
    return redirect(url_for("contact", id_=id_))


# --------------------------------------------------------------------------- #
# Articles et lots
# --------------------------------------------------------------------------- #


@web.route("/stock")
@connexion_requise
def stock():
    articles = erp.stock.lister_articles()
    return render_template("stock.html", articles=articles, lots=erp.stock.lister_lots(),
                           matieres=[a for a in articles if a.stade is StadeArticle.MATIERE_PREMIERE])


@web.post("/stock/articles")
@connexion_requise
def creer_article():
    par_colis = champ("par_colis")
    notifier(erp.ctrl_stock.creer_article(
        utilisateur_courant(), champ("code"), champ("designation"), StadeArticle[request.form["stade"]],
        Unite[request.form["unite"]], int(par_colis) if par_colis and par_colis.isdigit() else None))
    return redirect(url_for("stock"))


@web.post("/stock/receptions")
@connexion_requise
def receptionner():
    rep = erp.ctrl_stock.receptionner(utilisateur_courant(), request.form["article"], champ("numero"),
                                      champ("quantite") or "0", Unite[request.form["unite"]])
    notifier(rep)
    return redirect(url_for("lot", id_=rep.donnees.id) if rep.succes else url_for("stock"))


@web.route("/lots/<int:id_>")
@connexion_requise
def lot(id_: int):
    u = utilisateur_courant()
    lot = erp.stock.lot_par_id(id_)
    amont = aval = None
    if u.peut(Permission.CONSULTER_TRACABILITE):
        amont = erp.ctrl_qualite.rechercher_tracabilite(u, lot.numero, lot.article.code).donnees
        aval = erp.ctrl_qualite.retracer_utilisations(u, lot.numero, lot.article.code).donnees
    impactes = []
    if aval and lot.statut_qualite is StatutLot.BLOQUE:
        impactes = list({l.composant.id: l.composant for l in aval.produits_finis()}.values())
    return render_template("lot.html", lot=lot, amont=amont, aval=aval, impactes=impactes,
                           types_date=list(TypeConservation))


def _lot_du_formulaire(id_: int):
    lot = erp.stock.lot_par_id(id_)
    return lot.numero, lot.article.code


@web.post("/lots/<int:id_>/decision")
@connexion_requise
def decision(id_: int):
    numero, article = _lot_du_formulaire(id_)
    u, motif = utilisateur_courant(), champ("motif")
    if request.form.get("action") == "bloquer":
        notifier(erp.ctrl_qualite.bloquer(u, numero, motif or "", article))
    else:
        notifier(erp.ctrl_qualite.liberer(u, numero, motif or "Libération", article))
    return retour()


@web.post("/lots/<int:id_>/date")
@connexion_requise
def definir_date(id_: int):
    numero, article = _lot_du_formulaire(id_)
    jour = champ_date("date")
    if jour is None:
        flash("La date de conservation est obligatoire.", "erreur")
    else:
        notifier(erp.ctrl_stock.definir_date(utilisateur_courant(), numero, request.form["type"], jour, article))
    return retour()


# --------------------------------------------------------------------------- #
# Production
# --------------------------------------------------------------------------- #


@web.route("/production")
@connexion_requise
def production():
    jour = horloge.aujourd_hui()
    ingredients = [l for l in erp.stock.lister_lots()
                   if l.article.stade is not StadeArticle.FINI and l.stock_physique > 0]
    return render_template(
        "production.html", ordres=erp.fabrication.lister_ordres(),
        utilisables=[l for l in erp.stock.lots_utilisables() if l.article.stade is not StadeArticle.FINI],
        # Proposés quand même pour montrer le refus du serveur (CA-25-2 / CA-24-4).
        non_utilisables=[(l, "bloqué" if l.statut_qualite is StatutLot.BLOQUE else "périmé")
                         for l in ingredients if not l.est_utilisable(jour)],
        produits=[a for a in erp.stock.lister_articles() if a.stade is not StadeArticle.MATIERE_PREMIERE],
        types_date=list(TypeConservation))


@web.post("/production/ordres")
@connexion_requise
def creer_of():
    notifier(erp.ctrl_stock.creer_ordre(utilisateur_courant(), champ("numero"), request.form["article"]))
    return redirect(url_for("production"))


def _unite(nom: str | None) -> Unite | None:
    return Unite[nom] if nom else None


@web.post("/production/fabrications")
@connexion_requise
def fabriquer():
    consommations = []
    for id_lot, q, unite in zip(request.form.getlist("c_lot"), request.form.getlist("c_qte"),
                                request.form.getlist("c_unite")):
        if id_lot.isdigit():
            consomme = erp.stock.lot_par_id(int(id_lot))
            consommations.append(LigneConsommation(consomme.numero, q.strip() or "0",
                                                   _unite(unite) or consomme.article.unite_stock,
                                                   consomme.article.code))
    type_date = champ("type_date")
    donnees = DonneesFabrication(champ("numero_lot"), champ("quantite") or "0", consommations,
                                 unite=_unite(champ("unite")),
                                 type_date=TypeConservation(type_date) if type_date else None,
                                 date_conservation=champ_date("date_conservation") if type_date else None)
    rep = erp.ctrl_stock.enregistrer_fabrication(utilisateur_courant(), champ("of") or "", donnees)
    notifier(rep)
    return redirect(url_for("lot", id_=rep.donnees.id) if rep.succes else url_for("production"))


# --------------------------------------------------------------------------- #
# Qualité et traçabilité
# --------------------------------------------------------------------------- #


@web.route("/qualite")
@connexion_requise
def qualite():
    u = utilisateur_courant()
    graphe, numero, sens = None, request.args.get("lot", "").strip(), request.args.get("sens", "amont")
    if numero and u.peut(Permission.CONSULTER_TRACABILITE):
        recherche = (erp.ctrl_qualite.retracer_utilisations if sens == "aval"
                     else erp.ctrl_qualite.rechercher_tracabilite)
        rep = recherche(u, numero)
        if rep.succes:
            graphe = rep.donnees
        else:
            notifier(rep)
    lots = erp.stock.lister_lots()
    decisions = sorted(((l, d) for l in lots for d in l.decisions),
                       key=lambda ld: ld[1].date_heure, reverse=True)
    return render_template("qualite.html", graphe=graphe, numero=numero, sens=sens, lots=lots,
                           decisions=decisions, perimes=erp.stock.lots_perimes(),
                           bientot=erp.stock.lots_bientot_perimes(30))


if __name__ == "__main__":
    web.run(debug=False, port=int(os.environ.get("PORT", 5000)))
