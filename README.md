# Audit des courses — Streamlit

Application personnelle en français pour consulter les tickets, contrôler les
montants et comparer les prix au kilo, au litre ou à l’unité.

**Google Apps Script reste l’unique source de données.** Pas d’import manuel, de
cache partagé entre utilisateurs. Les données sont
chargées à l’ouverture d’une session puis au clic sur **Actualiser Drive**.
Les changements de filtres et les recherches réutilisent la session courante.

## Démarrer en local

Python 3.12 :

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
streamlit run app.py
```

Ouvrir `http://localhost:8501`. L’application lit alors le véritable Apps Script.
L’URL actuelle est dans `src/grocery_audit/config.py`. Pour utiliser un autre déploiement :

```bash
export APPS_SCRIPT_URL='https://script.google.com/macros/s/VOTRE_DEPLOIEMENT/exec'
streamlit run app.py
```

Le réglage est lu au démarrage du processus. L’Apps Script doit renvoyer directement
la base JSON v4 (`4.0_GROCERY_AUDIT`), accessible depuis le serveur qui héberge Streamlit.
Aucun fichier JSON personnel n’est nécessaire dans le dépôt.

## Langue

Le sélecteur **Français / English** est placé au-dessus des filtres. Il agit
sur l’interface et les messages produits par l’application, sans relire Drive.
Le choix et les filtres restent dans la session ; un rechargement complet de
la page démarre une nouvelle session et revient au français. Les libellés
issus des tickets et les éventuels messages externes restent dans leur langue
d’origine. Dates et montants gardent le format français.

Les traductions sont dans `src/grocery_audit/translations/fr.json` et `en.json`.
Les clés sont en anglais, avec des segments en `snake_case` séparés par un point
(par exemple `ui.refresh_drive` ou `errors.invalid_number`).
Chaque clé doit exister dans les deux fichiers avec les mêmes paramètres
`{...}` ; les tests le vérifient. Les messages des contrôles sont enregistrés
avec leur modèle et leurs paramètres, puis traduits lors de l’affichage.

## Les quatre vues

- **Tableau de bord** : six indicateurs, catégories, enseignes, chronologie, gammes et synthèse des enseignes.
- **Comparateur** : modes brut/net/après fidélité, filtres d’unité, recherche, écarts et détail des observations.
- **Tickets** : recherche, dépliage global, montants et lignes annulées explicitement indiquées.
- **Catalogue et alias** : référentiel, recherche et règles d’alias.

Les montants restent ceux de la version précédente. Les libellés précisent les
**déductions déclarées** et la **fidélité acquise**, pour éviter de présenter une
annulation comme une économie ou la fidélité future comme un paiement déjà récupéré.

## Reprendre le code

| Fichier | Responsabilité |
|---|---|
| `app.py` | Point d’entrée minimal pour lancer Streamlit |
| `src/grocery_audit/app.py` | Démarrage, chargement de session, erreurs et quatre onglets |
| `src/grocery_audit/config.py` | Version, schéma, URL Apps Script et délai réseau |
| `src/grocery_audit/data.py` | Lecture JSON, contrôles utiles et construction des objets |
| `src/grocery_audit/models.py` | Types des tickets, produits et résultats de consultation |
| `src/grocery_audit/analysis.py` | Filtrage, totaux, agrégations et prix comparés ; aucun accès réseau ou Streamlit |
| `src/grocery_audit/source.py` | Lecture HTTP et renouvellement de session |
| `src/grocery_audit/views/dashboard.py` | Indicateurs et graphiques |
| `src/grocery_audit/views/comparator.py` | Comparaison et observations |
| `src/grocery_audit/views/tickets.py` | Recherche et détail des tickets |
| `src/grocery_audit/views/catalog.py` | Catalogue et alias |
| `src/grocery_audit/views/filters.py` | Filtres globaux |
| `src/grocery_audit/views/common.py` | Tableaux, cartes, sélecteur et formats partagés |
| `src/grocery_audit/__main__.py` | Contrôle développeur d’un fichier local, hors interface publiée |
| `.streamlit/config.toml` | Thème et options Streamlit |

Pour changer un calcul, intervenir dans `analysis.py` et son test. Pour afficher
un nouveau champ, compléter `LABELS` dans `views/common.py` et la liste de colonnes de la vue concernée.
Le composant `table()` partage les configurations des colonnes monétaires.

Le projet suit une structure Python `src/` : `pip install -r requirements.txt`
installe le package en mode éditable. Les changements de code sont directement
pris en compte ; aucun ajout manuel à `sys.path` ou `PYTHONPATH` n’est nécessaire.
Les dépendances et leurs versions sont définies une seule fois dans `pyproject.toml`.
`requirements-dev.txt` installe aussi les outils de test via l’extra `dev`.

```text
app.py                       Point d’entrée Streamlit
src/grocery_audit/
  app.py                     Composition et session
  analysis.py                Calculs
  data.py                    Normalisation et contrôles
  source.py                  Lecture Drive
  views/
    dashboard.py             Tableau de bord
    comparator.py            Comparateur
    tickets.py               Tickets
    catalog.py               Catalogue et alias
    filters.py               Périmètre global
    common.py                Composants et formats partagés
  config.py                  Paramètres
  __main__.py                Diagnostic CLI
tests/
pyproject.toml               Package et dépendances
```

Le [modèle de données source](docs/data-model.md) décrit les entités, champs
et relations, avec un schéma JSON de référence.
Un [JSON de démonstration complet](docs/demo.json) illustre le format avec
3 tickets fictifs de 3 lignes chacun.

Le contrat détaillé et les exemples d’annulation restent dans
[`docs/data-contract.md`](docs/data-contract.md). Les tests et le relevé des
vérifications sont décrits dans [`docs/validation.md`](docs/validation.md).

Le [contrat de migration v4](docs/format-v4.md) liste toutes les transformations.
Le [prompt Gemini](docs/gemini-format-v4-prompt.md) décrit la génération du master.
**La v4 est le seul format accepté ; la v3 est refusée.** Le master servi par
Apps Script doit donc être la version v4 ; les données personnelles restent hors du dépôt.

## État et erreurs

Chaque navigateur dispose de son propre instantané dans `st.session_state`.
Il disparaît avec la session ; un nouveau chargement de page ouvre une lecture Drive.
Il n’est écrit ni sur disque ni dans un cache global.

Une actualisation retire l’ancien instantané **avant** la requête. En cas de panne,
la page affiche l’erreur et un bouton Réessayer ; les anciens montants
ne restent pas affichés. Les réponses tardives ne sont jamais affectées à la session.
Le délai total de lecture est de 20 secondes, avec un délai réseau par opération
de 10 secondes. Une opération déjà partie peut finir en arrière-plan après l’échéance ;
son résultat est ignoré. La normalisation s’effectue ensuite sans appel réseau.

Les filtres dont les valeurs disparaissent après actualisation sont réinitialisés.
Les écarts de rapprochement sont visibles et ne réécrivent pas les montants source.
Les périodes vides et les filtres sans ligne active sont pris en charge.

## Tests

```bash
python -m pip install -r requirements-dev.txt
ruff check .
ruff format --check .
python -m pytest -q
```

Les tests sont hors ligne et utilisent un jeu de données fictif. Ils couvrent
notamment les packs multiples, unités v4, refus de la v3, annulations, montants, erreurs HTTP,
délai de lecture et interactions via `streamlit.testing.v1.AppTest`.

`tests/fixtures/legacy-results.json` contient les résultats de l’ancienne version
JavaScript sur le jeu fictif : normalisation, huit périmètres et trente combinaisons
du comparateur. Ces résultats évitent d’imposer Node.js pour vérifier la migration.
Les données personnelles et les captures restent hors du dépôt.

Pour contrôler un vrai fichier local, sans le modifier ni le transmettre :

```bash
python -m grocery_audit /chemin/vers/master.json
```

Ce diagnostic développeur n’ajoute aucune fonctionnalité d’import dans l’application.

## Déploiement sur Streamlit Community Cloud

Une fois les modifications publiées sur GitHub :

1. Connecter Streamlit Community Cloud à GitHub.
2. Sélectionner le dépôt `ashfack/audit-comparateur-prix` et la branche à déployer.
3. Choisir `app.py` à la racine comme fichier d’entrée.
4. Utiliser Python 3.12 dans les paramètres avancés, puis lancer le déploiement.

`requirements.txt` installe le package situé dans `src/` et ses dépendances depuis
`pyproject.toml`. Le thème est défini dans `.streamlit/config.toml`.
Aucun fichier JSON personnel n’est à publier : le serveur lit directement Apps Script.
Le déploiement n’a pas encore été créé.

[Documentation Streamlit Community Cloud](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy)

## Ancienne page Google Sites

La version 1.2.0 HTML/JavaScript reste dans l’historique Git, au commit initial
`88452e9`. Elle n’est pas conservée comme une seconde application à maintenir.

```bash
git show 88452e9:dist/audit-tickets.html > /tmp/audit-google-sites.html
```

Il n’y a plus d’assemblage de HTML, de gestion manuelle du DOM, ni de dépendance
Node.js pour lancer ou tester la version Streamlit.


### Prototype de scan de tickets

L’onglet « Scanner un ticket » extrait directement le texte des pages PDF qui en contiennent ; les photos et pages sans texte sont lues localement avec PaddleOCR. Il propose ensuite un brouillon à vérifier et corriger. Il accepte une photo prise par caméra ou un fichier JPEG, PNG ou PDF (10 Mo et 5 pages maximum). La reconnaissance est approximative : vérifiez les lignes, montants, quantités et produits avant toute utilisation. Une correspondance non ambiguë avec le catalogue, les alias ou les libellés de tickets existants est présélectionnée. Les quantités et montants détectés sont des propositions : la quantité totale peut être calculée avec le facteur du produit. Les remises ambiguës restent à compléter. Le brouillon est affiché dans l’application. Après vérification, « Ajouter au master » transmet le master enrichi à Apps Script puis recharge les données. Les photos ne sont pas enregistrées.

Le choix des formats de tickets, les stratégies existantes et la procédure pour en ajouter une sont décrits dans [`docs/scan-strategies.md`](docs/scan-strategies.md).

Pour activer l’onglet, définissez `SCAN_PASSWORD` dans les secrets Streamlit. En local, créez `.streamlit/secrets.toml` (sans le versionner) :

```toml
SCAN_PASSWORD = "choisir-un-mot-de-passe"
```

Sur Streamlit Community Cloud, ajoutez la même clé dans les secrets de l’application. Ce mot de passe protège l’accès à l’interface de scan ; il ne remplace pas un système complet de gestion des utilisateurs. Les modèles CPU sont téléchargés au premier usage depuis la source officielle BOS et mis en cache temporairement. La première lecture nécessite une connexion et peut être longue. `packages.txt` fournit les bibliothèques système pour Linux.

Sur les exemples testés en local, la lecture a pris plusieurs secondes par photo et moins d’une seconde pour les deux PDF contenant du texte. Les PDF sans texte utilisent l’OCR et peuvent consommer davantage de mémoire ; avant cette optimisation, le pic observé sur deux PDF de deux pages atteignait environ 1,6 Go. La disponibilité et la consommation mémoire sur Streamlit Community Cloud restent à vérifier après déploiement.


### Configurer l’ajout au master

Le fichier [`integrations/google-apps-script/Code.gs`](integrations/google-apps-script/Code.gs) contient la version du script avec lecture et écriture. Dans Apps Script, remplacer le code existant par ce fichier et renseigner `FOLDER_ID` avec l’identifiant du dossier Drive. Dans les propriétés du script, créer `WRITE_TOKEN` avec un secret long et aléatoire. Déployer ensuite une nouvelle version de l’application Web en conservant les autorisations nécessaires à la lecture et à la modification du fichier Drive.

Ajouter le même secret aux secrets Streamlit :

```toml
APPS_SCRIPT_WRITE_TOKEN = "même-secret-que-WRITE_TOKEN"
```

L’URL Apps Script de lecture et d’écriture est `APPS_SCRIPT_URL` (variable d’environnement ; la valeur par défaut reste utilisée si elle n’est pas définie). L’ajout reste désactivé si le secret est absent. Le script vérifie ce secret avant toute écriture ; ne pas le placer dans le dépôt. Le nouveau master est construit à partir des données chargées dans la session : actualiser Drive avant l’ajout si le fichier a changé ailleurs. Si une requête échoue ou expire, actualiser Drive et vérifier le ticket avant de réessayer.

Les ajouts créent un nouveau fichier dans le même dossier : `grocery_audit_master_v4_r000001.json`, puis `..._r000002.json`, etc. La version `v4` indique le schéma ; `r` indique la révision du fichier. Les anciens fichiers restent dans Drive. La lecture choisit d’abord la version la plus élevée, puis la révision la plus élevée et enfin la date de modification. Un ancien fichier sans suffixe `_r` a la révision 0. Un nouveau fichier v4 créé ailleurs sans numéro de révision ne prend donc pas le dessus sur une révision v4 déjà présente : pour l’utiliser, il faut lui donner une révision supérieure.
