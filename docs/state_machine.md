# Machine à états

GameManager est l’unique propriétaire de la machine. TypingAgent ouvre sa fenêtre locale uniquement après la préparation et l’accusé d’affichage de la même manche.

| État | Événement et garde | Action et état suivant |
| --- | --- | --- |
| MENU | Quatre agents Python et Whiteboard découverts, mappings et scène prêts, `start` valide | Nouveau gameId, PV remis à `vieMaximale`, score à 0, nouvelle manche → PREPARATION. |
| PREPARATION | Premier résultat valide du joueur ou du bot | Mémoriser le résultat → PLAYING. |
| PLAYING | Second résultat valide de la manche active | Arbitrage atomique, perte de 1 PV pour le perdant, +1 point si le joueur gagne → GAME_OVER à zéro PV, sinon ROUND_RESULT. |
| ROUND_RESULT | Délai `delaiEntreManchesMs` écoulé | Nouveau roundId et publication → PREPARATION. |
| GAME_OVER | `start` ou `restart` valide | Nouvelle partie → PREPARATION. |
| PREPARATION / PLAYING / ROUND_RESULT | `restart` valide | Invalider partie et manche, remettre le score à zéro et les PV à `vieMaximale`, démarrer une nouvelle partie. |
| Tout état | Déconnexion d’un agent requis ou absence de résultat complet 30 s après l’entrée en PREPARATION | Annuler la partie en cours sans dégât supplémentaire, invalider les échéances → MENU. |

GameManager reste en `PREPARATION` jusqu’au premier résultat. TypingAgent distingue localement préparation, saisie ouverte à `manche(start)` et résultat émis. DisplayAgent et TypingAgent rapprochent les messages arrivant dans le désordre par leurs UUID. Lorsqu’une manche est retirée, TypingAgent publie `manche(cancel)`, qui annule sa simulation éventuelle dans BotAgent.

- En préparation, au menu, en intermanche et en fin, les textes ordinaires ne produisent aucun résultat. Pendant la fenêtre ouverte, TypingAgent ignore une saisie locale associée à une ancienne manche et les mots issus des manches précédentes de la partie. Une réponse incorrecte donne un retour et autorise un nouvel essai. Le premier mot correct ou la notification de fin du bot ferme la saisie.
- Une commande `start` en cours est ignorée. GameManager déduplique `commandId` et compare `targetGameId` à sa partie courante. Une remise à zéro invalide les réponses, affichages et minuteries précédents.
- Pour un démarrage dans un ordre quelconque, attendre la découverte des cinq agents et leur connaissance mutuelle avant d’autoriser le jeu. Préparer Whiteboard et vérifier la scène avant le premier accusé d’affichage. Republier le dernier `etatPartie` à la découverte d’un consommateur. Après une déconnexion, éliminer l’état de l’ancienne incarnation et repasser par le menu. Exclure les valeurs de chat et de commande préchargées à la connexion, puis traiter les nouvelles écritures.
- Écarter les résultats dupliqués, hors manche ou contradictoires. Le délai de surveillance empêche une attente indéfinie. Toute temporisation capture le gameId et le roundId concernés et les revérifie avant d’agir.
