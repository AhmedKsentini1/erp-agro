# ERP agroalimentaire — Prototype Python (Livrable 02, étape 2)

Périmètre retenu : **CRM**, **clients / articles / tarifs**, **lots et traçabilité**
(+ blocage/libération et DLC/DLUO, nécessaires à la traçabilité).
Interface web Flask pensée pour une démonstration de 10 minutes (parcours en fin de document).
Historique des évolutions : [CHANGELOG.md](CHANGELOG.md).

## Lancer

```bash
python -m pip install -r requirements.txt   # flask (web) et pytest (tests)
python web/serveur.py             # interface web -> http://127.0.0.1:5000
python menu.py                    # menu interactif (IHM console)
python demo.py                    # scénario complet en console
python -m pytest -v               # 58 tests (voir « Traçabilité exigences → code → tests »)
```
Python ≥ 3.10. Sous Windows, si `python` n'est pas reconnu, utiliser le lanceur : `py -3.11 web/serveur.py`,
`py -3.11 -m pytest -q`, etc. Le cœur (`erp/`) n'utilise que la bibliothèque standard ; Flask sert
seulement à l'IHM web. Les données de démonstration (`erp/donnees_demo.py`) sont chargées au démarrage
du serveur et du menu console.

## Architecture (reprend les diagrammes de séquence de conception)

```
IHM (web/serveur.py / menu.py / demo.py / tests)
  └─> controleurs/   Reponse(succes, message, donnees) — jamais d'exception vers l'écran
        └─> services/      règles transverses, droits, « transaction »
              └─> domaine/       classes du diagramme de classes v0.2 + invariants
              └─> repositories/  interfaces Depot* + implémentation en mémoire
app.py = racine de composition (seul endroit qui choisit les implémentations)
```

| Couche | Fichier | Classes |
|---|---|---|
| Domaine | `domaine/articles.py` | `Article` (/stockPhysique, conversions d'unités) |
| | `domaine/lots.py` | `Lot` (/stockPhysique, /statutQualite, `est_utilisable()`), `MouvementStock`, `DecisionQualite` (date, auteur, motif) |
| | `domaine/fabrication.py` | `OrdreFabrication`, `FabricationLot` (`ajouter_consommation`), `ConsommationLot` |
| | `domaine/crm.py` | `CompteCommercial` (`qualifier_client`), `Interlocuteur`, `InteractionCRM`, `TacheCommerciale` (`terminer`), `TarifClient` (`modifier_prix`) |
| | `domaine/securite.py` | `Utilisateur`, `Role`, matrice des droits |
| Services | `services/*.py` | `ServiceStock` (+ `lots_utilisables`, `lots_bientot_perimes`, `activite_recente`), `ServiceFabrication`, `ServiceTracabilite` (`retracer_origines` amont et `retracer_utilisations` aval `→ GrapheLots`), `ServiceQualite` (`bloquer`/`liberer`), `ServiceCRM`, `ServiceClient` |
| Repositories | `repositories/depots.py` | `DepotArticles`, `DepotLots`, `DepotComptes`, `DepotTarifs`, `DepotOrdres` (+ `…Memoire`) |
| Contrôleurs | `controleurs/controleurs.py` | `ControleurCRM`, `ControleurClients`, `ControleurStock`, `ControleurQualite` |

## Traçabilité exigences → code → tests

| US | Critères | Où dans le code | Tests |
|---|---|---|---|
| US-20 | CA-20-1..3 | `Article.__post_init__`, `Article.stock_physique` | `TestUS20Articles` |
| US-22 | CA-22-1..4 | `ServiceStock.receptionner_lot`, `Article.ajouter_lot`, `ServiceFabrication` | `TestUS22Lots` |
| US-24 | CA-24-1..4 | `Lot.definir_date_conservation`, `Lot.est_perime` | `TestUS24DatesConservation` |
| US-23 | CA-23-1..3 | `ServiceTracabilite.retracer_origines`, `GrapheLots.matieres_premieres` | `TestUS23Tracabilite` |
| US-25 | CA-25-1..4 | `ServiceQualite`, `Lot.appliquer_decision`, `DecisionQualite.auteur`, `MATRICE_DROITS` | `TestUS25BlocageLiberation` |
| US-33 | CA-33-1..4 | `ServiceClient`, `TarifClient`, codes client uniques (`_code_client`) | `TestUS33ClientsEtTarifs`, `TestUS38Contacts` |
| US-38 | CA-38-1..3 | `ServiceCRM.rechercher_contacts`, `DepotComptesMemoire.trouver_par_criteres` | `TestUS38Contacts` |
| US-39 | CA-39-1..4 | `CompteCommercial.ajouter_interaction`, `historique()` | `TestUS39Historique` |
| *Rappel (ajout)* | traçabilité aval | `ServiceTracabilite.retracer_utilisations`, `GrapheLots.produits_finis` | `TestTracabiliteDescendanteEtAides` |
| *IHM web* | pages, droits, refus | `web/serveur.py`, `web/templates/` | `tests/test_web.py` |

## Choix de conception notables

- **Attributs dérivés** (`/stockPhysique`, `/statutQualite`) : calculés à partir des
  mouvements et des décisions, jamais stockés → impossible d'avoir un stock incohérent.
- **Fabrication atomique** : `ServiceFabrication` valide tout (lots utilisables, stock,
  unicité, unités) avant la première écriture.
- **Horloge injectable** : rend la péremption (CA-24-4) testable de façon déterministe.
- **Unités** : la consommation garde son unité de saisie (g, mL…) ; le stock est converti
  dans l'unité de l'article (diagramme p. 3).
- **Unicité du numéro de lot par article** (CA-22-3) : un même numéro peut exister pour
  deux articles ; la recherche demande alors de préciser l'article. L'IHM web transmet l'identifiant
  du lot, ce qui évite toute ambiguïté.
- **Traçabilité aval** : index inverse « lot consommé → lots qui l'ont consommé » construit à chaque
  recherche (parcours complet des lots, suffisant pour le prototype ; à indexer dans le dépôt si le volume grossit).
- **Données de démonstration datées** : l'horloge est reculée pendant le chargement pour produire un
  historique de trois semaines (une DLC ne peut pas précéder la création du lot, CA-24-3).

## Hypothèses à valider (§4.6 de l'étape 4)

1. Un lot **EN_ATTENTE** (jamais libéré) est utilisable en fabrication.
2. Un lot **DLUO dépassée** est inutilisable comme un lot DLC dépassée.
3. Colis ↔ unité : nombre d'unités par colis saisi sur l'article.
4. Semi-finis gérés en colis/unité (CA-20-1 appliqué à la lettre).
5. Code client généré automatiquement (`CLI-0001`) s'il n'est pas saisi ; un code (saisi ou généré)
   est unique, sans tenir compte de la casse.
6. Prix à 0 accepté (seul le négatif est refusé, CA-33-4) ; tarif réservé aux comptes CLIENT.
7. Motif obligatoire pour bloquer, facultatif pour libérer.
8. Traçabilité indirecte : la quantité affichée pour une matière vue à travers un
   semi-fini est celle consommée par le semi-fini (pas de prorata).
9. Traçabilité aval (« quels lots finis ont utilisé ce lot ? ») : ajout non demandé par US-23, utile en
   cas de rappel ; un blocage n'est pas propagé automatiquement aux lots impactés, il est seulement signalé.

## Interface web (`web/`)

```
py -3.11 web/serveur.py     # puis http://127.0.0.1:5000
```

- `serveur.py` : routes Flask ; chaque route lit le formulaire, appelle un contrôleur et affiche le
  message de sa `Reponse`. Aucune règle métier dans cette couche.
- `templates/` : `base.html` (menu latéral, barre du haut avec rôle, date simulée, réinitialisation),
  `_ui.html` (pastilles de statut, arbre de traçabilité, verrou), une page par écran ; `static/style.css`.
- Connexion **simulée** (choix du rôle). Un formulaire que le rôle ne peut pas utiliser est remplacé par
  « Réservé à : … », calculé depuis `MATRICE_DROITS` ; le serveur vérifie quand même chaque droit.
- Données en mémoire : le bouton **Réinitialiser** (ou un redémarrage) recharge les données de démo.

| Page | Contenu |
|---|---|
| Tableau de bord | compteurs (lots bloqués, périmés, à péremption ≤ 30 j, clients/prospects), « À traiter », activité récente, derniers échanges CRM — selon le rôle |
| CRM et clients | recherche (US-38), nouveau contact, fiche contact : échanges (US-39), interlocuteurs, tarifs (US-33), qualification |
| Articles et lots | tableau des lots (chaque n° mène à sa fiche), articles et stock (US-20), réception (US-22), création d'article |
| Fiche lot `/lots/<id>` | statut et péremption, stock, OF d'origine, mouvements, décisions **avec auteur** (CA-25-4), arbres amont et aval, blocage/libération (US-25), DLC/DLUO (US-24), alerte « N lots finis impactés » |
| Production | création d'OF, fabrication : OF et lots consommés choisis dans des listes (matières et semi-finis ; lots bloqués/périmés à part, refus attendu), « + ligne », DLC/DLUO du lot produit |
| Qualité et traçabilité | recherche amont (US-23) / aval, décisions rapides, lots périmés et à péremption, historique des décisions |

### Parcours de démonstration (≈ 10 minutes)

1. **Responsable stocks et achats** (identifiant `sonia`) — *Articles et lots* : réceptionner `LOT-MP-030`,
   20 kg de Piment oiseau → la fiche du lot s'ouvre ; y saisir une DLC. Montrer le verrou « Réservé à » sur la décision qualité.
2. **Responsable production** (`karim`) — *Production* : choisir `OF-PF-01`, lot produit `LOT-PF-010`, 5 colis,
   consommer `LOT-MP-030` (2 kg) et `LOT-MP-007` (3 L) dans les listes → fiche du nouveau lot, arbre amont.
3. **Responsable qualité** (`leila`) — *Qualité* : tracer `LOT-PF-002` en amont (matières directes et via
   le semi-fini `LOT-SF-010`) ; ouvrir `LOT-MP-001`, le **bloquer** avec un motif → alerte « lots finis impactés »,
   arbre aval, auteur `leila` dans l'historique. Le tableau de bord le liste dans « À traiter ».
   En **responsable production**, *Production* : `LOT-MP-001` apparaît sous « Non utilisables (refus attendu) » ;
   le choisir et enregistrer → refus « Le lot « LOT-MP-001 » est bloqué » (CA-25-2), rien n'est écrit.
4. **Commercial** (`amine`) — tableau de bord commercial ; *Qualité* et fiche lot : verrous « Réservé à :
   responsable qualité, administrateur » ; *CRM* : ouvrir *Hôtel Les Jasmins*, ajouter un échange, modifier
   un tarif ; qualifier un prospect en client. Son tableau de bord montre les derniers échanges.
5. **Date simulée** — avancer la « date du jour » de quelques jours (barre du haut) : `LOT-MP-020` (oignon)
   passe en **périmé** dans le tableau de bord et la page Qualité, et disparaît des lots consommables.
6. **Réinitialiser** pour rejouer la démonstration.
