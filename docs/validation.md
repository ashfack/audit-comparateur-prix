# Vérification de la migration Streamlit 2.0.0

Date : 30 novembre 2026. Référence : version HTML/JavaScript 1.2.0 du commit
initial `88452e9`. Aucun déploiement externe n’est effectué par ces vérifications.

## Environnement et commandes

Python 3.12, Streamlit 1.67.0, pandas 3.1.1, Altair 6.3.0, requests 2.34.2.
Les versions et les outils de test sont déclarés dans `pyproject.toml`.
`requirements.txt` installe le package éditable ; `requirements-dev.txt` ajoute l’extra `dev`.

```bash
ruff check .
ruff format --check .
python -m pytest -q
```

Résultat : **38 tests réussis, 0 échec, 0 ignoré, aucune alerte Python**.
Le lint et la vérification du format passent. La couverture de lignes n’est pas mesurée.

Les tests vérifient les packs multiples, formats numériques et booléens, données
invalides, doublons, unités, annulations, rapprochements, promotions, arrondis,
échecs HTTP/JSON/réseau. Les tests `AppTest` couvrent les quatre onglets,
les filtres, leur remise en cohérence, les recherches, les jeux vides et le cycle
actualisation échouée/nouvelle tentative. Les changements de widgets ne relisent pas
la source. Un échec retire l’instantané précédent.

## Structure du package

Le code applicatif est dans `src/grocery_audit/`, y compris la composition de l’interface.
Le `app.py` à la racine délègue à `grocery_audit.app.main()` pour conserver le point
d’entrée attendu par les hébergeurs Streamlit. Le package est installé avec pip ;
les tests n’ajoutent pas le dossier source à `sys.path`. `requirements.txt` installe
le package pour Streamlit Community Cloud. Les règles métier et le contrat JSON sont inchangés.

## Parité automatisée hors ligne

`tests/fixtures/legacy-results.json` capture les résultats de l’ancienne version
sur les données fictives de `master.json`. Le test Python compare :

- Tous les champs normalisés et les catégories de contrôles.
- Huit périmètres : totaux, tickets, lignes actives et synthèse des enseignes.
- Trente combinaisons du comparateur : trois modes de prix, cinq sélections d’unité
  et l’option plusieurs achats activée/désactivée.

L’interface et le serveur Python n’ont pas besoin de Node.js. Les messages de
contrôle peuvent être reformulés ; leurs codes et niveaux sont conservés.

## Lecture réelle et comparaison complète

La lecture du JSON personnel fourni initialement est désormais bloquée par les
droits du dossier Downloads. Une lecture directe **du véritable Apps Script configuré**
a donc été effectuée pour la validation. Aucun ticket n’a été modifié.
La réponse a été conservée temporairement hors du projet et n’est pas publiée.

| Indicateur | Résultat Python et JavaScript |
|---|---:|
| Tickets | 20 |
| Lignes actives | 142 |
| Brut déclaré | 883,66 € |
| Déductions déclarées | 66,42 € |
| Net payé | 817,24 € |
| Fidélité acquise | 17,51 € |
| Net après fidélité acquise | 799,73 € |
| Alertes de rapprochement | 0 |
| Informations | 1 : annulation incluse dans les totaux du ticket 7 |

**34 périmètres réels et 30 combinaisons du comparateur** ont été comparés à la
version JavaScript : normalisation, choix de filtres, tickets retenus, lignes,
montants, agrégations et observations identiques. Les arrondis binaires historiques
du comparateur sont conservés (notamment 4,7375 → 4,737).

## Contrôle navigateur

Streamlit a été démarré localement et testé avec Chrome headless. Le transport
Apps Script a été remplacé par un serveur HTTP local renvoyant la réponse réelle
précédemment obtenue ; les actions de test n’ont donc pas relu le service réel.

Contrôles réussis :

- Totaux réels, absence d’import de fichier et quatre vues natives.
- Filtre à l’unité : **33 produits, 34 relevés**.
- Pas de relecture HTTP lors d’un changement de filtre ou d’une recherche.
- Dépliage/repliage des tickets et recherche du catalogue.
- Affichage aux largeurs 1440 et 390 pixels.
- Panne HTTP 503 : anciens montants retirés ; nouvelle tentative réussie.
- Aucune erreur JavaScript relevée dans le navigateur.

Les captures sont locales et exclues de Git.

## Suppression des exports

Les boutons et traitements d’export CSV et JSON source sont retirés, ainsi que le
test CSV dédié et les assertions d’export des tests d’interface. L’instantané de
session ne conserve plus de copie brute destinée à l’export ; les métadonnées
d’Apps Script restent accessibles dans les données normalisées.
Les contrôles natifs de Streamlit restent disponibles.

## Découpage des vues

Le module unique `views.py` est remplacé par le package `views/` : `dashboard.py`,
`comparator.py`, `tickets.py` et `catalog.py` contiennent chacun une vue.
`filters.py` gère le périmètre global et `common.py` centralise les tableaux,
cartes KPI, formats et sélecteur synchronisé. Les imports sont explicites dans
`grocery_audit/app.py`. Les 38 tests existants passent après ce découpage.
Le découpage ajoute des imports et des en-têtes ; il facilite la navigation dans
le code sans prétendre réduire le nombre total de lignes.

## Taille et limites

L’application passe d’environ **1 718 lignes de sources HTML/CSS/JavaScript** à
**998 lignes de Python**  soit environ **42 % de moins**, avec formatage lisible
Ruff (110 colonnes), sans minification. Ce comptage exclut tests, documentation,
bibliothèques, outil CLI de diagnostic et livrable HTML généré.
La validation et les règles métier restent explicites ; la réduction se concentre
sur la présentation et la gestion des interactions.

Le déploiement cible Streamlit Community Cloud avec `app.py` à la racine et
`requirements.txt` pour l’installation. Il n’a pas encore été créé. Les tests CI
seront exécutés sur GitHub après publication des modifications.
