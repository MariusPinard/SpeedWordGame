# Arène médiévale

La scène repose sur les rectangles, ellipses et textes de Whiteboard. Les fonds de barre, les socles et les enseignes sont permanents. Les deux châteaux utilisent la même géométrie et des palettes bleue et rouge. Le château victorieux reçoit des accents dorés. Le cartouche affiche le mot seul, sans identifiant interne.

## Score des manches

Whiteboard affiche le titre natif fourni par la sortie `titre`. Au-dessus du cartouche du mot, l’encadré contient uniquement les deux totaux, repérés par des accents bleus et rouges. Le verdict occupe une bande distincte sous l’encadré. Le total du joueur vient du champ `score` de GameManager. Le total du bot correspond à `maxHealth − playerHealth`, soit les PV retirés au joueur.

DisplayAgent garde le dernier résultat officiel de la partie pendant deux secondes à partir de sa réception. Un résultat plus récent remplace le verdict, et une répétition du même résultat ne prolonge pas son affichage. Le verdict final reste visible à `GAME_OVER`. **Rejouer** réinitialise le score et le verdict. Si Whiteboard se déconnecte, GameManager applique son retour au menu habituel. La scène reconstruite affiche alors le score du menu.

L’encadré utilise les opérations graphiques incrémentales de Whiteboard. Le prochain mot peut être acquitté avant la mise à jour visuelle du score. Les opérations graphiques sont confirmées une par une, ce qui peut décaler l’apparition du verdict lors d’un redimensionnement ou d’une réponse de service lente.

## Disposition et redimensionnement

L’arène utilise `whiteboardWidth` et `whiteboardHeight` ou la réponse à `getWhiteboardSize`. Ces dimensions concernent la zone de dessin, hors panneau latéral. Quand l’espace le permet, une ligne d’en-tête combine la manche et la difficulté. Le mot occupe un grand cartouche parchemin avec un contour sombre, suivi d’une instruction brève. Les PV, écrits sous la forme `9/10`, se placent à côté de la barre quand la largeur suffit. Dans le format étroit, le texte et la barre occupent deux bandes distinctes au-dessus des châteaux.

L’ancienne composition plaçait le score et le verdict à 24 unités l’un de l’autre dans un cadre de 56 unités. Elle plaçait la barre à 27 unités du point de départ du libellé de PV. Ces intervalles dépendaient d’une hauteur de texte supposée. La nouvelle géométrie réserve des bandes de 44 unités et au moins 8 unités de séparation au format courant. Le score reçoit son propre cadre de 56 unités pour une seule ligne. Sur une petite toile, les libellés sont abrégés et les éléments secondaires disparaissent selon l’espace disponible. Le mot, le score et les PV passent en premier. Les châteaux restent visibles quand leur hauteur disponible est suffisante.

Le service `addText` déclaré dans le modèle accepte le texte, deux coordonnées et la couleur. Le service `moveTo` déplace l’élément existant. Les signatures exposées ne spécifient ni police, ni taille, ni ancrage central. Lors de l’audit d’une toile Whiteboard de 680 × 483 sous Windows, `getElements` a renvoyé les coordonnées, le texte et la couleur des éléments, sans métriques de glyphes. La capture native a servi à ajuster l’estimation de centrage. Les réserves géométriques des tests restent indicatives et le rendu dépend de Whiteboard et de l’échelle Windows.

## Destruction

| PV restants | Pièce retirée |
| --- | --- |
| 9 | Créneau de la tour ouest |
| 8 | Partie supérieure du rempart |
| 7 | Créneau de la tour est |
| 6 | Couronne de la tour ouest |
| 5 | Partie est du rempart |
| 4 | Couronne de la tour est |
| 3 | Porte centrale |
| 2 | Tour est |
| 1 | Tour ouest |
| 0 | Dernière section du rempart |

Le remplissage de chaque barre conserve son identifiant et change de largeur et de couleur. À zéro le fond reste apparent. En rejouant, seules les pièces absentes sont recréées. Les IDs retournés sont conservés par rôle. Les opérations `addShape`, `addText`, `moveTo`, `setStringProperty`, `setDoubleProperty` et `remove` sont confirmées une par une. Après un échec, DisplayAgent tente une reconstruction différée si Whiteboard renvoie les jetons de service. Une reconnexion entraîne un `clear` dans la scène dédiée. Le rendu peut acquitter un nouveau mot avant la fin des mises à jour des châteaux. Un redimensionnement peut retarder cette confirmation si le cartouche est encore en cours de repositionnement.

## Difficultés du bot

Les profils se règlent dans `speedwordgame/difficulty.py`. Facile utilise 1,1 caractère/s et 2 s de réaction, Normal 1,8 caractère/s et 1,2 s, Difficile 3 caractères/s et 0,5 s. Sans variation, un mot de sept caractères laisse respectivement 8,36 s, 5,09 s et 2,83 s. Le calcul est `réaction + longueur / vitesse × facteur`, avec un facteur uniforme entre 0,90 et 1,10 par défaut. Le modèle garde les attributs `caracteresParSeconde` et `variabilite`. Le premier calibre les vitesses autour de la valeur de Normal, le second agit seulement sur la frappe. Les agents Python initialisent les valeurs absentes de la sauvegarde Circle d’après cette configuration. Une vitesse modifiée très basse peut dépasser le délai de surveillance de la partie de 30 s.

## Validation visuelle

1. Lancer les agents sur une scène dédiée et ouvrir Whiteboard au premier plan. Vérifier la lisibilité de l’accueil et la présence de la zone de saisie.
2. Démarrer en Facile et vérifier `Joueur 0 - 0 Bot`. Gagner une manche puis en perdre une. Vérifier le total de chaque côté, le verdict vert puis rouge, et sa disparition après environ deux secondes. Enchaîner deux réponses rapides et vérifier que le nouveau verdict remplace le précédent.
3. Vérifier le score et le verdict à zéro PV, puis le retour à `0 - 0` avec **Rejouer**. Reconnecter Whiteboard en cours de partie et contrôler que le menu reconstruit un seul encadré.
4. Redimensionner plusieurs fois et reconnecter Whiteboard. Vérifier le titre unique, la séparation entre le score et le verdict, les PV à côté des barres, ainsi que l’espace entre les barres et les tours. Répéter avec le facteur d’échelle Windows utilisé pour jouer.
5. Les tests pytest vérifient les bandes réservées, les marges et la gestion des identifiants. Le test réseau utilise une doublure Whiteboard. Vérifier les dimensions effectives des glyphes dans l’application Windows.
