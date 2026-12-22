# Exigences de SpeedWordGame

| ID | Exigence | Critère d’acceptation prévu |
| --- | --- | --- |
| REQ-01 | Afficher un accueil dans Whiteboard et un menu de lancement dans Tkinter. | Les trois difficultés sont sélectionnables. Jouer est disponible après découverte des agents et passe par la commande existante. |
| REQ-02 | Afficher un nouveau mot français par manche et accepter sa saisie au clavier. | Un mot NFC de 4 à 10 caractères apparaît. Entrée vide le champ et transmet le mot seul à TypingAgent. |
| REQ-03 | Vérifier les tentatives et chronométrer la première saisie exacte. | Une faute donne un retour et une correction dans le délai reste admissible. Le champ garde le focus entre les manches. |
| REQ-04 | Simuler un bot dont la vitesse dépend du niveau. | À tirage neutralisé, un mot identique se termine plus vite en difficile qu’en facile. |
| REQ-05 | Attribuer chaque manche au premier résultat valide reçu. | GameManager rend son verdict dès le premier résultat de la manche active. Les messages qui suivent pour la même manche sont écartés. |
| REQ-06 | Initialiser deux châteaux à 10 PV et afficher leurs PV et le score. | Un gain joueur incrémente le score de 1. Chaque manche retire exactement 1 PV au perdant. |
| REQ-07 | Représenter la destruction progressive dans Whiteboard. | Chaque château comporte 10 formes au réglage standard. Une perte de PV retire une forme du château concerné, identifiée par la réponse de création. |
| REQ-08 | Terminer à zéro PV et permettre de recommencer. | Écrans victoire et défaite vérifiés. Une nouvelle partie rétablit les châteaux, 10 PV par joueur et le score à zéro. |
| REQ-09 | Isoler les manches et les parties. | Une tentative locale hors manche ou un résultat dupliqué ne modifie aucun PV. Les mots sont uniques dans la partie. |
| REQ-10 | Tolérer les ordres de démarrage différents et les indisponibilités. | Démarrer les agents dans des ordres distincts. Une rupture interrompt la partie. Le retour des agents réactive le menu et un nouveau Whiteboard reconstruit l’arène. |
| REQ-11 | Conserver les interfaces Whiteboard fournies et rendre le modèle portable. | Classe identique à la référence et absence d’adresse, de commande de lancement et de chemin absolus liés à une machine. |
| REQ-12 | Utiliser Circle pour contrôler l’intégration avant génération. | Ouverture à cinq agents, 17 mappings conservés après sauvegarde et réouverture, services graphiques et saisie humaine confirmés. |
| REQ-13 | Afficher un décompte au lancement via Jouer. | Le premier mot est préparé après trois secondes dans Tkinter. Un redémarrage ou une déconnexion annule le décompte. Chaque manche s’ouvre dès `affichagePret`. |
| REQ-14 | Proposer un champ de saisie simple dans Tkinter. | La frappe, le collage et la suppression modifient uniquement le champ. Entrée valide la réponse et Whiteboard affiche les erreurs après validation. |
| REQ-15 | Présenter les statistiques et les records. | Le score et les manches proviennent de GameManager. Les réponses et leurs temps proviennent de la saisie. Seules les parties terminées peuvent modifier un record. |

REQ-11 se vérifie structurellement lors de cette phase. REQ-12 relève du contrôle manuel dans Circle. REQ-01 à REQ-10 servent à la V&V après implémentation, avec essais Whiteboard anticipés pour REQ-02 et REQ-07. La [table de câblage](architecture.md#mappings-attendus) relie les exigences aux ports et aux services.
