# Enregistrer votre voix

Onglet **1. Enregistrer la voix**.

1. Choisissez votre microphone. Appuyez sur **Actualiser** si vous en avez branché un après avoir
   lancé l'application.
2. Réglez le volume : appuyez sur **Vérifier le niveau** et lisez quelques lignes à voix haute, à la
   distance d'où vous enregistrerez. Déplacez **Volume** jusqu'à ce que le conseil sous
   l'indicateur **Niveau d'entrée** affiche **Bon niveau**, puis appuyez sur
   **Arrêter la vérification**. Rien n'est enregistré pendant la vérification.
3. Réglez **Enregistrer pendant** : un nombre, et **Secondes** ou **Minutes**. Jusqu'à 600 secondes
   ou 30 minutes.
4. Appuyez sur **Enregistrer** et lisez le texte sous **Lisez ce texte à voix haute**. La barre
   montre où vous en êtes, et l'indicateur continue de montrer votre niveau. Vous pouvez encore
   déplacer **Volume** pendant l'enregistrement.
5. L'enregistrement s'arrête de lui-même à la durée choisie. Appuyez sur **Arrêter** pour finir plus
   tôt ; ce que vous avez dit jusque-là est conservé.

Chaque prise apparaît sous **Vos enregistrements** avec sa durée. Sélectionnez-en une et appuyez
sur **Écouter** (ou double-cliquez dessus) pour l'entendre, ou sur **Supprimer** pour l'effacer.

## Régler le volume

L'indicateur va de -60 dB, le silence, à 0 dB, le plus fort qu'un enregistrement puisse contenir.
Les moments les plus forts de votre voix doivent atteindre la bande verte, entre -24 et -3 dB. Un
trait fin marque le moment le plus fort de la dernière seconde ou deux, et le conseil sous
l'indicateur porte sur les dernières secondes, pour ne pas changer entre deux mots :

| Sous l'indicateur | Que faire |
|-------------------|-----------|
| **Bon niveau** | Rien : vous pouvez enregistrer. |
| **Trop faible - montez le volume** | Déplacez **Volume** vers la droite, ou rapprochez-vous un peu. Une prise trop faible se perd dans le souffle de la pièce. |
| **Trop fort - baissez le volume** | Déplacez **Volume** vers la gauche, ou reculez. Au-delà de 0 dB le son est coupé, et une prise saturée donne une voix saturée. |
| **En attente de votre voix** | Parlez : l'indicateur n'entend presque rien. |

**Volume** va de -20 à +20 dB, et l'application le retient pour chaque microphone. Il ne change
que ce que cette application enregistre. Le niveau du microphone dans Windows passe avant : si
l'indicateur reste bas avec **Volume** tout à droite, montez le microphone dans Windows, sous
**Paramètres > Système > Son** : choisissez le microphone, puis montez **Volume d'entrée**. Monter
**Volume** monte aussi le bruit de la pièce avec votre voix ; mieux vaut se rapprocher du
microphone que pousser le volume.

## Combien enregistrer

| Modèle | Minimum | Idéal |
|--------|---------|-------|
| Coqui XTTS-v2 | 6 secondes | 1 minute ou plus, en plusieurs prises |
| Chatterbox | 5 secondes | 15 secondes ; il n'utilise que les 10 premières |
| F5-TTS (v1 et Québec) | 4 secondes | 12 secondes ; il utilise un seul extrait de 12 secondes au plus |

Le silence au début et à la fin de chaque prise est supprimé automatiquement avant l'entraînement.

## Conseils pour un bon clone

- Une pièce calme, avec des tissus et des meubles rembourrés. L'écho et le bruit de fond sont clonés
  aussi.
- Gardez la même distance du microphone, environ une largeur de main.
- Parlez naturellement, avec expression. Une lecture monotone donne une voix monotone.
- Gardez un œil sur le conseil sous l'indicateur pendant l'enregistrement : il doit afficher
  **Bon niveau**.
- Pour Chatterbox, placez votre meilleure prise en premier : il n'écoute que les 10 premières
  secondes.
