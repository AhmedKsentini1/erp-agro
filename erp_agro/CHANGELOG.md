# Historique des évolutions

## Décembre 2026 — Refonte de la démonstration web

Objectif : une démonstration de 10 minutes devant le jury, qui raconte une histoire de bout en bout
(réception → fabrication → traçabilité → blocage → rappel → refus) au lieu d'une page de formulaires.

### Cœur (`erp/`)
- **CA-25-4 visible** : `DecisionQualite.auteur` garde l'identifiant de connexion de l'auteur ;
  il est affiché dans tous les historiques de décisions.
- **Codes client uniques** : le code généré (`CLI-NNNN`) saute les codes déjà pris ; un code saisi
  déjà utilisé est refusé (auparavant, un code saisi à la main pouvait être attribué une seconde fois).
- **Traçabilité aval** : `ServiceTracabilite.retracer_utilisations` donne les lots qui ont consommé un
  lot, y compris à travers un semi-fini ; `GrapheLots.produits_finis()` liste les lots finis impactés.
- **Aides en lecture** : `ServiceStock.lot_par_id`, `lots_utilisables`, `lots_bientot_perimes`,
  `activite_recente` ; `ServiceFabrication.lister_ordres`.
- **Contrôleurs** : `creer_article`, `creer_ordre`, `ajouter_interlocuteur`, `retracer_utilisations`.
  L'IHM web ne contourne plus les contrôleurs (plus de `except Exception` dans les routes).

### Données de démonstration (`erp/donnees_demo.py`)
- Nouvelle signature `charger_donnees_demo(app, horloge)` : historique daté sur trois semaines.
- Contacts fictifs réalistes (commerces, hôtels, restaurants tunisiens) à la place des « … Test ».
- Cas de démonstration prêts : un lot qui périme bientôt, un lot périmé, un lot bloqué par `leila`,
  plusieurs lots finis issus de `LOT-MP-001` pour montrer l'impact d'un blocage.
- Les identifiants des scénarios Gherkin sont conservés (`LOT-MP-001`, `LOT-PF-002`, `OF-PF-01`…).

### Interface web (`web/`)
- Mise en page : menu latéral, barre du haut (rôle, date simulée, réinitialisation), `static/style.css`.
- Nouvelles pages : **tableau de bord** par rôle, **fiche lot** (arbres amont et aval cliquables,
  décisions avec auteur, alerte « N lots finis impactés »), **production** (listes de lots utilisables ;
  lots bloqués ou périmés proposés à part pour montrer le refus CA-25-2).
- Interface adaptée au rôle : une action interdite affiche « Réservé à : … » (calculé depuis
  `MATRICE_DROITS`) ; le serveur vérifie toujours chaque droit.
- Quantités affichées sans notation scientifique (filtre `qte` à la place de `'%g'`).
- Bouton **Réinitialiser** pour rejouer la démonstration.
- Mise en page vérifiée à 1024 px et 1366 px de large.
- Page de connexion : les six rôles en cartes cliquables, chacune avec ses droits lus dans
  `MATRICE_DROITS` ; textes et champs à 16 px, cibles de 44 px ; rôle présélectionné : responsable stocks.

### Tests
- 38 → 58 tests : traçabilité aval, auteur des décisions, aides du tableau de bord, codes client
  uniques, et `tests/test_web.py` (chaque page pour chaque rôle, blocage par formulaire, refus en production).
