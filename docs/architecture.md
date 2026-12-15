# Architecture

| Agent | Responsabilité |
| --- | --- |
| GameManager | Détient la partie, la manche courante, les PV et le score. Ordonne les manches et arbitre les résultats. |
| TypingAgent | Interprète le chat, sélectionne les mots français, valide les saisies et mesure les durées sur une horloge monotone. |
| BotAgent | Calcule une durée de saisie simulée selon la longueur et la difficulté. Publie une seule valeur stable par manche. |
| DisplayAgent | Affiche l’accueil, le mot, les châteaux, les PV, le score, les retours et le résultat. Confirme à TypingAgent que Whiteboard a accepté l’affichage du mot. |
| Whiteboard | Agent enseignant. Affiche la scène et relaie le chat. Fournit les services de création, modification et suppression. |

## Mappings attendus

| Sortie | Entrée | Type |
| --- | --- | --- |
| `Whiteboard.lastChatMessage` | `TypingAgent.texteChat` | STRING |
| `Whiteboard.whiteboardWidth` | `DisplayAgent.largeurTableau` | INTEGER |
| `Whiteboard.whiteboardHeight` | `DisplayAgent.hauteurTableau` | INTEGER |
| `TypingAgent.commande` | `GameManager.commande` | STRING |
| `TypingAgent.resultatJoueur` | `GameManager.resultatJoueur` | STRING |
| `TypingAgent.manche` | `BotAgent.manche` | STRING |
| `TypingAgent.manche` | `DisplayAgent.manche` | STRING |
| `TypingAgent.retourSaisie` | `DisplayAgent.retourSaisie` | STRING |
| `GameManager.nouvelleManche` | `TypingAgent.nouvelleManche` | STRING |
| `GameManager.etatPartie` | `DisplayAgent.etatPartie` | STRING |
| `BotAgent.resultatAdversaire` | `GameManager.resultatAdversaire` | STRING |
| `DisplayAgent.titre` | `Whiteboard.title` | STRING |
| `DisplayAgent.couleurFond` | `Whiteboard.backgroundColor` | STRING |
| `DisplayAgent.etiquettesVisibles` | `Whiteboard.labelsVisible` | BOOL |
| `BotAgent.resultatAdversaire` | `TypingAgent.resultatAdversaire` | STRING |
| `DisplayAgent.affichagePret` | `TypingAgent.affichagePret` | STRING |
| `GameManager.etatPartie` | `TypingAgent.etatPartie` | STRING |

Les ports `texteChat` et `retourSaisie` couvrent REQ-02 et REQ-03. Les échanges `nouvelleManche`, `manche`, `affichagePret` et les deux résultats couvrent REQ-04, REQ-05 et REQ-09. `commande` et `etatPartie` couvrent REQ-01, REQ-06, REQ-08 et REQ-10. Les services de rendu et leurs réponses couvrent REQ-07.

DisplayAgent appelle aussi les services de Whiteboard. Les trois services de réception déclarés sur DisplayAgent accueillent les réponses. Les appels et leurs réponses transitent par le mécanisme de services Ingescape.

## Synchronisation

1. GameManager publie `etatPartie(PREPARATION)` et `nouvelleManche`. TypingAgent choisit un mot et publie `manche` en phase `prepare`.
2. DisplayAgent attend que les deux identifiants de manche concordent, affiche le mot, puis émet `affichagePret` après une réponse positive de Whiteboard.
3. TypingAgent prend la réception de cette confirmation pour origine monotone, ouvre la saisie et émet `manche(start)`. BotAgent démarre son délai à réception de cette notification et publie sa durée à l’échéance. TypingAgent publie la première saisie correcte ou un `timeout` à réception du résultat du bot si aucune saisie correcte n’a été acceptée. Une saisie incorrecte laisse la fenêtre ouverte. GameManager compare les durées, même si la notification du bot est reçue après son échéance virtuelle. L’égalité à la milliseconde revient au bot.
4. GameManager attend la paire de résultats de la manche active, dans n’importe quel ordre. Il valide les identifiants, compare les temps et applique au plus une fois le résultat et les dégâts, dans le même traitement sérialisé. Aucun temps absolu ne circule entre machines.

Le texte peut être visible légèrement avant la confirmation. La saisie locale est horodatée à Entrée dans le processus TypingAgent. La saisie de compatibilité via le chat est horodatée à son arrivée et inclut le délai réseau du chat. Le [panneau local](whiteboard_input.md) conserve les 17 mappings du modèle.
