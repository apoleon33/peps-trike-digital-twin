# listes des Topics
## interface front end
- GPS : longitude / latitude
- Vitesse : 
- chronomètrage : euridice
- nombre de tours : euridice
- caméra : 
- vibreur : 
- drapeaux : rouges / jaunes 
- replay :
    + Nom de course
    + Date de course



# Commandes utiles
## Docker
Construire le conteneur à partir du `Dockerfile`:
```sh
# En étant dans le repository
docker build -t ros2-peps-trike ./
```

### Lancer le conteneur Docker
En étant dans le repository
```sh
./start.sh
```

## Ouvrir un second terminal
```sh
docker exec -it NAME  bash
```

Remplacer `NAME` par l'ID du conteneur, obtenable via:
```sh
docker ps
```

## GPS
Le GPS a tendance à apparaitre comme `/dev/ttyUSB0`, et a un débit de **115200**, pour le configurer:

```sh
# relativement inutile le driver ROS2 le fait déjà
stty -F /dev/ttyUSB0 115200 raw
```

### ROS2
La connexion à ROS2 s'effectue via les drivers `nmea_navsat_driver`:

```sh
ros2 run nmea_navsat_driver nmea_serial_driver --ros-args -p port:=/dev/ttyUSB0 -p baud:=115200 -p frame_id:=gps
```

Cette commande expose les coordonnées sur le topic `/fix`, ce sont des données de type `NavSatFix`.

Pour les visualiser:
```sh
ros2 topic echo /fix
```
Ou bien:
```sh
rviz2
```
> [!NOTE]
> Dans rviz2, ajouter une visualisation de type `AerialMap`, mettre le topic à `/fix`, et object URI à `https://tile.openstreetmap.org/{z}/{x}/{y}.png`.


> [!WARNING]
> Le GPS ne fonctionne (quasiment) pas dans le Labo tel quel, il faut essayer d'ouvrir la fenêtre, attendre que la led `3D Fix` se mette à clignoter.

Pour vérifier que le GPS est bien connecté à une base RTK:
```sh
ros2 topic echo /fix --field status.status
```
- `-1`: pas de fix (pas de satellite trouvé)
- `0`: fix trouvé (ou tout sauf -1 en fait je crois)

## Sauvegarde des données
### Enregistrer un topic
Pour enregistrer un topic, on utilise la commande `ros2 bag`:
```sh
ros2 bag record /topic
```

Remplacer `/topic` par le topic que l'on souhaite enregistrer.
> [!WARNING]
> Faites attention à l'endroit ou vous vous trouvez, puisque cette commande va créer un dossier (ex: `rosbag2_YYYY_MM_DD_HH_MM_SS/`), et dans ce dernier la base de donnée en `.db3`. Il vaut mieux se déplacer dans le dossier dédié `bags/`.

### Lire un topic enregistré
La syntaxe est:
```sh
ros2 bag play chemin/vers/le/bag.db3
```
par exemple le chemin peut être `bags/rosbag2_2026_12_03-14_54_56/rosbag2_2026_12_03-14_54_56_0.db3`.

### Cas particulier: visualiser des données GPS enregistrées sur rviz2
Le driver GPS publie sur d'autres topic que `/fix` que nous n'avons malheureusement pas enregistré, ce qui provoque des erreurs sur rviz2 comme `[tf2::LookupException]: "map" passed to lookupTransform argument target_frame does not exist.`. 

Pour contrer ce problème, écrire dans un second terminal (puisque le premier lit le topic):
```sh
ros2 run tf2_ros static_transform_publisher --frame-id map --child-frame-id gps
```
Dans un troisième terminal, lancer rviz2 avec la commande suivante:
```sh
ros2 run rviz2 rviz2 --ros-args -p use_sim_time:=true
```

Dans rviz2, mettre `target_frame` sur `map` (ou `gps` puisque les données sont les mêmes sur les deux topics), puis suivre les étapes expliquées précédemment.
