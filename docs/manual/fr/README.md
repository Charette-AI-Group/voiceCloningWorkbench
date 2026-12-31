# Voice Cloning Workbench — manuel d'utilisation

*[This manual in English](../README.md)*

Voice Cloning Workbench crée une copie de votre voix avec un modèle d'IA et vous la fait entendre
dire tout ce que vous tapez. Vous travaillez dans quatre onglets, de gauche à droite :

| # | Page | Contenu |
|---|------|---------|
| 0 | [Premiers pas](getting-started.md) | Installer l'application, PyTorch et un modèle vocal |
| 1 | [Enregistrer votre voix](record-your-voice.md) | Enregistrer des prises d'une durée choisie |
| 2 | [Choisir un modèle](choose-a-model.md) | Choisir un modèle d'IA, et le GPU ou le CPU qui l'exécute |
| 3 | [Entraîner votre voix](train-your-voice.md) | Transformer vos enregistrements en voix |
| 4 | [Tester votre voix](test-your-voice.md) | Taper un texte et l'entendre avec votre voix |

Ne clonez que votre propre voix, ou celle d'une personne qui y a consenti.

## Langue

L'application est en anglais ou en français. Choisissez dans **Options > Langue** (chaque langue
y figure sous son propre nom : **English**, **Français**). L'application redémarre pour changer de
langue : choisissez **Redémarrer maintenant**, ou **Plus tard** pour changer au prochain
démarrage. La première fois, elle utilise la langue de Windows.

En français, le texte à lire sur **1. Enregistrer la voix** est lui aussi en français, et un modèle
qui parle français démarre avec le français choisi sur **3. Entraîner la voix**. Pour cloner une
voix qui parlera français, enregistrez en français.

## En bref

1. Sur **1. Enregistrer la voix**, réglez **Enregistrer pendant** à 2 minutes, appuyez sur
   **Enregistrer** et lisez à voix haute le texte affiché.
2. Sur **2. Choisir le modèle**, installez PyTorch et les modèles s'ils ne le sont pas encore
   (voir [Premiers pas](getting-started.md)), choisissez **Coqui XTTS-v2**, cochez l'acceptation de
   la licence et choisissez le GPU.
3. Sur **3. Entraîner la voix**, donnez un nom à la voix et appuyez sur **Entraîner la voix**.
4. Sur **4. Tester la voix**, tapez quelque chose et appuyez sur **Parler** (ou Ctrl+Entrée).

## Où sont vos fichiers

Tout ce que crée l'application est conservé dans **Documents\Voice Cloning Workbench**, dans un
dossier par sorte de fichier :

| Dossier | Contenu |
|---------|---------|
| `Original Voices` | Vos prises : les enregistrements de votre propre voix, qui servent à cloner les voix |
| `Cloned Voices` | Un dossier par voix que vous avez entraînée |
| `Generated Samples` | Tout ce que l'application a dit, conservé d'office |
| `Favorite Samples` | Les échantillons que vous gardez, avec **Enregistrer sous...** dans l'onglet Tester la voix |
| `Models` | Les modèles d'IA que l'application a téléchargés (1,4 à 3 Go chacun) |

Pour l'ouvrir dans l'Explorateur de fichiers, choisissez **Ouvrir le dossier de l'application** en
bas de **Options > Emplacements des fichiers**.

Pour garder l'un d'eux ailleurs, par exemple sur un disque plus grand, choisissez
**Options > Emplacements des fichiers**, puis **Voix originales...**, **Voix clonées...**,
**Échantillons générés...**, **Échantillons favoris...** ou **Modèles...**, et choisissez un
dossier. Survoler chacun affiche le dossier qu'il utilise maintenant. L'application propose de
déplacer ce qui se trouve déjà dans l'ancien dossier (case cochée, sauf si vous la décochez), puis
redémarre pour changer de dossier : choisissez **Redémarrer maintenant**, ou **Plus tard** pour
changer au prochain démarrage. Le déplacement a lieu au démarrage, avant l'ouverture de la fenêtre.
Chaque sorte de fichier a besoin de son propre dossier : un dossier déjà utilisé pour une autre
sorte, ou situé dans l'un d'eux, est refusé, et la barre d'état explique pourquoi.

Vos réglages et le journal de l'application restent dans `%APPDATA%\Voice Cloning Workbench`.
Collez ce chemin dans la barre d'adresse de l'Explorateur de fichiers pour l'ouvrir.

Pendant que l'application démarre, un écran de démarrage indique sa version et ce qu'elle charge.
Il se ferme quand la fenêtre apparaît : environ une seconde plus tard, ou quelques secondes la
première fois après l'allumage de l'ordinateur.

L'application retient vos choix d'une session à l'autre, et rouvre sa fenêtre là où vous l'avez
fermée, à la même taille, agrandie si elle l'était. Si c'était sur un écran qui n'est plus branché,
elle s'ouvre sur un écran qui l'est.

## Lire ce manuel

**Aide > Manuel d'utilisation** (ou F1) ouvre ce manuel dans sa propre fenêtre, pour le garder à
côté de l'application pendant que vous travaillez. Il n'a pas besoin d'Internet. Les liens ouvrent
les autres pages ; **Retour** ramène là où vous étiez, et **Sommaire** à la première page.

Pour agrandir ou réduire le texte, utilisez **Texte plus grand** et **Texte plus petit** en haut de
la fenêtre, ou maintenez Ctrl et appuyez sur + ou -, ou tournez la molette de la souris.
**Taille normale** (Ctrl+0) revient à la taille habituelle. Ce que vous lisez reste à l'écran, et la
taille choisie est gardée pour la prochaine fois.

**Aide > Site Web de l'application**, juste en dessous, ouvre le site de l'application dans votre
navigateur. Vous y trouverez la version la plus récente à télécharger, un guide de démarrage rapide
et un manuel plus court. Le site est en anglais.

## En cas de problème

Les échecs ouvrent une boîte de message qui explique ce qui s'est passé et quoi faire. Si un
message mentionne le fichier journal, il s'agit de
`%APPDATA%\Voice Cloning Workbench\voiceCloningWorkbench.log`.

| Problème | Que faire |
|----------|-----------|
| « Aucun microphone trouvé » | Branchez-en un et appuyez sur **Actualiser** dans l'onglet Enregistrer la voix. Dans Windows, vérifiez que **Paramètres > Confidentialité et sécurité > Microphone** autorise les applications de bureau. |
| L'indicateur de niveau reste vide | Le mauvais microphone est choisi, ou il est en sourdine. Appuyez sur **Vérifier le niveau** pour le tester sans enregistrer. |
| L'indicateur affiche **Trop fort - baissez le volume** | Déplacez **Volume** vers la gauche, ou éloignez-vous du microphone ; des prises saturées donnent une voix saturée. |
| L'indicateur affiche **Trop faible - montez le volume** avec **Volume** tout à droite | Montez le niveau du microphone dans Windows : **Paramètres > Système > Son**, choisissez le microphone, puis **Volume d'entrée**. Voir [Régler le volume](record-your-voice.md#régler-le-volume). |
| Le GPU est grisé | PyTorch a été installé sans CUDA. Appuyez sur **Installer PyTorch** dans **2. Choisir le modèle**. |
| « Le GPU manque de mémoire » | Fermez les autres programmes qui utilisent le GPU (jeux, autres outils d'IA), ou choisissez le CPU. |
| La fenêtre s'ouvre à un endroit ou à une taille peu pratique | Déplacez-la ou redimensionnez-la, puis fermez l'application ; elle rouvrira ainsi. Pour revenir à la taille par défaut, fermez l'application et supprimez la section `[window]` de `%APPDATA%\Voice Cloning Workbench\settings.ini`. |
| La fenêtre d'installation se termine en rouge | Les messages au-dessus expliquent pourquoi, souvent une connexion Internet absente. Corrigez cela, puis appuyez de nouveau sur **Installer le modèle**. |
| La fenêtre d'installation affiche des lignes rouges sur des conflits de versions | pip compare les versions que chaque bibliothèque demande. Les conflits entre ces modèles sont connus et sans conséquence ; voir [Choisir un modèle](choose-a-model.md#installer-un-modèle). |
| Un autre modèle ne fonctionne plus après une installation | Installer un modèle peut remplacer la version d'une bibliothèque dont un autre a besoin. Coqui XTTS-v2 s'en aperçoit : son état indique qu'il n'est pas encore utilisable, et **Installer le modèle** remet en place ce dont il a besoin. |
| Le premier entraînement ou la première synthèse prend plusieurs minutes | Le modèle se télécharge (1,4 à 3 Go). Cela n'arrive qu'une fois. |
| La voix clonée ne vous ressemble pas | Enregistrez davantage, dans une pièce calme, avec une expression naturelle, et entraînez de nouveau. Voir les conseils dans [Enregistrer votre voix](record-your-voice.md). |
