# Choisir un modèle

Onglet **2. Choisir le modèle**.

## Modèle vocal

La liste de gauche montre chaque modèle et s'il est installé. Sélectionnez-en un pour voir les
langues qu'il parle, la durée d'enregistrement dont il a besoin, sa licence et la commande qui
l'installe.

| Modèle | Points forts | Licence |
|--------|--------------|---------|
| **Coqui XTTS-v2** | 17 langues ; apprend de toutes vos prises | Usage non commercial uniquement. Cochez **J'accepte la licence de ce modèle** pour qu'il puisse se télécharger. |
| **Chatterbox Multilingual** | 23 langues ; expressif | MIT. Tout ce qu'il dit porte un filigrane inaudible qui le signale comme généré par l'IA. |
| **F5-TTS v1** | Anglais et chinois très naturels | Usage non commercial uniquement. Télécharge aussi Whisper pour transcrire votre extrait. |

Votre choix est retenu pour la prochaine fois.

## Installer un modèle

Un modèle qui n'est pas encore installé affiche un bouton **Installer le modèle**, avec en dessous
la commande qu'il exécute. Appuyez dessus : l'application vous le demande d'abord, puis se ferme.
Une fenêtre de terminal exécute la commande, dans l'environnement Python de l'application ; le
téléchargement peut prendre plusieurs minutes. Une fois terminé, la fenêtre indique si
l'installation a réussi, et l'application redémarre d'elle-même. Appuyez sur Entrée pour fermer la
fenêtre.

L'application se ferme parce que Windows ne permet pas à une installation de remplacer des
fichiers qu'un programme en cours d'exécution utilise. Si PyTorch est manquant, le bouton est
grisé : installez d'abord PyTorch (voir [Premiers pas](getting-started.md)), car un modèle installé
sans lui apporte un PyTorch qui ne peut pas utiliser le GPU.

Le bouton apparaît aussi quand un modèle est installé mais pas encore utilisable, par exemple
quand une autre installation a modifié une bibliothèque dont il dépend. L'installer de nouveau
remet en place ce dont il a besoin.

## Matériel pour l'entraînement et la synthèse

L'application détecte votre processeur et toute carte graphique NVIDIA, et les liste sous
**Exécuter le modèle sur**. Le GPU est choisi automatiquement quand il est utilisable ; choisissez
le CPU pour laisser la carte graphique libre pour autre chose.

Un GPU grisé avec la mention *(nécessite PyTorch avec CUDA)* est bien là, mais PyTorch a été
installé sans sa prise en charge. La note sous la liste donne la commande qui corrige cela.
Appuyez sur **Détecter de nouveau** après avoir réinstallé PyTorch et redémarré l'application.

Ce choix s'applique à l'entraînement comme à la synthèse.
