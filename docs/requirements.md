# Exigences de SpeedWordGame

| ID | Exigence | Critère d’acceptation prévu |
| --- | --- | --- |
| REQ-01 | Afficher un écran d’accueil dans Whiteboard et proposer trois difficultés. | L’accueil explique les trois commandes et chacune sélectionne la vitesse prévue. |
| REQ-02 | Afficher un nouveau mot français par manche et accepter sa saisie au clavier. | Un mot NFC de 4 à 10 caractères apparaît. Entrée vide le champ et transmet le mot seul à TypingAgent. |
| REQ-03 | Vérifier les tentatives et chronométrer la première saisie exacte. | Une faute donne un retour et une correction dans le délai reste admissible. Le champ garde le focus entre les manches. |
| REQ-04 | Simuler un bot dont la vitesse dépend du niveau. | À tirage neutralisé, un mot identique se termine plus vite en difficile qu’en facile. |
| REQ-05 | Attribuer une manche à un seul gagnant à partir d’une origine temporelle commune. | Avec 1 000 ms côté bot, 999 ms donne la manche au joueur, 1 000 ms et un dépassement donnent la manche au bot. L’ordre réseau des deux résultats ne change pas l’issue. |
| REQ-06 | Initialiser deux châteaux à 10 PV et afficher leurs PV et le score. | Un gain joueur incrémente le score de 1. Chaque manche retire exactement 1 PV au perdant. |
| REQ-07 | Représenter la destruction progressive dans Whiteboard. | Chaque château comporte 10 formes au réglage standard. Une perte de PV retire une forme du château concerné, identifiée par la réponse de création. |
| REQ-08 | Terminer à zéro PV et permettre de recommencer. | Écrans victoire et défaite vérifiés. Une nouvelle partie rétablit les châteaux, 10 PV par joueur et le score à zéro. |
| REQ-09 | Isoler les manches et les parties. | Une tentative locale hors manche ou un résultat dupliqué ne modifie aucun PV. Les mots sont uniques dans la partie. |
| REQ-10 | Tolérer les ordres de démarrage différents et les indisponibilités. | Démarrer les agents dans des ordres distincts. Tant qu’un agent manque, la partie ne s’ouvre pas. Après une rupture, retourner au menu sans dégâts supplémentaires. |
| REQ-11 | Conserver les interfaces Whiteboard fournies et rendre le modèle portable. | Classe identique à la référence et absence d’adresse, de commande de lancement et de chemin absolus liés à une machine. |
| REQ-12 | Utiliser Circle pour contrôler l’intégration avant génération. | Ouverture à cinq agents, 17 mappings conservés après sauvegarde et réouverture, services graphiques et saisie humaine confirmés. |

REQ-11 se vérifie structurellement lors de cette phase. REQ-12 relève du contrôle manuel dans Circle. REQ-01 à REQ-10 servent à la V&V après implémentation, avec essais Whiteboard anticipés pour REQ-02 et REQ-07. La [table de câblage](architecture.md#mappings-attendus) relie les exigences aux ports et aux services.
