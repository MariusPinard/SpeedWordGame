# Contrats d’interface

## Agents SpeedWordGame

Les ports ci-dessous sont de type STRING sauf indication contraire. Les paramètres sont déclarés sous `attributes`.

| Agent | Entrées | Sorties | Paramètres | Services exposés |
| --- | --- | --- | --- | --- |
| GameManager | `commande`, `resultatJoueur`, `resultatAdversaire` | `nouvelleManche`, `etatPartie` | `vieMaximale` INTEGER 10, `delaiEntreManchesMs` INTEGER (attribut historique du modèle) | Aucun |
| TypingAgent | `texteChat`, `nouvelleManche`, `resultatAdversaire`, `affichagePret`, `etatPartie` | `commande`, `manche`, `resultatJoueur`, `retourSaisie` | `langue` STRING fr, `longueurMinMot` INTEGER 4, `longueurMaxMot` INTEGER 10 | Aucun |
| BotAgent | `manche` | `resultatAdversaire` | `caracteresParSeconde` DOUBLE 1.8, `variabilite` DOUBLE 0.10 au lancement Python | Aucun |
| DisplayAgent | `etatPartie`, `manche`, `retourSaisie`, `largeurTableau` INTEGER, `hauteurTableau` INTEGER | `titre`, `couleurFond`, `etiquettesVisibles` BOOL, `affichagePret` | Aucun | `elementCreated(elementId: INTEGER)`, `actionResult(succeeded: BOOL)`, `getWhiteboardSizeResult(width: INTEGER, height: INTEGER)` |

## Messages

`texteChat` contient le texte brut observé et les sorties de présentation vers Whiteboard sont des valeurs simples. Les autres chaînes portent un objet JSON avec `v: 1`. La première colonne donne le nom du port. Les clés des objets JSON et leurs valeurs conventionnelles conservent leur orthographe de la version 1. Le paramètre `vieMaximale` alimente le champ JSON `maxHealth`. Champs obligatoires ci-dessous. Ignorer les objets mal formés, champs obligatoires invalides et versions inconnues. IDs de partie et de manche en UUID. Durées en millisecondes entières, difficulté parmi `easy`, `normal`, `hard`. Les événements de manche portent tous `gameId` et `roundId`.

| Message | Champs en plus de `v` |
| --- | --- |
| `commande` | `commandId` UUID, `action` = `start` ou `restart`, `difficulty`, `targetGameId` UUID ou null au menu initial. |
| `nouvelleManche` | `gameId`, `roundId`, `difficulty`. |
| `manche` | Champs de `nouvelleManche`, `phase` = `prepare`, `show`, `start` ou `cancel`, `word` chaîne. Le décodeur v1 accepte la phase historique `show` et son champ facultatif `countdownMs`. Seule la phase `start` lance le bot. |
| `resultatAdversaire` | `gameId`, `roundId`, `completionMs` entier strictement positif. Durée virtuelle publiée à la fin de la simulation. |
| `affichagePret` | `gameId`, `roundId`. Accusé applicatif de révélation. |
| `resultatJoueur` | `gameId`, `roundId`, `status` = `correct` ou `timeout`, `elapsedMs` entier ≥ 0 pour `correct`, null pour `timeout`. Le résultat historique `timeout` reste décodable. Le bot clôt la manche en publiant directement son résultat. |
| `retourSaisie` | `gameId`, `roundId`, `code` = `incorrect`. |
| `etatPartie` | `revision` entier croissant par incarnation de GameManager, `state` = `MENU`, `PREPARATION`, `PLAYING`, `ROUND_RESULT` ou `GAME_OVER`, `gameId`, `roundId`, `difficulty`, `maxHealth`, `playerHealth`, `botHealth`, `score`, `winner` = `player`, `bot` ou null. Les identifiants, la difficulté et le gagnant peuvent être null lorsqu’ils sont sans objet. V2 fournit aussi `managerId` (UUID facultatif de l’instance réseau GameManager). |

Dans le panneau de saisie, `/easy`, `/normal` et `/hard` choisissent le niveau pour la prochaine partie. `/start` démarre depuis le menu ou la fin, `/restart` remet la partie à zéro et `/help` affiche l’aide. Les raccourcis `/jouer facile|normal|difficile` et `/recommencer facile|normal|difficile` combinent ces actions. Taper uniquement le mot, par exemple `château`, puis Entrée. TypingAgent normalise le mot en NFC et respecte la casse et les accents. Le panneau associe en interne chaque tentative à la manche ouverte au moment de la saisie. Voir les [limites du texte brut relayé par le chat](whiteboard_input.md).

BotAgent additionne le temps de réaction et la durée de frappe du profil choisi. Le paramètre `caracteresParSeconde` calibre les trois vitesses proportionnellement à la vitesse nominale de Normal. `variabilite` multiplie la durée de frappe par un facteur uniforme entre `1 - variabilite` et `1 + variabilite`. Le résultat en millisecondes est arrondi et reste stable pour la manche. Voir les [profils de difficulté](medieval_arena.md).

## Whiteboard officiel

Entrées STRING `title`, `backgroundColor`, `chatMessage`, `ui_command`. Autres entrées `clear` IMPULSION et `labelsVisible` BOOL. Sorties INTEGER `windowWidth`, `windowHeight`, `whiteboardWidth`, `whiteboardHeight`. Sorties STRING `lastChatMessage`, `lastAction`, `ui_error`, `click`. Aucun paramètre déclaré.

Dans la table, S = STRING, D = DOUBLE, I = INTEGER, B = BOOL. Les arguments sont dans l’ordre exact du modèle.

| Service | Arguments | Réponse |
| --- | --- | --- |
| `setTitle` | title S | |
| `setBackgroundColor` | color S | |
| `getWindowSize` | — | getWindowSizeResult(width I, height I) |
| `getWhiteboardSize` | — | getWhiteboardSizeResult(width I, height I) |
| `chat` | message S | |
| `chatAs` | name S, message S | |
| `snapshot` | — | snapshotResult(base64Png DATA) |
| `clear` | — | |
| `addShape` | type S, x D, y D, width D, height D, fill S, stroke S, strokeWidth D | elementCreated(elementId I) |
| `addText` | text S, x D, y D, color S | elementCreated(elementId I) |
| `addImage` | base64 DATA, x D, y D, width D, height D | elementCreated(elementId I) |
| `addImageFromUrl` | url S, x D, y D | elementCreated(elementId I) |
| `remove` | elementId I | actionResult(succeeded B) |
| `translate` | elementId I, dx D, dy D | actionResult(succeeded B) |
| `moveTo` | elementId I, x D, y D | actionResult(succeeded B) |
| `setStringProperty` | elementId I, property S, value S | actionResult(succeeded B) |
| `setDoubleProperty` | elementId I, property S, value D | actionResult(succeeded B) |
| `getElementIds` | — | elementIds(jsonArray S) |
| `getElements` | — | elements(jsonArray S) |
| `showLabels`, `hideLabels` | — | |

DisplayAgent crée rectangles et textes, puis indexe les identifiants renvoyés par rôle (texte du mot, bloc du château joueur, etc.). Il applique ensuite `setStringProperty(id,"text",…)` pour le texte et `remove(id)` pour la destruction. Utiliser les dimensions positives reçues ou demander `getWhiteboardSize` à la connexion. Prévoir un appel graphique en attente à la fois et vérifier l’émetteur Whiteboard. Vérifier si le jeton d’appel est propagé dans cette version avant de s’appuyer dessus. Après un délai expiré sans corrélation fiable, arrêter la séquence et resynchroniser la scène avant de reprendre. Une réponse tardive pourrait sinon être associée à un autre élément.

Le README enseignant contient la coquille `lastChatMessgae` et cite `chatbot`. Les deux modèles déclarent `lastChatMessage`, `chat` et `chatAs`. Aucun service de lecture horodatée ou d’ouverture atomique du chat et de la scène n’est déclaré. La présence d’une zone de saisie humaine dans l’application installée reste à vérifier.
