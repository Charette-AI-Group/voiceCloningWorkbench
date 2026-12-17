# Choisir un modèle

Onglet **2. Choisir le modèle**.

## Modèle vocal

La liste de gauche montre chaque modèle et s'il est installé. Sélectionnez-en un pour voir les
langues qu'il parle, la durée d'enregistrement dont il a besoin, sa licence et la commande qui
l'installe.

| Modèle | Points forts | Licence |
|--------|--------------|---------|
| **Chatterbox Multilingual** | 23 langues ; expressif | MIT. Tout ce qu'il dit porte un filigrane inaudible qui le signale comme généré par l'IA. |
| **Coqui XTTS-v2** | 17 langues ; apprend de toutes vos prises | Usage non commercial uniquement. Cochez **J'accepte la licence de ce modèle** pour qu'il puisse se télécharger. |
| **F5-TTS v1** | Anglais et chinois très naturels | Usage non commercial uniquement. Télécharge aussi Whisper pour transcrire votre extrait. |
| **F5-TTS Québec** | Français avec l'accent québécois | Usage non commercial uniquement. Télécharge aussi Whisper pour transcrire votre extrait. |

**F5-TTS Québec** est F5-TTS entraîné davantage sur 12 heures de français québécois : la voix
qu'il clone parle donc avec l'accent québécois. Il parle français seulement. Écrivez les nombres en
lettres (*quatre-vingt-dix-sept*, pas *97*) : il les dit plus sûrement. Il a été publié sur
Hugging Face par un auteur indépendant, et non par les créateurs de F5-TTS. Il fonctionne avec la
même bibliothèque que **F5-TTS v1** : installer l'un installe les deux.

Votre choix est retenu pour la prochaine fois.

## Installer un modèle

Un modèle qui n'est pas encore installé affiche un bouton **Installer le modèle**, avec en dessous
la commande qu'il exécute. Appuyez dessus : l'application vous le demande d'abord, puis se ferme.
Une fenêtre de terminal exécute la commande, dans l'environnement Python de l'application ; le
téléchargement peut prendre plusieurs minutes. Une fois terminé, la fenêtre indique si
l'installation a réussi, et l'application redémarre d'elle-même. Appuyez sur Entrée pour fermer la
fenêtre.

Les modèles s'installent l'un après l'autre, dans l'ordre de la liste, celui dans lequel ils ont été
testés ensemble. Un modèle dont le tour n'est pas venu est gris dans la liste : sélectionnez-le, et
son état nomme le modèle à installer d'abord ; son bouton **Installer le modèle** n'est pas
disponible. Installer ce modèle rend le suivant disponible.

Avant cette dernière ligne, pip peut afficher des conflits de versions en rouge, qui commencent par
*ERROR: pip's dependency resolver*. Ils sont connus et sans conséquence : les modèles fonctionnent
avec les versions installées. Si l'un d'eux ne fonctionnait plus, son état dans cet onglet le
dirait, avec la marche à suivre.

Les fichiers d'un modèle se téléchargent depuis Internet la première fois que vous entraînez une
voix ou la faites parler avec lui, et restent dans le dossier `Models`. Ils ne se téléchargent plus
ensuite : l'état indique alors *Installé et téléchargé.*, et le chargement du modèle prend quelques
secondes plutôt que quelques minutes.

L'application se ferme parce que Windows ne permet pas à une installation de remplacer des
fichiers qu'un programme en cours d'exécution utilise. Si PyTorch est manquant, le bouton est
grisé, et **Installer PyTorch** se trouve à côté : installez d'abord PyTorch, car un modèle installé
sans lui apporte un PyTorch qui ne peut pas utiliser le GPU. Comme cela vaut pour tous les modèles,
un bandeau en haut de l'onglet le dit aussi, avec le même bouton, jusqu'à ce que PyTorch soit
installé.

Le bouton apparaît aussi quand un modèle est installé mais pas encore utilisable, par exemple
quand une autre installation a modifié une bibliothèque dont il dépend. L'installer de nouveau
remet en place ce dont il a besoin.

## Matériel pour l'entraînement et la synthèse

L'application détecte votre processeur et toute carte graphique NVIDIA, et les liste sous
**Exécuter le modèle sur**. Le GPU est choisi automatiquement quand il est utilisable ; choisissez
le CPU pour laisser la carte graphique libre pour autre chose.

Un GPU grisé avec la mention *(nécessite PyTorch avec CUDA)* est bien là, mais PyTorch a été
installé sans sa prise en charge, ou pas du tout. Appuyez sur **Installer PyTorch**, sous la
liste, ou dans le bandeau en haut de l'onglet quand PyTorch manque complètement : il installe la
version dont le GPU a besoin, à la place de celle qui est là, et l'application redémarre. La
note sous la liste donne la commande qu'il exécute. **Détecter de nouveau** vérifie de nouveau sans
redémarrer, par exemple après une mise à jour du pilote.

Ce choix s'applique à l'entraînement comme à la synthèse.
