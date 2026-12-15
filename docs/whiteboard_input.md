# Saisie dans la fenêtre de jeu

## Diagnostic

Dans Whiteboard Windows, le panneau de droite affiche les messages reçus. La version observée expose les menus File et Debug, les commandes de scène et le réglage de connexion. Aucun champ de composition ni option d’activation de la saisie n’a été trouvé. Le Writer de la démo pousse un texte dans l’entrée `chatMessage`. L’application le présente dans l’historique puis le publie sur `lastChatMessage`, relié à `TypingAgent.texteChat`. Le script enseignant vérifie ce chemin. [Modèle de démonstration](../references/WhiteboardDemo.igssystem) · [Script Whiteboard](../references/Whiteboard.igsscript)

`ui_command` est une entrée de commande de rendu. La démo avancée l’utilise pour animer la couleur du fond et celle du titre. Les services déclarés agissent sur les éléments de scène et le chat. Les exemples ne documentent ni créer un champ de saisie ni capter Entrée. [Démo avancée](../references/WhiteboardDemo_advanced.igssystem)

Le dépôt GitLab cité dans le cours n’a pas pu être résolu depuis cet environnement. L’index Whiteboard du cours propose des paquets par système et des ressources de démonstration. La disponibilité du code source de cette application et les droits de modification n’ont pas pu être confirmés. [Distribution du cours](https://repository.ingescape.com/upssitech/Whiteboard/) · [Dépôt Whiteboard indiqué par le cours](https://gitlab.ingescape.com/learn/whiteboard)

## Panneau de saisie

Le champ est une petite fenêtre Tk du processus TypingAgent, superposée à Whiteboard sur Windows. Whiteboard conserve son exécutable et effectue tout le rendu du jeu. Le panneau suit sa fenêtre quand elle est au premier plan et cesse de se superposer quand l’utilisateur bascule vers une autre application. Tk gère l’édition, les accents et Entrée. Si Windows bloque le premier transfert de focus, un clic dans le champ suffit. Sur Linux et macOS, placer le panneau manuellement et le garder actif. La politique de placement peut varier selon le gestionnaire de fenêtres. Cette intégration visuelle ne modifie pas Whiteboard et ne demande aucune compilation personnalisée.

Entrée horodate la validation avec `time.monotonic()`, vide le champ et dépose le texte dans la file de TypingAgent. La file conserve en interne les identifiants de la manche présentée au panneau. TypingAgent refuse une entrée associée à une autre manche. Au changement de manche, le panneau efface une réponse partiellement saisie et préserve une commande commencée par `/`. Le modèle, les ports et les 17 mappings restent ceux de la plateforme validée.

## Limites du chronométrage

L’origine logique du joueur et du bot reste l’ouverture déclenchée après `affichagePret`. Whiteboard confirme une opération applicative. Le délai jusqu’à l’affichage physique peut varier. Le bot démarre sa simulation lorsque la notification lui parvient. L’arbitrage compare sa durée simulée à la durée mesurée du joueur, sans comparer d’horloges absolues. Si le transport du résultat du bot est retardé, une réponse arrivée entre son échéance virtuelle et sa notification peut être transmise, mais ne peut pas gagner.

Le chat historique reste un canal de compatibilité et ne fournit ni UUID ni instant d’envoi. Un ancien mot correct de la partie est distinct du mot courant grâce au tirage sans remise. Un texte retardé identique au mot courant, par exemple après redémarrage, reste indistinguable sur ce canal et pourrait être accepté pendant la fenêtre ouverte. Le panneau local évite cette ambiguïté pour les tentatives déjà associées à une manche. Avec un dictionnaire filtré trop court pour finir la partie, le jeu signale son épuisement. `/restart` réinitialise le tirage.

## Essai Windows

Ouvrir Whiteboard et Circle sur le même réseau, puis lancer `scripts/start_all.py` sans `--headless`. Revenir à Whiteboard et saisir `/jouer facile` dans le panneau. Observer un premier mot, le saisir avec Entrée, puis vérifier que le champ est vide et disponible à la manche suivante. Envoyer `/restart` depuis le même champ. Déplacer ou minimiser Whiteboard, puis le remettre au premier plan pour contrôler l’ancrage. La partie doit rester pilotable sans I/O Writer.
