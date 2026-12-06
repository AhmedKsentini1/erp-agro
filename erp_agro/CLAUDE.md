# ERP agro — notes for coding agents

French student ERP prototype (Génie logiciel module) shown to a jury as a ~10-minute web demo.
Code, UI text, data and docs are in **French**; keep it that way. Overview, architecture and
requirement → code → test matrix: [README.md](README.md). Change history: [CHANGELOG.md](CHANGELOG.md).

## Commands (Windows)
`python` is not on PATH here; use the launcher with 3.11 (Flask + pytest are installed there):
- Tests: `py -3.11 -m pytest -q` (58 passing; keep them green).
- Web: `py -3.11 web/serveur.py` → http://127.0.0.1:5000. The browser-pane launch config is in the
  parent folder's `.claude/launch.json` (name `erp-web`).
- Flask runs without debug, so templates are cached: **restart the server** to see template changes.
  The secret key is random per start, so you have to log in again after a restart.

## Rules that matter
- Layers: `web/` and `menu.py` → `erp/controleurs` → `erp/services` → `erp/domaine` + `erp/repositories`.
  The UI holds no business rules and calls **controllers** (they return `Reponse`, never raise).
  `erp/app.py` is the only place that wires concrete implementations.
- `erp/` is standard library only. No new dependencies; the web UI is Flask + Jinja + plain CSS
  (`web/static/style.css`), with at most a few lines of vanilla JS.
- Rights are enforced in services (`utilisateur.exiger(Permission.X)`, matrix `MATRICE_DROITS` in
  `erp/domaine/securite.py`). Templates only hide or lock forms: `peut(...)` (context helper in `web/serveur.py`) and the
  `verrou(...)` macro in `web/templates/_ui.html`.
- Stock and quality status are derived from movements and decisions; never store them.
- Demo data (`erp/donnees_demo.py`, `charger_donnees_demo(app, horloge)`) keeps the Gherkin identifiers
  (`LOT-MP-001`, `LOT-PF-002`, `OF-PF-01`…) and the README demo path depends on them: if you change the
  data, update the "Parcours de démonstration" section.
- Tests mirror the Gherkin scenarios (`TestUS<nn>…`, `test_CA_<nn>_<k>_…`); add new ones in that style.
