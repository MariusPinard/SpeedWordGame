# Implémentation de SpeedWordGame

## Génération depuis le modèle

Le modèle de référence est `models/SpeedWordGame_circle.igssystem`, sauvegardé par Circle v4.0.0-429. Dans sa vue, `links.mappings` enregistre chaque abonnement sous la forme `from` (consommateur), `fromInput`, `to` (producteur), `toOutput`.

Dans Circle v4.0.0-429, sélectionner un bloc agent, puis cliquer sur l’icône **</> Generate code** au-dessus du bloc. Dans **Code generation**, choisir **Python**, le modèle **1- Minimal agent** et vérifier le nom dans **Resources**. Ouvrir **Details**, utiliser le bouton dossier de **Code generation path** pour choisir un répertoire séparé, puis cliquer sur **Generate**. Répéter pour chacun des quatre agents. Cette procédure a généré le squelette officiel de GameManager. Ses déclarations de ports et son initialisation ont servi de contrôle pour l’adaptateur partagé. Une première génération a utilisé le dossier sandbox par défaut de Circle et y a créé un dépôt vide de commits. [Documentation officielle Ingescape Python](https://ingescape.com/ingescape-in-python/)

Le prototype utilise **le générateur personnalisé** `python scripts/generate_agents.py`. Il vérifie les sens et types des liens et produit les quatre points d’entrée de `agents/`, ainsi que les cinq fichiers JSON de `agents/mappings/`. L’option `--check` détecte un écart entre les artefacts versionnés et le modèle. Le fichier Circle ne contient plus les valeurs des sept paramètres. Les valeurs du contrat sont explicitement initialisées par `speedwordgame/runtime.py`.

## Exécution

Chaque point d’entrée charge sa définition via `definition_load_str` et ses mappings entrants via `mapping_load_str`. Quatorze liaisons s’appliquent aux agents Python. Les trois dernières sont entrantes dans Whiteboard et sont définies par Circle lors de l’intégration. `agents/mappings/Whiteboard.json` fournit leur export au format bibliothèque, utilisé par la doublure de test.

Les callbacks d’entrées, de découverte et de services déposent des événements horodatés. Une boucle unique par agent traite leur contenu et ses échéances. Les agents Python désactivent la demande de valeurs historiques pour éviter qu’un texte mémorisé démarre une partie. GameManager republie son état à la découverte d’un agent et quitte la partie si un participant disparaît.

## Chronométrage et arbitrage

1. GameManager émet `etatPartie(PREPARATION)` et `nouvelleManche`. TypingAgent publie `manche` en phase `prepare`. DisplayAgent peut recevoir les messages dans l’autre ordre, mais affiche le mot seulement quand les UUID concordent.
2. Whiteboard confirme la création du texte via `elementCreated`, ou sa modification via `actionResult(true)`. DisplayAgent confirme alors `affichagePret` avec les deux UUID. Cette réponse atteste l’opération applicative. L’API ne fournit pas d’information sur le moment où les pixels sont affichés.
3. TypingAgent ouvre la saisie à la réception de cette confirmation, relève `time.monotonic()` et émet `manche` avec `phase: "start"`. BotAgent simule sa durée à partir de cette notification sans bloquer la boucle. Son résultat contient sa durée virtuelle. Le calcul du gagnant exclut le temps de transport de la notification côté bot et ne compare aucune horloge absolue entre processus.
4. Si le bot termine et que TypingAgent n’a émis aucun résultat, TypingAgent publie `timeout`. Si une saisie correcte est arrivée entre l’échéance virtuelle du bot et la notification de son résultat, GameManager compare tout de même les deux durées. Le bot gagne en cas d’égalité. À la clôture ou au redémarrage, la phase `cancel` retire l’ancienne manche chez le bot.
5. Les deux résultats peuvent arriver dans n’importe quel ordre. GameManager applique les dégâts une seule fois après la paire courante. `PLAYING` est observable chez GameManager à la réception du premier résultat. L’ouverture effective est locale à TypingAgent, car le modèle ne route pas le message de démarrage vers GameManager.

## Validation et limites

- Les tests unitaires couvrent la logique, la cohérence du modèle et la confirmation de Whiteboard. Le test réseau lance les quatre agents avec le binding Ingescape 4.7.1 et une doublure qui répond aux services officiels. Il vérifie une manche gagnée par le joueur, une manche perdue, et la suppression d’un rectangle via l’ID retourné.
- L’essai Windows du prototype initial a validé le rendu, la destruction des rectangles, la défaite et la relance dans Whiteboard. L’exécution du scénario automatisé `whiteboard_smoke.igsscript` exige une licence d’exécution V&V valide. Le [guide de saisie](whiteboard_input.md) décrit le parcours actuel.
- Le jeton de service est contrôlé lorsqu’il est renvoyé. En l’absence de jeton, une seule requête graphique est en cours et l’UUID du Whiteboard est contrôlé. Si une modification de texte est explicitement rejetée, DisplayAgent tente de supprimer et recréer ce texte. Il suspend la scène si la suppression échoue ou si une réponse expire. Utiliser une scène de jeu dédiée avec un seul pilote graphique.
- Le panneau de saisie compare le mot seul et associe chaque envoi à la manche que TypingAgent a ouverte. Le [diagnostic de saisie](whiteboard_input.md) détaille les particularités du chat de compatibilité, du focus et de la portabilité. Le [guide de l’arène](medieval_arena.md) décrit les pièces destructibles, la mise à l’échelle et les mises à jour graphiques.
- Pour la suite, mesurer la latence bout en bout sur l’installation du cours, vérifier le parcours de saisie réel, automatiser un scénario de victoire et de redémarrage sur Whiteboard, puis améliorer le rendu dans Whiteboard.
