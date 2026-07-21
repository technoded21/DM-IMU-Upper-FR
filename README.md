# DM-IMU-Upper-FR 1.0.0.2

Localisation française indépendante de **DM-IMU-Upper 1.0.0.2** pour la
centrale inertielle six axes **Damiao DM-IMU-L1**.

Le numéro du logiciel reste **1.0.0.2**, comme dans l’édition chinoise. La
mention `FR` sert seulement à distinguer le fichier français.

## Périmètre

- traduction des fenêtres, onglets, boutons, champs, messages et états ;
- fenêtre redimensionnable et maximisable ;
- graphiques et zones RX/TX adaptatifs ;
- aucun changement des commandes, du protocole série, des calculs ou des
  fonctions de paramétrage et de mise à jour du firmware.

## Validation matérielle

La version française a été testée avec un DM-IMU-L1 sur port USB série :

- 921600 bauds, 8 bits, 1 bit d’arrêt, aucune parité ;
- réception des trames et affichage hexadécimal ;
- graphiques accélération, gyroscope et angles d’Euler ;
- lecture BL.VER 1.0.0.6 et AP.VER 1.0.2.4 ;
- lecture et affichage du mode de configuration.

Les étalonnages, la sauvegarde permanente des paramètres et la mise à jour du
firmware n’ont pas été exécutés pendant cette validation.

## Documentation française

- [Manuel d’utilisation du DM-IMU-L1 V1.2 en français](docs/Manuel_DM-IMU-L1_V1.2_FR.pdf)

Cette traduction non officielle conserve les tableaux, trames de communication,
procédures d’étalonnage et exemples de code du manuel chinois V1.2. En cas de
divergence, le document constructeur d’origine reste la référence.

## Construction

Ce dépôt ne contient pas le logiciel de Damiao-Tech. Téléchargez vous-même
l’archive `DM-IMU-Upper v1.0.0.2.zip` depuis le dossier
[上位机 du dépôt officiel](https://gitee.com/kit-miao/dm-imu/tree/master/%E4%B8%8A%E4%BD%8D%E6%9C%BA),
puis extrayez-la localement.

Prérequis : Python 3.10 ou plus récent.

```bash
python -m pip install -r requirements.txt
python scripts/build_dm_upper_fr.py CHEMIN_DU_DOSSIER_OFFICIEL dist
```

Le résultat principal est `dist/DM_Upper_FR_v1.0.0.2.exe`. Conservez-le avec
les trois DLL copiées automatiquement dans `dist`.

## Vérification

Le script :

- vérifie la structure du bundle .NET 6 ;
- traduit les ressources WPF BAML et les chaînes dynamiques .NET ;
- met à jour les offsets, ressources et sommes de contrôle ;
- produit toujours un nouveau fichier sans modifier l’exécutable officiel.

## Droit d’utilisation et publication

Le [dépôt officiel DM-IMU](https://gitee.com/kit-miao/dm-imu) ne précise pas de
licence au moment de cette publication. Aucun binaire ni bibliothèque de
Damiao-Tech n’est inclus ici. La seule documentation hébergée est la traduction
française non officielle indiquée ci-dessus. Une autorisation écrite du titulaire
des droits reste nécessaire avant de redistribuer publiquement un exécutable
modifié.

Les scripts originaux de ce dépôt sont placés sous licence MIT. Cette licence
ne s’applique pas au logiciel, aux bibliothèques, à la documentation, aux noms
ou aux marques de Damiao-Tech.

Cette localisation est indépendante et n’est pas une édition officielle de
Damiao-Tech.

Une présentation chinoise est disponible dans [README_ZH.md](README_ZH.md).
