# Audit UI Local inference (avant refonte, 2026-12-28)

Mesures : page vivante http://100.111.115.112:8435 (1240+ lignes HTML injectée), 7 services, 10 modèles
llama déclarés, 32 modèles installés en 8 catégories, 19 niveaux, 7 modèles mesurés, 4 nœuds dans le
diagramme. Captures avant : `/tmp/li_before/{light,dark,menu,hw,node,bench,mobmenu}`. `pixel-shot --step probe`
(448 tactile) : 0 petite cible, 0 texte < 12 px, 0 débordement (mais 1 sélecteur natif et glyphes).

## Linter (`slop_check.py page/`)
- 17 FAIL : couleurs littérales hors `:root` dans `ai.css` (lignes 3, 14, 29, 31, 37–41, 137–138, 155, 185, 207–209).
- 1 FAIL : `<select>` natif pour les conteneurs de logs (`index.html:309`).
- 4 WARN : dégradés CSS (`ai.css:96,98,185`), tiret cadratin dans le texte de confirmation (`index.html:285`).

## Problèmes produit / UX (priorisés)
1. **Chrome non neutre** : en sombre, canvas `#000`, cartes `#1c1c1e` avec ombre ; bleu Apple en bouton
   primaire partout (Start, Load, Back to automatic) ; 8 badges de catégorie violets/verts/rouges/roses.
2. **Glyphes comme icônes** : `⋯` en `summary` du menu de chaque service, chevrons CSS, puces `•` dans les
   détails matériels ; icônes hétérogènes (stroke 1.9, 2, logos colorés).
3. **Sélecteur natif** dans la boîte de logs (conteneurs multiples), pas dans le thème, pas de clavier maison.
4. **Verbosité** :
   - « Load by hand (5) » déplie un paragraphe « GPU arbiter (egpu) » avec chaînes `A · B · C` et le bloc
     « Automatic names (5) » avec phrase d'explication, puis « Loading a model unloads the ones that do not fit
     with it . » (espace avant le point).
   - Chaque tuile modèle empile 5 lignes (nom sur 3, running, level, uncensored, contexte) dans 76 px ; les
     noms longs (specs entre parenthèses) débordent dans la fiche et les boutons de la fiche matériel.
   - Fiche matériel : `<pre>` monospace de prose avec puces `•` et boutons `Load <nom complet de 110 caractères>`
     en bleu plein, les uns sous les autres (plusieurs boutons primaires).
   - Légende des benchmarks en puces empilées avec noms complets ; notes ` · ` ; onglet vitesse chargé.
   - `nextRun` et descLine joignent avec ` · ` ; textes de confirmation avec ` — `.
5. **États manquants** :
   - Pas d'état de chargement initial (page blanche avant `/api/status`, le marqueur `/*INITIAL*/` a disparu
     côté serveur) ; état serveur injoignable = simple texte gris `Server unreachable` sans action.
   - Logs : « Loading… », « Could not read the log: … » sans bouton Réessayer ; « (empty) » brut.
   - Pas d'état vide pour une liste de services ou de modèles vide (Jour 1) ; « API unreachable » en texte
     gris sans piste.
   - Détail modèle : valeur `level 5/5` sans barre lisible en fiche (`--p` masqué par dégradé), pas de focus
     géré à l'ouverture des dialogues (anneau bleu sur Close), dialogues sans `aria-modal` implicite ok.
6. **Accessibilité / tactile** :
   - Contrastes : `--ok` clair sur carte blanche = 4,38:1 (< 4,5 pour du texte `running:`) ; muted/faint
     proches du seuil selon fond ; focus outline bleu 3 px épais ; `#theme` sans label clair sur mobile.
   - Cibles tactiles : summary `⋯` petit visuellement ; labels de menu 32 px de haut ; segmented control
     40 px (44 en coarse) ; picker de logs natif.
   - `h1` 700 34 px, `b` 700, `.hw-pct` 700 : graisses hors barème 400–600 ; eyebrow `.gpu-title` en
     capitales + letter-spacing.
   - `details.act` : fermeture au clic extérieur et Échap ok, mais le menu mobile n'a pas de bouton fermer
     accessible (close existe, ok) ; focus du `summary` non restauré après fermeture par clic.
7. **Iframe hub** : titre et thème masqués, mais le bouton Benchmarks est injecté par `HOOKS.top` avant
   `#theme` ; en mode hub le padding haut reste 16 px (ok) ; à vérifier après refonte.
8. **Divers** : titre de page « Services » remplacé par « Local inference » ok ; meta theme-color
   `#000000` en sombre (à passer `#141414`) ; police 15 px / 13 px, pas d'échelle claire ; `--r` 18 px
   partout (cartes, dialogues, menus) sans hiérarchie ; pas de `prefers-reduced-motion` sur les cellules
   animées et le bus ? (présent sur 5 sélecteurs, à compléter) ; `overflow-x: clip` absent du body ;
   `.bub` 11 px (< 12 px déclaré) ; `min-width:0` manquant par endroits dans les flux flex.

## Ce qui reste au premier plan
- Diagramme matériel (signature), Services (besoin d'action d'abord, arrêtés, groupe), Modèles installés
  (groupes repliables, tuiles calmes), bouton Benchmarks, choix de thème.
- Replié : noms complets et descriptions (title / fiche / menu), bloc arbitre et alias automatiques sous
  « Load by hand », tables de benchmarks dans la modale à onglets, mesures par processus dans la fiche matériel.

## Après refonte (2026-12-28)

- `slop_check.py page/` : 0 FAIL, 0 WARN (avant : 17 FAIL, 4 WARN).
- Captures après : `/tmp/li_after/{light,dark,menu2,hw2,hwram,node,bench,logs2,pickm,mmenu,offline,logerr,empty2,hub,hand}` ;
  `pixel-shot` 448 tactile `probe` : 0 petite cible, 0 texte < 12 px, 0 champ < 16 px, 0 scroll horizontal.
- Tests : `python3 -m unittest discover -s tests` 123 OK (dans un scope systemd user, l'agent garde egpu refuse
  sinon), `node --test tests/picker.test.cjs plugins/context-window/context.test.mjs plugins/pi/local-model-wait.test.mjs`
  11 OK, `ruff check . egpu` OK.
- `docs/page.png` régénéré (1280x780, capture réelle de la nouvelle page).
- Clavier : picker thème ouvert par Entrée, flèche + Entrée choisissent (thème `light` enregistré), Échap ferme et
  rend le focus ; picker de conteneur de logs (options `comfy_web`, `comfy_worker (stopped)`) ; menu `⋯` en
  feuille basse sur mobile avec bouton Close ; erreurs réseau : bandeau + Retry (page) et Retry (logs).

## Open Canvas calm chrome review (2026-12-29)

Checklist from `emoubarak/browsie@1e55564` and `@28cecc1`, decided per view of `page/index.html` and `page/ai.css`:

| View | Decision | What was done / why |
| --- | --- | --- |
| Page header and tools | Partial | The page header was already borderless and the tools are a ghost Benchmarks button plus the quiet theme picker, so no composer change applies here. List-row hairlines stay to separate flat service and model rows. |
| Service rows (status and actions) | Apply | The boxed `.state` chips (`background` / `padding` / `border-radius`) became inline state text beside the single leading `.dot`; busy dots get a short opacity pulse and no heavy working card. Menu header bottom border and label top border removed; spacing separates them. |
| Server-unreachable notice | Apply | `.banner` is no longer a tinted full-width box: one inline danger dot, concise text and a ghost Retry button. |
| Hardware diagram and model status | Partial | `.alert` banners (arbiter off, live view unavailable, unreadable data) lost their tinted box and duplicate warning glyph: one inline dot plus text. The existing lightweight tile ring and wire animations are kept, with reduced-motion still turning them off. The diagram itself is the signature moment and keeps its surface card. |
| Logs, hardware detail and benchmark dialogs | Partial | Removed the `dialog header` bottom border, the `.tabs` bottom divider and the leftover top-only tab radius; tabs are quiet rounded pills now. Data-table row hairlines and internal detail row separators stay because they carry structure, not chrome. |
| Text composer / floating bottom bar | Not applicable | The page has no text composer, floating composer or bottom action bar. |
| Touch and accessibility | Not applicable (kept as is) | Existing `@media (pointer:coarse)` 44 px rules, 16 px input rule (no text inputs on this page), focus rings, keyboard picker/dialog handling and `prefers-reduced-motion` rules are unchanged. |

Verification captures: `docs/shots/desktop-light.png`, `desktop-dark.png` and `desktop-dark-bench.png` (1440 px), `mobile-light.png`, `mobile-dark.png` (390 px); `docs/page.png` and the README embed were refreshed from the new desktop light capture. `slop-check page/` reports 0 FAIL, 0 WARN.
