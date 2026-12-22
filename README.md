# SpeedWordGame V2

SpeedWordGame est un jeu de rapidité au clavier réalisé à deux à l’UPSSITECH (Université de Toulouse). Le joueur affronte un bot dans Whiteboard. Chaque manche retire un point de vie au château perdant, jusqu’à la victoire ou la défaite.

Le [modèle sauvegardé par Circle](models/SpeedWordGame_circle.igssystem) décrit les cinq agents et leurs 17 mappings.

| Agent | Rôle |
| --- | --- |
| `GameManager` | Arbitre les manches et tient à jour les points de vie, le score et le résultat. |
| `TypingAgent` | Choisit les mots, reçoit les commandes et chronomètre la saisie dans le panneau Tkinter. |
| `BotAgent` | Simule le temps de frappe de l’adversaire selon la difficulté. |
| `DisplayAgent` | Pilote l’arène et attend que Whiteboard confirme l’affichage du mot. |
| `Whiteboard` | Affiche l’arène et répond aux services graphiques. Cette application est distribuée séparément. |

Après la publication, cloner le dépôt avec `git clone URL_DU_DEPOT SpeedWordGame`, puis se placer dans `SpeedWordGame` avant de suivre les instructions de sa plateforme.

## Installation Windows

1. Installer Python 3.12 x86-64 avec **Tcl/Tk and IDLE** et le lanceur `py`. Python.org fournit un installateur Windows 64 bits. [Python 3.12.10](https://www.python.org/downloads/release/python-31210/)
2. Télécharger et installer **Ingescape Circle v4** pour Windows. [Téléchargement de Circle](https://ingescape.com/get-ingescape/)
3. Récupérer l’archive Windows de Whiteboard fournie par le cours, l’extraire et lancer `Whiteboard.exe` depuis le dossier extrait. [Distribution Whiteboard du cours](https://repository.ingescape.com/upssitech/Whiteboard/)
4. Depuis la racine du clone, exécuter dans PowerShell les commandes suivantes. Fermer la fenêtre de démonstration Tk avant de poursuivre.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --only-binary=ingescape -r requirements.txt
.\.venv\Scripts\python.exe -m tkinter
```

## Installation Linux

Sous Ubuntu 24.04 x86-64, installer Python 3.12, `venv` et Tk depuis les paquets de la distribution. Sur une autre distribution, installer Tcl/Tk pour le même interpréteur Python 3.12. [Paquet Tk d’Ubuntu 24.04](https://packages.ubuntu.com/en/noble/python3-tk)

```sh
sudo apt update
sudo apt install python3.12 python3.12-venv python3-tk
```

Installer **Circle v4** et récupérer la distribution Linux de **Whiteboard** fournie par le cours pour l’architecture de la machine. Extraire les archives si nécessaire, conserver ensemble les fichiers de chaque application et lancer celle-ci depuis une session de bureau. Si le téléchargement du cours est indisponible, demander le paquet au responsable du cours. [Téléchargement de Circle](https://ingescape.com/get-ingescape/) · [Distribution Whiteboard du cours](https://repository.ingescape.com/upssitech/Whiteboard/)

Depuis la racine du clone, exécuter les commandes suivantes. Fermer la fenêtre de démonstration Tk avant de poursuivre.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install --only-binary=ingescape -r requirements.txt
.venv/bin/python -m tkinter
```

## Installation macOS

1. Installer Python 3.12 avec Tcl/Tk. L’installateur macOS `universal2` de python.org inclut Tk et prend en charge les processeurs Intel et Apple Silicon. [Python 3.12.10](https://www.python.org/downloads/release/python-31210/) · [Tcl/Tk sur macOS](https://www.python.org/download/mac/tcltk/)
2. Télécharger **Circle v4** pour macOS et récupérer **Whiteboard** auprès du cours. Ouvrir les images disque ou extraire les archives selon le format fourni, puis installer les applications `.app` dans **Applications**. Si Whiteboard est fourni uniquement pour Intel, demander au cours quelle version utiliser sur Apple Silicon. [Téléchargement de Circle](https://ingescape.com/get-ingescape/) · [Distribution Whiteboard du cours](https://repository.ingescape.com/upssitech/Whiteboard/)
3. Depuis la racine du clone, exécuter les mêmes commandes que sous Linux pour créer `.venv`, installer `requirements.txt` et ouvrir la fenêtre de démonstration Tk.

Les versions retenues sont Ingescape 4.7.1 et pytest 9.2.0. Pour CPython 3.12, Ingescape publie des paquets binaires pour Windows x86-64, Linux x86-64 avec glibc et macOS `universal2`. La disponibilité du paquet Python et celle des applications graphiques sont à vérifier séparément pour chaque architecture. [Paquets Ingescape 4.7.1](https://pypi.org/project/ingescape/4.7.1/)

## Lancement du jeu

1. Lister les interfaces reconnues par Ingescape. Reprendre le nom exact de l’interface active que Circle et Whiteboard utilisent sur cet ordinateur. Le lanceur sélectionne l’interface automatiquement si Ingescape n’en retourne qu’une. Si plusieurs interfaces sont présentes, il affiche leurs noms et attend un choix explicite. Une interface virtuelle ou une boucle locale peut aussi figurer dans cette liste.
2. Dans Circle, ouvrir `models/SpeedWordGame_circle.igssystem` via **File → Open a system…**. Sélectionner l’interface et le port **5670**, activer **Connect**, puis choisir **Connect this system**. Si Circle propose d’enregistrer les changements liés à la découverte, fermer le modèle sans les enregistrer.
3. Ouvrir une scène Whiteboard dédiée au jeu, car DisplayAgent efface la scène à la connexion. Connexion désactivée, cliquer sur le réglage réseau à droite de **Connect**, choisir la même interface dans **Network device**, régler le même port, puis activer **Connect**.
4. Lancer les quatre processus avec les commandes ci-dessous. Remplacer `NOM_INTERFACE` par le nom relevé à l’étape 1, en gardant les guillemets. Vérifier la découverte des cinq agents dans Circle et laisser Circle connecté pour l’application des trois mappings entrants de Whiteboard.

**Windows PowerShell**

```powershell
.\.venv\Scripts\python.exe scripts/start_all.py --list-devices
.\.venv\Scripts\python.exe scripts/start_all.py --device "NOM_INTERFACE" --port 5670
```

**Linux et macOS**

```sh
.venv/bin/python scripts/start_all.py --list-devices
.venv/bin/python scripts/start_all.py --device "NOM_INTERFACE" --port 5670
```

`IGS_DEVICE` et `IGS_PORT` peuvent fournir ces valeurs. Les arguments de la commande sont prioritaires. Le port est `5670` par défaut. Pour arrêter, revenir au terminal du lanceur et appuyer sur **Ctrl+C**, puis attendre les messages `Arrêt` des agents avant de déconnecter Circle et Whiteboard. Fermer le panneau de saisie arrête aussi le lanceur et les quatre agents.

## Jouer

- Dans le panneau **SpeedWordGame**, attendre la connexion des agents, choisir **Facile**, **Normal** ou **Difficile**, puis cliquer sur **Jouer**.
- Après **Jouer**, le panneau affiche **3 → 2 → 1 → GO !** avant le premier mot. Dès que Whiteboard affiche le mot et que le panneau ouvre la saisie, taper le mot puis valider par **Entrée**. La casse et les accents comptent. Le retour sur une réponse incorrecte apparaît après validation.
- Le premier résultat valide reçu par GameManager décide de la manche. Le mot suivant est préparé aussitôt et la partie s’arrête quand un château atteint zéro PV.
- Après une victoire ou une défaite, le panneau affiche le score, les statistiques et le record du niveau. La difficulté de la partie terminée est présélectionnée. Vous pouvez choisir **Facile**, **Normal** ou **Difficile**, puis cliquer sur **Rejouer** pour démarrer directement au niveau choisi. Les deux châteaux repartent à 10 PV et les records restent associés à leur difficulté.
- Si un agent se déconnecte, la partie est abandonnée et le panneau indique l’agent manquant. Le menu se réactive à la reconnexion. Si un processus Python s’arrête, le lanceur termine le groupe. Relancer alors la commande de démarrage.
- Sous Windows, le panneau s’ancre à Whiteboard au premier plan et reste accessible quand Whiteboard est absent. Sous Linux et macOS, placer les deux fenêtres côte à côte. Si nécessaire, cliquer dans le champ pour reprendre le focus.
- Les commandes `/start`, `/restart`, `/easy`, `/normal`, `/hard`, `/help` et leurs raccourcis restent disponibles dans le champ et via le chat de compatibilité. Voir le [guide de saisie et de chronométrage](docs/whiteboard_input.md).

La précision affichée correspond aux réponses correctes divisées par les réponses correctes et erronées prises en compte pendant la partie. Le temps moyen utilise uniquement les réponses correctes. Les records sont conservés dans le profil utilisateur, par difficulté. Voir le [calcul et les emplacements du fichier](docs/implementation.md#statistiques-et-records).

## Arène et difficultés

Whiteboard affiche un titre natif, un encadré pour le score et une ligne séparée pour le dernier verdict. Le verdict apparaît en vert ou en rouge pendant environ deux secondes et reste visible à la fin de la partie. Le mot occupe un cartouche distinct au-dessus des PV, des barres et des deux châteaux. Chaque château conserve ses dix pièces destructibles et s’adapte à l’espace de dessin disponible.

| Difficulté | Frappe du bot | Réaction |
| --- | ---: | ---: |
| Facile, par défaut | 1,1 caractère/s | 2 s |
| Normal | 1,8 caractère/s | 1,2 s |
| Difficile | 3 caractères/s | 0,5 s |

Le délai du bot additionne sa réaction et son temps de frappe. Seule la frappe varie de ±10 %. Les réglages sont dans [difficulty.py](speedwordgame/difficulty.py). Le [guide de l’arène](docs/medieval_arena.md) détaille les dix étapes de destruction et les contrôles visuels à effectuer dans Whiteboard.

## Tests

Les tests unitaires tournent sans bureau, Circle, Whiteboard ni découverte réseau. GitHub Actions exécute cette suite avec Python 3.12 sur Windows, Ubuntu et macOS et vérifie aussi l’installation du binding Ingescape et la cohérence des fichiers générés. Les commandes suivantes supposent l’environnement activé avec `.\.venv\Scripts\Activate.ps1` sous PowerShell ou `source .venv/bin/activate` sous Linux et macOS. On peut aussi utiliser directement le chemin Python de la section Lancement.

```sh
python scripts/generate_agents.py --check
python -m pytest -q --basetemp=.pytest_tmp
```

Le test `network` lance les quatre agents et une doublure Whiteboard sur un port dédié. Remplacer `NOM_INTERFACE` par un nom donné par `--list-devices`. Le test `gui` exerce le panneau Tk sur un bureau, ainsi que l’ancrage natif sous Windows, sans ouvrir l’application Whiteboard.

```powershell
$env:SWG_TEST_DEVICE = "NOM_INTERFACE"
$env:SWG_TEST_PORT = "15670"
python -m pytest -q -m network
$env:SWG_TEST_GUI = "1"
python -m pytest -q -m gui
```

```sh
SWG_TEST_DEVICE="NOM_INTERFACE" SWG_TEST_PORT=15670 python -m pytest -q -m network
SWG_TEST_GUI=1 python -m pytest -q -m gui
```

Pour une **validation manuelle complète**, lancer Circle, Whiteboard et les agents. Choisir les trois niveaux, essayer une frappe incorrecte, un collage accentué et une validation avant GO. Gagner et perdre des manches, aller jusqu’à la fin, vérifier les statistiques, **Rejouer** et relancer le jeu pour contrôler le record. Déconnecter Whiteboard en préparation, pendant le décompte puis en cours de frappe. Le reconnecter ou le rouvrir, vérifier les deux châteaux et repartir du menu. Sur Windows, tester aussi le focus et le déplacement du panneau. Sur Ubuntu et macOS, vérifier la découverte, le focus et la saisie accentuée. Le test automatisé réseau emploie une doublure Whiteboard.

Avec les agents démarrés et une licence V&V active, on peut aussi exécuter `igs --device "NOM_INTERFACE" --port 5670 --script tests/whiteboard_smoke.igsscript` (`igs.exe` sous Windows), en utilisant le chemin de l’exécutable fourni par Circle. Le jeu peut être lancé manuellement depuis le panneau sans exécuteur V&V. [Documentation V&V](https://ingescape.com/verification-validation-using-ingescape/)

## Dépannage

| Symptôme | Vérification |
| --- | --- |
| Agents absents dans Circle | Vérifier l’interface active et le même port dans les trois applications. Confirmer que **Network device** est renseigné dans Whiteboard. Tester sur une session locale autorisant la découverte UDP. Un VPN, un pare-feu, un bac à sable ou une interface virtuelle peut modifier le résultat. |
| Plusieurs instances portent le même nom | Garder un seul ensemble des quatre agents et un seul Whiteboard sur l’interface et le port de la partie. Utiliser un autre port pour les essais en parallèle. |
| Le panneau n’apparaît pas | Vérifier que TypingAgent tourne dans une session de bureau. Tester Tk avec `python -m tkinter`. L’option `--headless` lance les agents sans panneau pour les tests. |
| La commande n’a aucun effet | Attendre la découverte des cinq agents. Mettre le focus dans le panneau de saisie, puis appuyer sur Entrée. |
| Titre ou fond inchangés | Contrôler que Circle applique à Whiteboard les trois mappings entrants du modèle. |
| La scène est suspendue dans les journaux | Vérifier les réponses `elementCreated` et `actionResult`. Reconnecter Whiteboard sur une scène dédiée si la reconstruction automatique ne suffit pas. |
| L’environnement virtuel est inutilisable | Vérifier la version de Python et le chemin de son installation. Recréer un environnement avec Python 3.12 64 bits si l’interpréteur a été déplacé. |
| `pip` ne trouve pas Ingescape | Vérifier Python 3.12 et l’architecture. La commande d’installation exige un paquet binaire Ingescape adapté à la plateforme. |
| Les accents des journaux sont mal affichés | Utiliser un terminal UTF-8. Pour une redirection, on peut lancer Python avec `-X utf8` ou définir `PYTHONUTF8=1` dans le terminal. |

## Contribution GitHub

1. Utiliser `main` pour les versions stables. Lors de la première mise en place, le dépôt local utilise encore `master`. Choisir `main` comme branche par défaut du futur dépôt.
2. Partir d’un `main` à jour avec `git switch main` et `git pull --ff-only`. Créer une branche par changement, par exemple `git switch -c feature/documentation-linux`.
3. Lancer les tests unitaires et relire `git diff`. Faire des commits courts et explicites, par exemple `Documenter l’installation sur Ubuntu 24.04`.
4. Ouvrir une pull request vers `main`. L’autre membre du groupe relit les changements, consulte les résultats de la CI et consigne les éventuels essais manuels avec leur plateforme. Fusionner après validation.

Pour le premier partage, inclure `agents/` (avec `mappings/`), `speedwordgame/`, `scripts/`, `resources/words_fr.txt`, `tests/`, `models/SpeedWordGame_circle.igssystem`, les documents du groupe dans `docs/`, `README.md`, `requirements.txt`, `pytest.ini`, `.gitignore` et `.github/workflows/tests.yml`. Les modèles de travail et d’archive peuvent accompagner le dépôt après revue. Le jeu s’installe à partir des dépendances déclarées et des applications obtenues séparément.

Avant la première publication, vérifier les droits sur `references/` (deux PDF du cours, deux modèles de démonstration Whiteboard, le script V&V et le README associés), la provenance du dictionnaire et les conditions applicables à la définition Whiteboard intégrée aux modèles. Les deux démos contiennent des chemins de compilation privés et la démonstration utilise des images externes. Vérifier aussi l’identité d’auteur et l’adresse courriel des commits, ainsi que la licence du code étudiant si le dépôt doit être public. Les références du cours figurent déjà dans l’historique de la branche locale. Si certaines doivent rester privées, préparer un historique publiable avant tout envoi. Un ancien commit du reflog contient `.venv` et doit rester hors des branches et tags à partager. La comparaison de la définition Whiteboard avec la démo se désactive si la référence du cours est absente.

- [Architecture et communications](docs/architecture.md)
- [Contrats d’interface](docs/interfaces.md)
- [Exigences et critères d’acceptation](docs/requirements.md)
- [Machine à états](docs/state_machine.md)
- [Vérification et validation du modèle](docs/model_validation.md)
- [Implémentation, génération et intégration](docs/implementation.md)
- [Diagnostic et saisie Whiteboard](docs/whiteboard_input.md)
