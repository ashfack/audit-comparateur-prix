# Vérification du passage au format v4 — application 2.1.0

Date : 30 novembre 2026. L’application accepte exclusivement
`4.0_GROCERY_AUDIT`. Le master v3 est rejeté ; aucun convertisseur transitoire
n’est conservé. Aucun déploiement, remplacement du master distant ou push Git
n’est effectué par ces vérifications.

## Environnement et commandes

Python 3.12, Streamlit 1.67.0, pandas 3.1.1, Altair 6.3.0 et requests 2.34.2.
Les dépendances sont définies dans pyproject.toml ; requirements-dev.txt
installe les outils de développement.

```bash
ruff check .
ruff format --check .
python -m pytest -q
```

Résultat : **50 tests réussis, 0 échec, 0 ignoré**. Le lint et le format passent.
La couverture de lignes n’est pas mesurée ; aucun outil de couverture n’est
configuré dans ce projet.

## Tests automatisés hors ligne

Les données et résultats sont des objets typés ; leur lecture par les vues
et l’absence de compatibilité Mapping sont vérifiées.

Le jeu fictif tests/fixtures/master.json est en v4. Les tests couvrent les packs,
quantités, dates, types invalides, identifiants, montants, fidélité, annulations,
unités et prix négatifs. Les ajouts vérifient notamment :

- Refus explicite de la version v3 et de l’ancienne unité source u.
- Correspondance des clés des dictionnaires avec canonical_id.
- Le récapitulatif summary ne détermine pas les indicateurs.
- Priorité du brut explicite sur un recalcul et précision du prix normalisé.
- Démo v4 complète de 3 tickets de 3 lignes, dont une annulée.
- Recherche du catalogue par les libellés de product_aliases, sans répétition des métadonnées.
- Invalidation d’un ancien instantané de session après mise à jour de l’application.

Les tests Streamlit AppTest couvrent les quatre onglets, filtres, recherches,
réinitialisation des choix, jeu vide et échec d’actualisation suivi d’une reprise.
Une interaction ne relit pas la source ; une panne retire l’ancien instantané.
Les contrôles HTTP, JSON, réseau et délai total sont conservés.

L’oracle JavaScript tests/fixtures/legacy-results.json reste inchangé. Le test
projette explicitement ses noms historiques vers les noms v4 pour comparer les
valeurs métier des tickets et lignes, huit périmètres et trente combinaisons
historiques du comparateur. Les anciens noms de champs et l’ancienne unité de
cet oracle sont traités uniquement dans le test. Aucune lecture v3 n’existe
dans le code applicatif.

## Validation sur les fichiers personnels fournis

Le master v4 a été lu depuis le fichier local fourni, sans copie dans le dépôt.
Le schéma JSON Draft 2020-12 a été vérifié avec jsonschema, puis appliqué au
master v4, à docs/demo.json et au jeu de tests : les trois sont conformes.
jsonschema est un outil d’analyse utilisé ici, pas une dépendance runtime ajoutée.

| Indicateur v4 | Résultat |
|---|---:|
| Produits | 128 |
| Règles d’alias / libellés | 23 / 44 |
| Tickets | 20 |
| Lignes actives / annulées | 142 / 1 |
| Brut déclaré | 883,66 € |
| Déductions déclarées | 66,42 € |
| Net payé | 817,24 € |
| Fidélité acquise | 17,51 € |
| Net après fidélité acquise | 799,73 € |
| Alertes de rapprochement | 0 |
| Informations | 0 : l’annulation expliquée ne génère plus d’alerte |

Le moteur v3 inchangé a été extrait du Git HEAD de départ dans un répertoire
temporaire hors du dépôt et exécuté sur le master v3. Les résultats du moteur
v4 final sur le master v4 sont identiques sur **34 périmètres et 1 020
comparaisons** (modes net/brut/après fidélité, unités et option plusieurs achats).
Les indicateurs et synthèses par enseigne sont aussi identiques. Les arrondis
binaires historiques du comparateur restent conservés.

Le refus du véritable master v3 par le lecteur final a été confirmé séparément.

## Interface sur le master v4 réel

AppTest a exécuté les quatre vues avec le master réel injecté au niveau du
chargement, sans relecture du service distant. Les contrôles ont confirmé :

- Affichage des 20 tickets et du net payé de 817,24 €.
- Filtre à l’unité : 33 produits et 34 relevés.
- Changement de gamme et mode de comparaison brut sans exception.

Les interactions natives sont également couvertes avec les données fictives.
Aucun contrôle visuel dans un navigateur ni vérification mobile n’a été refait
pour cette migration. L’exécution AppTest isolée hors suite a émis l’avertissement
Streamlit attendu de contexte absent sur le thread principal ; la suite pytest
complète n’émet pas d’avertissement.

## Limites de validation et basculement

Le véritable endpoint Apps Script n’a pas été relu pour cette migration. Le
fichier qu’il sert doit être remplacé par le master v4 lors du basculement :
une réponse v3 déclenche désormais une erreur explicite. Le transport HTTP,
l’URL, la source unique, l’absence d’import et les fonctionnalités natives de
Streamlit restent conservés.

Les tests CI s’exécuteront après publication sur GitHub. Le déploiement
Streamlit Community Cloud et le remplacement du fichier dans Drive ne sont
pas réalisés par cette validation locale.
