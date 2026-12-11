import os
import re
from datetime import datetime
import rclpy
from rclpy.node import Node
from std_msgs.msg import String

#juste pour enlever les carateres que ros 2 ne supporte pas
def sanitize_name(name: str) -> str:
    """Nettoie une chaîne pour qu'elle soit utilisable comme nom de dossier/fichier."""
    cleaned = re.sub(r'[^\w\- àâäéèêëîïôöùûüçÀÂÄÉÈÊËÎÏÔÖÙÛÜÇ]', '_', name.strip())
    return cleaned.replace(' ', '_') or 'course_sans_nom'


#je cree une classe qui est un noeud
class MinimalSubscriber(Node):

    def __init__(self, base_archive_dir='/home/foucault/Documents/peps-trike-digital-twin/archives'):
        super().__init__('minimal_subscriber')
        self.base_archive_dir = base_archive_dir
        self.current_run_name = None
        self.current_run_dir = None

        # Topic qui déclenche la création / sélection du dossier de course
        self.run_topic = 'nom_de_course'

        # Topics de données à archiver chacun dans son propre fichier
        self.data_topics = ['topic', 'fix', 'vel','lap']

        self.subscriptions_list = []

        # Abonnement au topic du nom de course qui permettra de lancer le scripte de creation de dossier
        self.subscriptions_list.append(
            self.create_subscription(
                String,
                self.run_topic,
                self.run_name_callback,
                10
            )
        )

        # Abonnements aux topics de données (vel lap et tout....)
        for t in self.data_topics:
            self.subscriptions_list.append(
                self.create_subscription(
                    String,
                    t,
                    lambda msg, topic_name=t: self.data_callback(msg, topic_name),
                    10
                )
            )
        #juste pour afficher dans le terminal que le noeud est pret a recevoir un nom de course
        self.get_logger().info(
            f"Prêt. En attente d'un nom de course sur '{self.run_topic}'..."
        )

    # fonction qui est appelee quand on recoit un message sur le topic du nom de course
    #fonction qui sert a creer le dossier de la course et les fichiers pour chaque topic de donnees
    def run_name_callback(self, msg: String):
        raw_name = msg.data.strip()# on recupere le nom de la course et on enleve les espaces avant et apres
        if not raw_name:
            return

        folder_name = sanitize_name(raw_name)
        run_dir = os.path.join(self.base_archive_dir, folder_name)

        # Création automatique du dossier si ce n'est pas déjà fait
        os.makedirs(run_dir, exist_ok=True)

        # Pré-création des fichiers pour chaque topic de données dans le dossier de la course
        for t in self.data_topics:
            file_path = os.path.join(run_dir, f'{sanitize_name(t)}.txt')
            if not os.path.exists(file_path):
                with open(file_path, 'w', encoding='utf-8'):
                    pass

        if run_dir != self.current_run_dir:
            self.current_run_name = raw_name
            self.current_run_dir = run_dir
            self.get_logger().info(f"Nouvelle course active : '{raw_name}' -> {run_dir}")

    def data_callback(self, msg: String, topic_name: str):
        self.get_logger().info(f'Reçu sur [{topic_name}] : "{msg.data}"')

        if self.current_run_dir is None:
            self.get_logger().warn(
                f"Message ignoré sur '{topic_name}' : aucun nom de course reçu pour l'instant."
            )
            return

        file_path = os.path.join(self.current_run_dir, f'{sanitize_name(topic_name)}.txt')
        now = datetime.now().isoformat(timespec='milliseconds')

        # Ajout en fin de fichier (append) à chaque message pour garder tout l'historique
        with open(file_path, 'a', encoding='utf-8') as f:
            f.write(f'[{now}] {msg.data}\n')


def main(args=None):
    rclpy.init(args=args)
    node = MinimalSubscriber()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()