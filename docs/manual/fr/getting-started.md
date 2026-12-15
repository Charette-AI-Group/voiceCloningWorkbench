# Premiers pas

L'application s'ouvre et enregistre sans rien d'autre. Pour entraîner une voix et l'entendre, il
lui faut aussi **PyTorch** (la bibliothèque sur laquelle tournent les modèles d'IA) et au moins un
**modèle vocal**. PyTorch s'installe une seule fois, depuis un terminal ; les modèles vocaux
s'installent depuis l'application.

## 1. PyTorch

Ouvrez PowerShell dans le dossier du projet et activez son environnement :

```powershell
cd W:\projects\26VCWB
.\.venv\Scripts\Activate.ps1
```

Si l'ordinateur a une carte graphique NVIDIA, installez la version GPU. L'entraînement et la
synthèse y sont bien plus rapides :

```powershell
pip install torch torchaudio torchcodec --index-url https://download.pytorch.org/whl/cu132
```

Sans carte NVIDIA :

```powershell
pip install torch torchaudio torchcodec
```

Redémarrez ensuite l'application.

## 2. Un modèle vocal

Sur **2. Choisir le modèle**, sélectionnez un modèle et appuyez sur **Installer le modèle**.
**Coqui XTTS-v2** est un bon premier choix. L'application vous le demande d'abord, puis se ferme,
et une fenêtre de terminal exécute la commande d'installation affichée sous le bouton. Une fois
terminé, la fenêtre indique si l'installation a réussi, et l'application redémarre d'elle-même.
Voir [Choisir un modèle](choose-a-model.md#installer-un-modèle) pour en savoir plus.

Chatterbox ne peut pas être installé avec Coqui XTTS-v2 ni avec F5-TTS : il a besoin d'autres
versions des bibliothèques qu'ils partagent. Ne l'installez que dans un environnement qui n'a ni
l'un ni l'autre.

Les fichiers du modèle (1,4 à 3 Go) se téléchargent la première fois que vous entraînez ou faites
parler une voix avec lui : la première utilisation prend donc quelques minutes.

Pour installer plutôt un modèle depuis un terminal, exécutez sa commande dans l'environnement
activé, puis redémarrez l'application. Pour Coqui XTTS-v2 :

```powershell
pip install "coqui-tts[codec]" six "transformers>=5.18,<5.21"
```
