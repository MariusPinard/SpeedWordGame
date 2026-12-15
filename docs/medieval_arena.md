# Arène médiévale

La scène repose sur les rectangles, ellipses et textes de Whiteboard. Les fonds de barre, les socles et les enseignes sont permanents. Les deux châteaux utilisent la même géométrie et des palettes bleue et rouge. Le château victorieux reçoit des accents dorés. Le cartouche affiche le mot seul, sans identifiant interne.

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

Le remplissage de chaque barre conserve son identifiant et change de largeur et de couleur. À zéro le fond reste apparent. En rejouant, seules les pièces absentes sont recréées. Les IDs retournés sont conservés par rôle. Les opérations `addShape`, `addText`, `moveTo`, `setStringProperty`, `setDoubleProperty` et `remove` sont confirmées une par une. Après un délai expiré, la scène est suspendue pour éviter d’associer une réponse tardive à une autre opération. Le premier affichage effectue un `clear` dans une scène dédiée. Un redimensionnement actualise la scène existante, et une mise à jour après le signal `affichagePret` ne redémarre pas les chronomètres.

## Difficultés du bot

Les profils se règlent dans `speedwordgame/difficulty.py`. Facile utilise 1,1 caractère/s et 2 s de réaction, Normal 1,8 caractère/s et 1,2 s, Difficile 3 caractères/s et 0,5 s. Sans variation, un mot de sept caractères laisse respectivement 8,36 s, 5,09 s et 2,83 s. Le calcul est `réaction + longueur / vitesse × facteur`, avec un facteur uniforme entre 0,90 et 1,10 par défaut. Le modèle garde les attributs `caracteresParSeconde` et `variabilite`. Le premier calibre les vitesses autour de la valeur de Normal, le second agit seulement sur la frappe. Les agents Python initialisent les valeurs absentes de la sauvegarde Circle d’après cette configuration. Une vitesse modifiée très basse peut dépasser le délai de surveillance de la partie de 30 s.

## Validation visuelle

1. Lancer les agents sur une scène dédiée et ouvrir Whiteboard au premier plan. Vérifier la lisibilité de l’accueil et la présence de la zone de saisie.
2. Démarrer en Facile, vérifier le mot seul dans le cartouche, les PV au-dessus des châteaux et le numéro de manche. Gagner une manche puis en laisser échapper une et vérifier les transitions de texte, le retrait ciblé et les couleurs aux seuils 7, 4 et 1.
3. Vérifier la défaite à zéro, la mise en valeur du gagnant et la restitution des deux châteaux avec **Rejouer**.
4. Redimensionner la fenêtre et contrôler le centrage, les libellés de barre et l’espace du panneau Tk en bas à droite. Une aire de dessin d’environ 530 × 380 ou plus est préférable. Le titre intégré et les textes utilisent la police de Whiteboard. L’API `addText` ne fournit ni taille de police ni ancrage central, donc le centrage est estimé. Une très petite fenêtre ou une police système agrandie peut réduire la lisibilité.
5. Les tests pytest vérifient la géométrie, les changements de couleurs et l’état des éléments en mémoire. Le test réseau utilise une doublure Whiteboard pour vérifier les échanges. Sur Whiteboard Windows réel, un DisplayAgent isolé a affiché des états injectés et reçu les confirmations de rendu entre 10, 6, 3 et 0 PV, puis a reconstruit le château. Le contrôle visuel à 6 PV a confirmé la barre orange et la lisibilité des deux compteurs dans la fenêtre utilisée.
