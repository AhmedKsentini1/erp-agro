"""ServiceStock — articles, réception de lots, dates de conservation.

US-20 (articles semi-finis / finis), US-22 (lots), US-24 (DLC / DLUO).
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

from ..domaine.articles import Article, StadeArticle
from ..domaine.commun import ElementIntrouvable, ErreurValidation, Horloge, Unite, en_decimal
from ..domaine.lots import Lot, StatutLot, TypeConservation, TypeMouvement
from ..domaine.securite import Permission, Utilisateur
from ..repositories import DepotArticles, DepotLots


@dataclass(frozen=True)
class FicheLot:
    """Vue de consultation d'un lot (CA-22-4, CA-24-2)."""
    numero: str
    article: str
    quantite: Decimal
    unite: Unite
    date_creation: datetime
    type_date: TypeConservation | None
    date_conservation: date | None
    statut_qualite: StatutLot
    perime: bool
    origine_of: str | None

    def __str__(self) -> str:
        dc = f"{self.type_date.value} {self.date_conservation:%d/%m/%Y}" if self.date_conservation else "sans date"
        etat = "PÉRIMÉ" if self.perime else self.statut_qualite.value
        return f"{self.numero} | {self.article} | {self.quantite.normalize():f} {self.unite} | {dc} | {etat}"


@dataclass(frozen=True)
class Activite:
    """Ligne du fil d'activité (tableau de bord)."""
    date_heure: datetime
    type: str
    lot: Lot
    detail: str


class ServiceStock:
    def __init__(self, articles: DepotArticles, lots: DepotLots, horloge: Horloge):
        self._articles = articles
        self._lots = lots
        self._horloge = horloge

    # ------------------------------------------------------------- articles
    def creer_article(self, utilisateur: Utilisateur, code: str, designation: str,
                      stade: StadeArticle, unite_stock: Unite, unites_par_colis: int | None = None) -> Article:
        utilisateur.exiger(Permission.GERER_ARTICLES)
        return self._articles.ajouter(Article(code, designation, stade, unite_stock, unites_par_colis))

    def article(self, code_ou_designation: str) -> Article:
        a = self._articles.par_code(code_ou_designation) or self._articles.par_designation(code_ou_designation)
        if a is None:
            raise ElementIntrouvable(f"L'article « {code_ou_designation} » n'existe pas.")
        return a

    def lister_articles(self) -> list[Article]:
        return sorted(self._articles.lister(), key=lambda a: a.code)

    def lister_lots(self) -> list[Lot]:
        return sorted(self._lots.lister(), key=lambda l: (l.article.code, l.numero))

    def consulter_stock(self, code_ou_designation: str) -> tuple[Decimal, Unite]:
        """CA-20-2 : stock affiché dans l'unité de gestion de l'article."""
        a = self.article(code_ou_designation)
        return a.stock_physique, a.unite_stock

    # ----------------------------------------------------------------- lots
    def receptionner_lot(self, utilisateur: Utilisateur, code_article: str, numero_lot: str,
                         quantite, unite: Unite | None = None,
                         type_date: TypeConservation | None = None, date_conservation: date | None = None) -> Lot:
        """CA-22-1 : chaque réception de matière est rattachée à un lot numéroté."""
        utilisateur.exiger(Permission.RECEPTIONNER_LOT)
        article = self.article(code_article)
        if article.stade is not StadeArticle.MATIERE_PREMIERE:
            raise ErreurValidation("Seules les matières premières sont réceptionnées ; les autres lots naissent d'une fabrication.")
        q = article.convertir_vers_stock(en_decimal(quantite, "quantité"), unite or article.unite_stock)
        if q <= 0:
            raise ErreurValidation("La quantité réceptionnée doit être strictement positive.")
        maintenant = self._horloge.maintenant()
        lot = Lot(numero_lot, article, maintenant, type_date, date_conservation)
        article.ajouter_lot(lot)                       # CA-22-3 (unicité par article)
        lot.enregistrer_mouvement(TypeMouvement.RECEPTION, q, maintenant)
        return self._lots.ajouter(lot)

    def trouver_lot(self, numero: str, code_article: str | None = None) -> Lot:
        """Le numéro n'est unique que par article : on lève l'ambiguïté si besoin."""
        candidats = self._lots.par_numero(numero)
        if code_article:
            article = self.article(code_article)
            candidats = [l for l in candidats if l.article is article]
        if not candidats:
            raise ElementIntrouvable(f"Le lot « {numero} » n'existe pas.")
        if len(candidats) > 1:
            articles = ", ".join(l.article.code for l in candidats)
            raise ErreurValidation(f"Le numéro « {numero} » existe pour plusieurs articles ({articles}) : précisez l'article.")
        return candidats[0]

    def lot_par_id(self, id_: int) -> Lot:
        lot = self._lots.obtenir(id_)
        if lot is None:
            raise ElementIntrouvable("Ce lot n'existe pas.")
        return lot

    def lots_utilisables(self) -> list[Lot]:
        """Lots consommables en fabrication : en stock, ni bloqués ni périmés."""
        jour = self._horloge.aujourd_hui()
        return [l for l in self.lister_lots() if l.stock_physique > 0 and l.est_utilisable(jour)]

    def activite_recente(self, n: int = 10) -> list[Activite]:
        """Derniers mouvements et décisions qualité, du plus récent au plus ancien."""
        activites = []
        for lot in self._lots.lister():
            unite = lot.article.unite_stock
            for m in lot.mouvements:
                activites.append(Activite(m.date_heure, m.type.value, lot,
                                          f"{m.quantite_signee.normalize():+f} {unite}"))
            for d in lot.decisions:
                type_ = "blocage" if d.nouveau_statut is StatutLot.BLOQUE else "libération"
                activites.append(Activite(d.date_heure, type_, lot, f"{d.motif} ({d.auteur})" if d.auteur else d.motif))
        return sorted(activites, key=lambda a: a.date_heure, reverse=True)[:n]

    def consulter_lot(self, numero: str, code_article: str | None = None) -> FicheLot:
        lot = self.trouver_lot(numero, code_article)
        return FicheLot(
            numero=lot.numero, article=lot.article.designation, quantite=lot.stock_physique,
            unite=lot.article.unite_stock, date_creation=lot.date_creation, type_date=lot.type_date,
            date_conservation=lot.date_conservation, statut_qualite=lot.statut_qualite,
            perime=lot.est_perime(self._horloge.aujourd_hui()),
            origine_of=(lot.fabrication.ordre.numero
                        if lot.fabrication and lot.fabrication.ordre else None),  # CA-22-2
        )

    # ---------------------------------------------- dates de conservation
    def definir_date_conservation(self, utilisateur: Utilisateur, numero: str, type_date: TypeConservation,
                                  date_conservation: date, code_article: str | None = None) -> Lot:
        utilisateur.exiger(Permission.MODIFIER_DATE_CONSERVATION)
        lot = self.trouver_lot(numero, code_article)
        lot.definir_date_conservation(type_date, date_conservation)
        return lot

    def lots_perimes(self) -> list[Lot]:
        """CA-24-4 : lots en stock dont la date est dépassée."""
        jour = self._horloge.aujourd_hui()
        return [l for l in self._lots.lister() if l.stock_physique > 0 and l.est_perime(jour)]

    def lots_bientot_perimes(self, jours: int = 30) -> list[Lot]:
        """Lots en stock, pas encore périmés, dont la date tombe dans les `jours` à venir."""
        jour = self._horloge.aujourd_hui()
        lots = [l for l in self._lots.lister() if l.stock_physique > 0 and l.date_conservation
                and not l.est_perime(jour) and (l.date_conservation - jour).days <= jours]
        return sorted(lots, key=lambda l: l.date_conservation)
