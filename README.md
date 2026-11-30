# Audit des tickets — Google Sites

Application de consultation des tickets et de comparaison des prix unitaires.
**Google Apps Script est l’unique source de données.** Il n’existe aucun import
manuel, cache persistant ou jeu de données de secours dans la page publiée.
Chaque ouverture ou actualisation recharge Apps Script.

Les sources sont séparées pour faciliter les modifications. La livraison reste
**un seul fichier HTML**, à copier dans le bloc d’intégration Google Sites.
Ce projet est indépendant de l’application Bank Analysis. Il est installé dans `perso-ia/grocery-audit/`.

## Utilisation immédiate dans Google Sites

1. Ouvrir `dist/audit-tickets.html` dans un éditeur de texte.
2. Copier **tout le contenu**.
3. Dans Google Sites, utiliser **Insérer → Intégrer → Intégrer du code**.
4. Remplacer le contenu du bloc existant, prévisualiser puis publier le site.
5. Vérifier le badge « Application 1.2.0 », « Drive OK », les totaux et le filtre à l’unité.

Il n’y a pas d’assets locaux supplémentaires à héberger. La page conserve les
services externes de la version initiale : Tailwind pour les utilitaires CSS,
Chart.js 4.4.3 pour les graphiques et Google Fonts pour les polices. Elle nécessite
aussi l’accès réseau à Apps Script. **Un HTML unique ne signifie pas un fonctionnement hors ligne.**
La compilation locale de Tailwind et l’intégration des bibliothèques pourront faire
l’objet d’une évolution distincte ; cette livraison conserve le fonctionnement visuel existant.

Le JSON personnel utilisé pour la vérification n’est inclus ni dans le projet ni
dans le HTML. Seule l’URL de déploiement Apps Script est configurée dans la page.
Cette URL est visible par tout visiteur : les droits sur les données restent à gérer côté Apps Script.

## Modifier et générer

Prérequis : **Node.js 22 ou plus récent**. Aucune installation npm n’est nécessaire
pour générer, tester ou contrôler un JSON.

Depuis ce dossier :

```bash
node --test tests/*.test.js
node build.mjs
```

Équivalent si `npm` utilise la bonne version de Node :

```bash
npm run check
```

Sur le poste utilisé pour cette livraison, `node` dans le PATH pointait sur une ancienne
version. Les vérifications ont utilisé `/opt/homebrew/bin/node` (v25.6.1).

**Ne pas modifier `dist/audit-tickets.html` directement** : la génération écrase ce
fichier. Le fichier `audit-tickets.html` du dossier parent est l’ancienne correction
ponctuelle ; le livrable de ce projet est celui de `grocery-audit/dist/`.

Pour une prévisualisation locale du fichier généré :

```bash
python3 -m http.server 8765 --bind 127.0.0.1 --directory dist
```

Ouvrir ensuite `http://127.0.0.1:8765/audit-tickets.html`. Cette prévisualisation
appelle le véritable Apps Script. La compatibilité des droits, des redirections et
du contexte d’intégration doit aussi être vérifiée dans l’aperçu Google Sites.

## Où intervenir ?

| Besoin | Fichier |
|---|---|
| Changer l’URL Apps Script ou le délai maximal | `src/config.js` |
| Modifier le HTML, les textes ou l’ordre des écrans | `src/page.html` |
| Modifier le style propre à la page | `src/styles.css` |
| Adapter un champ du JSON ou ajouter un contrôle | `src/data.js` |
| Modifier une formule, le filtrage ou le comparateur | `src/calculations.js` |
| Modifier l’état des filtres et sa remise en cohérence | `src/state.js` |
| Modifier les formats de nombres, dates et libellés | `src/format.js` |
| Modifier les filtres globaux | `src/views/controls.js` (`GLOBAL_FILTERS`) |
| Modifier une icône | `src/views/icons.js` (`ICON_PATHS`) |
| Modifier les en-têtes, cellules, badges, alias ou cartes des graphiques communs | `src/views/components.js` |
| Modifier les options et séries des graphiques | `src/views/charts.js` |
| Modifier un écran | `src/views/dashboard.js`, `comparator.js`, `tickets.js`, `catalog.js` |
| Modifier l’enchaînement, les événements ou le chargement | `src/app.js` |
| Modifier les exports | `src/exports.js` |
| Modifier les notifications ou les métadonnées | `src/ui.js` |
| Modifier l’assemblage du fichier final | `build.mjs` |

Le point d’entrée `startApp()` reçoit un client Drive ; les calculs reçoivent leurs
données en arguments et ne consultent ni le DOM ni le réseau. Les vues ne lisent
que le format normalisé. Les dépendances sont explicites via les imports ESM.
La documentation métier détaillée est dans [`docs/data-contract.md`](docs/data-contract.md).

## Contrôles et comportement en erreur

- Une seule lecture Drive à la fois ; boutons de synchronisation désactivés pendant la lecture.
- Délai maximal de 20 secondes, incluant la lecture du corps JSON.
- Échec réseau, HTTP, JSON ou schéma : erreur visible, données précédentes retirées,
  exports désactivés, bouton de nouvelle tentative. Aucun retour silencieux à une autre source.
- Formats et valeurs nécessaires invalides : erreur avec ticket et ligne.
- Écarts de montants, prix normalisés incohérents ou produits absents : panneau de contrôles visible.
- Une vue en erreur n’empêche pas les autres de se rafraîchir.
- Chart.js indisponible : les tableaux et KPI restent consultables et un message explique l’absence des graphiques.
- Les mois, enseignes, catégories et gammes viennent des données ; un filtre disparu est réinitialisé.
- Le JSON exporté est la réponse originale de Drive ; le CSV contient les lignes actives du périmètre global.
  La recherche locale d’un écran ne modifie pas le périmètre de cet export CSV.

## Tests et contrôle d’un vrai fichier

```bash
node --test tests/*.test.js
node audit-data.mjs /chemin/vers/master.json
```

Les 30 tests automatisés utilisent des données fictives et aucun service distant.
Ils couvrent notamment les packs multiples, les unités `u`/`unit`, les annulations,
les filtres, les formats incorrects, les rapprochements, les exports et le client réseau.
Le contrôle CLI ne réécrit jamais le JSON et ne l’envoie à aucun service.
La génération est déterministe : mêmes sources, même HTML.

Un contrôle navigateur facultatif est fourni dans `tests/browser-smoke.mjs`.
Il utilise une installation existante de Playwright et de Chromium, ou un Chrome
indiqué par `CHROME_PATH`. Il ne fait **aucun appel au vrai Apps Script** : sa
réponse HTTP est remplacée par le fichier local choisi pour le test.

```bash
node tests/browser-smoke.mjs
node tests/browser-smoke.mjs /chemin/vers/master.json
```

Si Playwright n’est pas installé dans ce projet, `PLAYWRIGHT_MODULE` peut désigner
le chemin absolu de son module ESM existant. `CHROME_PATH` peut désigner l’exécutable
de Chrome. Les captures générées dans `artifacts/` restent locales et ne doivent pas
être partagées si elles contiennent des données personnelles.

Ce contrôle vérifie le HTML assemblé dans une iframe, les onglets, le filtre à
l’unité, le dépliage, l’export du JSON original et le cycle échec/nouvelle tentative.
Il prend également des captures aux largeurs de 1440 et 390 pixels. Une iframe
locale ne remplace pas la vérification finale dans Google Sites.

Le relevé de vérification de cette livraison est dans [`docs/validation.md`](docs/validation.md).

## Réduction des répétitions (version 1.2.0)

Chaque tableau déclare maintenant ses colonnes une seule fois dans sa vue : cette
liste définit les titres, l’ordre, l’alignement et le contenu des cellules.
`tableHead()` et `tableRows()` utilisent la même liste, y compris le nombre de
colonnes du message vide. Exemple :

```js
const columns = [
  column('Produit', 'canonical_name'),
  column('Quantité', 'norm_qty', { align: 'right' }),
];
document.getElementById('head').innerHTML = tableHead(columns);
document.getElementById('body').innerHTML = tableRows(items, columns);
```

`column()` échappe les valeurs texte automatiquement. Les cellules composées
utilisent explicitement l’option `render`, dont le HTML est écrit dans la vue avec
les données échappées via `escapeHtml()`. `amountColumns()` fournit les quatre
colonnes monétaires communes (brut, remise, net, fidélité) ; ses options préservent
les libellés et signes propres au détail du ticket.

Les filtres se définissent dans `GLOBAL_FILTERS` (`src/views/controls.js`) : une
entrée contient la clé dans l’état, l’identifiant HTML, le libellé et l’option globale.
Le même composant construit les champs, remplit leurs options, branche leurs
événements et les réinitialise. Les icônes sont centralisées dans `ICON_PATHS`
(`src/views/icons.js`). Les recherches de tickets et de catalogue partagent
`matchesSearch()` (`src/format.js`).

Les quatre graphiques partagent leurs options, leurs infobulles monétaires et la
gestion de leurs instances. Les cartes des graphiques sont décrites dans
`DASHBOARD_PANELS` (`src/views/components.js`). Les libellés et couleurs des gammes
sont définis dans `TIER_STYLES` (`src/format.js`). Le graphique et le tableau des
enseignes utilisent la même agrégation (`summarizeStores` dans `src/calculations.js`).

Mesure du HTML assemblé, sans minification :

| Version | Lignes | Octets |
|---|---:|---:|
| 1.0.0 | 1 888 | 99 901 |
| 1.1.0 | 1 797 | 95 582 |
| 1.2.0 | 1 710 | 90 764 |

La comparaison avec la livraison 1.1.0 a vérifié 16 scénarios navigateur : valeurs,
tableaux, recherches, graphiques et infobulles conservés. Elle peut être rejouée
si un ancien HTML est disponible :

```bash
node tests/browser-parity.mjs /chemin/vers/ancien.html /chemin/vers/master.json
```

Ce contrôle utilise la même installation facultative de Playwright que le test
navigateur précédent. Il ne publie rien et simule la réponse du service Apps Script.

## Ajouter une évolution

1. Modifier les sources concernées et les règles documentées si nécessaire.
2. Ajouter un test si une règle métier, un contrat ou un traitement d’erreur change.
3. Exécuter les tests, puis générer le HTML.
4. Incrémenter `APP_VERSION` dans `src/config.js` et la version de `package.json` pour une livraison.
5. Copier le HTML généré dans Google Sites et vérifier l’aperçu avant publication.

Le petit assembleur accepte les imports locaux nommés sur une seule ligne et les
exports nommés de fonctions, classes et constantes. Un nouveau module doit être
ajouté dans `SOURCE_FILES` de `build.mjs`, après ses dépendances. Les syntaxes non
prises en charge font échouer la génération explicitement.
