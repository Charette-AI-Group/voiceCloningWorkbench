# Entraîner votre voix

Onglet **3. Entraîner la voix**.

Le haut de l'onglet montre le modèle et le matériel choisis sur **2. Choisir le modèle**.

1. **Nom de la voix** : le nom de cette voix, par exemple *Ma voix* ou *Voix du matin*. Chaque voix
   a besoin de son propre nom : si une voix porte déjà ce nom, l'application propose le suivant qui
   est libre, par exemple *Ma voix 2*. Appuyez sur **Utiliser le nouveau nom** pour entraîner sous
   ce nom, ou sur **Annuler** pour en choisir un autre.
2. **Langue parlée** : la langue de vos enregistrements.
3. **Enregistrements à utiliser** : toutes les prises sont cochées. Décochez celles que vous ne
   voulez pas, par exemple une prise avec une toux ou du bruit de fond. La ligne en dessous indique
   la durée sélectionnée et celle dont le modèle a besoin.
4. Appuyez sur **Entraîner la voix**.

Le panneau **Entraînement** affiche chaque étape. Sur un GPU, cela prend quelques secondes une fois
le modèle chargé ; sur un CPU, une minute ou deux. La première fois, le modèle se télécharge
d'abord, ce qui peut prendre plusieurs minutes.

Quand la voix est annoncée comme prête, allez dans **4. Tester la voix** ; la nouvelle voix y est
déjà sélectionnée.

**Annuler** arrête après l'étape en cours. Rien n'est conservé d'un entraînement annulé ou échoué.

## Ce que fait l'« entraînement »

Le modèle écoute vos enregistrements et en tire un profil de votre voix : sa hauteur, son timbre et
sa façon de parler. Ce profil est conservé avec la voix, si bien que la faire parler ensuite est
rapide. Le modèle lui-même n'est pas modifié, ce qui explique qu'il fonctionne avec quelques
secondes d'audio plutôt que des heures.

Vous pouvez entraîner autant de voix que vous voulez, à partir d'enregistrements différents ou avec
des modèles différents.
