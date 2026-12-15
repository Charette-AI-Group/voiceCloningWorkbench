# Premiers pas

L'application s'ouvre et enregistre sans rien d'autre. Pour entraîner une voix et l'entendre, il
lui faut aussi **PyTorch** (la bibliothèque sur laquelle tournent les modèles d'IA) et au moins un
**modèle vocal**. Les deux s'installent une seule fois, depuis un terminal.

Ouvrez PowerShell dans le dossier du projet et activez son environnement :

```powershell
cd W:\projects\26VCWB
.\.venv\Scripts\Activate.ps1
```

## 1. PyTorch

Si l'ordinateur a une carte graphique NVIDIA, installez la version GPU. L'entraînement et la
synthèse y sont bien plus rapides :

```powershell
pip install torch torchaudio torchcodec --index-url https://download.pytorch.org/whl/cu132
```

Sans carte NVIDIA :

```powershell
pip install torch torchaudio torchcodec
```

## 2. Un modèle vocal

Installez-en un pour commencer. **Coqui XTTS-v2** est un bon premier choix :

```powershell
pip install "coqui-tts[codec]" six "transformers>=5.18,<5.21"
```

L'onglet **2. Choisir le modèle** affiche la commande d'installation de chaque modèle, avec un
bouton **Copier la commande**. Chatterbox et F5-TTS ne peuvent pas être installés ensemble ;
choisissez l'un des deux.

Redémarrez l'application après l'installation. Les fichiers du modèle (1,4 à 3 Go) se téléchargent
la première fois que vous entraînez ou faites parler une voix avec lui : la première utilisation
prend donc quelques minutes.
