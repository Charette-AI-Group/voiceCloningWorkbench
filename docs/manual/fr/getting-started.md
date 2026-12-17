# Premiers pas

L'application s'ouvre et enregistre sans rien d'autre. Pour entraîner une voix et l'entendre, il
lui faut aussi **PyTorch** (la bibliothèque sur laquelle tournent les modèles d'IA) et au moins un
**modèle vocal**. Les deux s'installent depuis l'application, sur **2. Choisir le modèle**.

## 1. Installer l'application

Téléchargez-la depuis la page [Releases](https://github.com/Charette-AI-Group/voiceCloningWorkbench/releases) sur GitHub :

- **voiceCloningWorkbenchSetup-*version*.exe** l'installe pour votre compte Windows et l'ajoute
  au menu Démarrer. Il ne demande aucun droit d'administrateur.
- **VoiceCloningWorkbench-*version*-portable.zip** est la même application dans un dossier.
  Décompressez-le à un endroit où vous pouvez écrire, comme Documents, et lancez
  **VoiceCloningWorkbench.exe** qu'il contient. Pas dans Program Files : PyTorch et les modèles
  vocaux s'installent dans ce dossier.

Les deux apportent leur propre copie de Python : il n'y a rien d'autre à installer d'abord. Ils ne
sont pas signés, et la première fois Windows peut indiquer qu'il a protégé votre ordinateur :
choisissez **Informations complémentaires**, puis **Exécuter quand même**.

## 2. PyTorch

Tous les modèles vocaux fonctionnent avec PyTorch : il passe donc d'abord, une seule fois, pour
tous. Tant qu'il est manquant, un bandeau en haut de **2. Choisir le modèle** l'indique, et le
bouton **Installer le modèle** de chaque modèle est grisé. Appuyez sur **Installer PyTorch**, dans
le bandeau ou à côté du bouton **Installer le modèle** grisé. Il installe la version adaptée à cet
ordinateur : la version GPU s'il a
une carte graphique NVIDIA, sur laquelle l'entraînement et la synthèse sont bien plus rapides,
sinon la version CPU. Comme pour un modèle, l'application vous le demande d'abord, puis se ferme,
et une fenêtre de terminal exécute l'installation, un téléchargement de plusieurs gigaoctets pour
la version GPU. Une fois terminé, l'application redémarre d'elle-même.

Quand PyTorch est là mais ne peut pas utiliser la carte NVIDIA, il n'y a pas de bandeau, et les
modèles fonctionnent quand même, sur le CPU. **Installer PyTorch** se trouve alors sous
**Matériel pour l'entraînement et la synthèse**, et le remplace par la version GPU. La note
au-dessus donne la commande qu'il exécute.

Si vous lancez l'application depuis son dossier source, vous pouvez plutôt exécuter cette commande
dans son environnement activé, puis redémarrer l'application. Avec une carte NVIDIA :

```powershell
pip install torch torchaudio torchcodec --index-url https://download.pytorch.org/whl/cu132
```

## 3. Un modèle vocal

Sur **2. Choisir le modèle**, sélectionnez un modèle et appuyez sur **Installer le modèle**.
L'application vous le demande d'abord, puis se ferme, et une fenêtre de terminal exécute la
commande d'installation affichée sous le bouton. Une fois terminé, la fenêtre indique si
l'installation a réussi, et l'application redémarre d'elle-même. Voir
[Choisir un modèle](choose-a-model.md#installer-un-modèle) pour en savoir plus.

Les quatre modèles partagent un même environnement, et chaque installation modifie des
bibliothèques qu'utilisent les autres. Ils ont été testés ensemble installés dans l'ordre de la
liste : **Chatterbox Multilingual**, puis **Coqui XTTS-v2**, puis **F5-TTS** (v1 et Québec
s'installent ensemble). L'onglet les propose donc dans cet ordre : au départ, seul Chatterbox peut
être installé, et les modèles en dessous restent gris jusqu'à leur tour. pip affiche des conflits
de versions en rouge avant la ligne verte ; vous pouvez les ignorer.

Les fichiers du modèle (1,4 à 3 Go) se téléchargent la première fois que vous entraînez ou faites
parler une voix avec lui : la première utilisation prend donc quelques minutes.

Depuis le dossier source, vous pouvez plutôt exécuter la commande d'un modèle dans l'environnement
activé, puis redémarrer l'application. Pour Coqui XTTS-v2 :

```powershell
pip install "coqui-tts[codec]==0.28.0" six "transformers>=5.18,<5.21"
```
