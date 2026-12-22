# Implémentation de SpeedWordGame

## Génération depuis le modèle

Le modèle de référence est `models/SpeedWordGame_circle.igssystem`, sauvegardé par Circle v4.0.0-429. Dans sa vue, `links.mappings` enregistre chaque abonnement sous la forme `from` (consommateur), `fromInput`, `to` (producteur), `toOutput`.

Dans Circle v4.0.0-429, sélectionner un bloc agent, puis cliquer sur l’icône **</> Generate code** au-dessus du bloc. Dans **Code generation**, choisir **Python**, le modèle **1- Minimal agent** et vérifier le nom dans **Resources**. Ouvrir **Details**, utiliser le bouton dossier de **Code generation path** pour choisir un répertoire séparé, puis cliquer sur **Generate**. Répéter pour chacun des quatre agents. Cette procédure a généré le squelette officiel de GameManager. Ses déclarations de ports et son initialisation ont servi de contrôle pour l’adaptateur partagé. Une première génération a utilisé le dossier sandbox par défaut de Circle et y a créé un dépôt vide de commits. [Documentation officielle Ingescape Python](https://ingescape.com/ingescape-in-python/)

Le prototype utilise **le générateur personnalisé** `python scripts/generate_agents.py`. Il vérifie les sens et types des liens et produit les quatre points d’entrée de `agents/`, ainsi que les cinq fichiers JSON de `agents/mappings/`. L’option `--check` détecte un écart entre les artefacts versionnés et le modèle. Le fichier Circle ne contient plus les valeurs des sept paramètres. Les valeurs du contrat sont explicitement initialisées par `speedwordgame/runtime.py`.

## Exécution

Chaque point d’entrée charge sa définition via `definition_load_str` et ses mappings entrants via `mapping_load_str`. Quatorze liaisons s’appliquent aux agents Python. Les trois dernières sont entrantes dans Whiteboard et sont définies par Circle lors de l’intégration. `agents/mappings/Whiteboard.json` fournit leur export au format bibliothèque, utilisé par la doublure de test.

Les callbacks d’entrées, de découverte et de services déposent des événements horodatés. Une boucle unique par agent traite leur contenu et ses échéances. Les agents Python désactivent la demande de valeurs historiques pour éviter qu’un texte mémorisé démarre une partie. GameManager republie son état à la découverte d’un agent et quitte la partie si un participant disparaît.

Le panneau Tkinter du processus TypingAgent présente le menu, la partie et la fin. Jouer et Rejouer passent par la même émission de `commande` que le chat. Le panneau attend un état GameManager valide et la présence des quatre autres agents. La difficulté du menu suit les commandes textuelles de choix. À la fin de chaque partie, le sélecteur de revanche est initialisé à la difficulté officielle de la partie terminée. Le choix reste local jusqu’au clic sur **Rejouer**, qui transmet la commande `restart` avec la difficulté sélectionnée. L’adaptateur rattache le clic à l’identifiant affiché afin d’écarter une demande restée en file après un retour au menu.

Le panneau transmet la saisie complète lorsque le joueur valide par Entrée. TypingAgent normalise alors le texte en Unicode NFC. Whiteboard affiche le mot et le retour après une tentative erronée.

La découverte suit les UUID par nom. GameManager republie un état à révision croissante. En V2, `etatPartie` comprend aussi l’UUID facultatif `managerId` afin de distinguer les révisions d’un nouveau processus de celles de l’ancien. Si l’état arrive avant la notification de découverte, l’adaptateur le retient jusqu’à la découverte de son émetteur. Les anciens messages v1 sans ce champ restent lisibles. TypingAgent et DisplayAgent écartent la partie abandonnée et attendent un nouvel état autorisé.

## Chronométrage et arbitrage

1. Après **Jouer**, TypingAgent attend trois secondes avant d’envoyer la commande existante. Whiteboard reste au menu pendant ce décompte local. **Rejouer** et les commandes textuelles démarrent directement.
2. GameManager émet `etatPartie(PREPARATION)` et `nouvelleManche`. TypingAgent publie `manche(prepare)`. DisplayAgent affiche le mot seulement quand les UUID concordent.
3. Whiteboard confirme la création du texte via `elementCreated`, ou sa modification via `actionResult(true)`. DisplayAgent confirme alors `affichagePret` avec les deux UUID. Lorsque le cartouche est prêt, DisplayAgent peut acquitter le mot avant les mises à jour des châteaux et du score. La confirmation porte sur l’opération applicative. Le délai jusqu’à l’affichage physique dépend de Whiteboard.
4. TypingAgent ouvre la saisie à réception de `affichagePret`, initialise son chrono monotone et émet `manche(start)`. BotAgent initialise sa simulation à réception de ce message. La première réponse correcte du joueur et la fin de simulation du bot empruntent leurs ports de résultat existants.
5. GameManager applique les dégâts au premier résultat valide qu’il reçoit. En cas d’arrivée rapprochée, l’ordre de traitement réseau décide du gagnant. GameManager publie le résultat puis prépare dès le même traitement le mot suivant, ou publie `GAME_OVER` à zéro PV. TypingAgent émet `manche(cancel)` à la clôture pour arrêter toute simulation encore active.

## Statistiques et records

GameManager reste la source du score et des manches gagnées et perdues. Les manches gagnées sont les PV retirés au bot, les manches perdues les PV retirés au joueur. TypingAgent compte ses réponses correctes et erronées pour les manches dont il reçoit le résultat officiel. Les textes avant GO, les commandes, les anciens mots ignorés par le filtre du jeu et les manches abandonnées sont exclus du calcul. Les résultats d’une même manche ne sont comptés qu’une fois.

La précision des réponses vaut `correctes / (correctes + erronées)`. Le temps moyen vaut `somme des durées des réponses correctes / réponses correctes`. Un dénominateur nul donne une valeur indisponible.

Le meilleur score par difficulté est enregistré à `GAME_OVER`, sur un thread du processus TypingAgent. `records.json` contient `version: 1` et un objet `scores` dont les clés sont `easy`, `normal` et `hard`. Le répertoire est créé au premier record. Un verrou protège la mise à jour concurrente et un fichier temporaire est remplacé atomiquement dans le même répertoire. Un fichier absent ou invalide est traité comme un historique vide. Les données persistées contiennent uniquement la version et les scores.

| Système | Chemin du profil |
| --- | --- |
| Windows | `%LOCALAPPDATA%/SpeedWordGame/records.json` |
| Ubuntu et autres Linux | `$XDG_DATA_HOME/speedwordgame/records.json` ou `~/.local/share/speedwordgame/records.json` |
| macOS | `~/Library/Application Support/SpeedWordGame/records.json` |

## Validation et limites

- Les tests unitaires couvrent le décompte au lancement, l’arbitrage, le passage immédiat à la manche suivante et l’acquittement du mot. Le test réseau lance les quatre agents avec Ingescape 4.7.1 et une doublure qui répond aux services officiels. Il vérifie une manche gagnée, une manche perdue, la suppression d’un rectangle et le remplacement de Whiteboard par un processus avec un nouvel UUID pendant une partie.
- L’essai Windows du prototype initial a validé le rendu, la destruction des rectangles, la défaite et la relance dans Whiteboard. L’exécution du scénario automatisé `whiteboard_smoke.igsscript` exige une licence d’exécution V&V valide. Le [guide de saisie](whiteboard_input.md) décrit le parcours actuel.
- DisplayAgent traite une opération graphique à la fois et vérifie l’UUID du Whiteboard et le jeton lorsqu’il est renvoyé. Si la réponse à une modification de texte est négative, il tente de supprimer puis recréer le texte. En cas d’échec, il tente au plus une reconstruction après deux secondes si Whiteboard a démontré qu’il renvoie les jetons. Cette reconstruction exige des jetons valides. Une reconnexion réinitialise les identifiants, les appels en attente et la tentative de récupération. Le service `clear` prépare la scène dédiée avant sa reconstruction.
- Le panneau de saisie compare le mot seul et associe chaque envoi à la manche que TypingAgent a ouverte. Le [diagnostic de saisie](whiteboard_input.md) détaille les particularités du chat de compatibilité, du focus et de la portabilité. Le [guide de l’arène](medieval_arena.md) décrit les pièces destructibles, la mise à l’échelle et les mises à jour graphiques.
- Le test réseau utilise le binding natif et simule Whiteboard. Contrôler sur la version du cours la latence de révélation des mots et le rendu des dégâts lors de manches très rapprochées.
