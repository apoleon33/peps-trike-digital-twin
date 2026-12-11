import rclpy
from interfaces.msg import Lap
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import NavSatFix, NavSatStatus

from chronometrage.logique import CompteurTours


class NoeudChronometrage(Node):

    def __init__(self):
        super().__init__('chronometrage')

        # Paramètres (modifiables dans config/chronometrage.yaml)
        self.declare_parameter('topic_gps', '/fix')
        self.declare_parameter('topic_tours', '/lap')
        self.declare_parameter('ligne_a_lat', 50.6327610)   # extrémité A de la ligne de départ
        self.declare_parameter('ligne_a_lon', 3.0497774)
        self.declare_parameter('ligne_b_lat', 50.6328999)   # extrémité B
        self.declare_parameter('ligne_b_lon', 3.0499576)
        self.declare_parameter('temps_min_tour', 10.0)
        self.declare_parameter('sens_voulu', 0)
        self.declare_parameter('trou_max', 2.0)
        self.declare_parameter('vitesse_max', 15.0)
        self.declare_parameter('marge_bruit', 3.0)

        def p(nom):
            return self.get_parameter(nom).value

        self.compteur = CompteurTours(
            (p('ligne_a_lat'), p('ligne_a_lon')),
            (p('ligne_b_lat'), p('ligne_b_lon')),
            temps_min_tour=p('temps_min_tour'),
            sens_voulu=p('sens_voulu'),
            trou_max=p('trou_max'),
            vitesse_max=p('vitesse_max'),
            marge_bruit=p('marge_bruit'),
        )

        # Abonnement au GPS. QoS « capteur » : compatible avec le driver GPS et ros2 bag play.
        self.abonnement = self.create_subscription(
            NavSatFix, p('topic_gps'), self.recevoir_position, qos_profile_sensor_data)
        self.publication = self.create_publisher(Lap, p('topic_tours'), 10)

        self.get_logger().info(f"Chronométrage prêt : écoute {p('topic_gps')}, publie sur {p('topic_tours')}")

    def recevoir_position(self, msg):
        """Appelée automatiquement à chaque message GPS."""
        # Heure de la MESURE (pas de la réception) : le retard réseau ne fausse pas les temps
        t = msg.header.stamp.sec + msg.header.stamp.nanosec * 1e-9
        if t == 0.0:
            t = self.get_clock().now().nanoseconds * 1e-9
        fix_ok = msg.status.status >= NavSatStatus.STATUS_FIX   # -1 = pas de signal

        evenement = self.compteur.ajouter_point(t, msg.latitude, msg.longitude, fix_ok)
        if evenement is None:
            return

        tour = Lap()
        if evenement['type'] == 'depart':
            tour.time = 0.0
            tour.count = 0
            tour.total= 0.0
            self.get_logger().info('Départ détecté')
        else:
            tour.time = float(evenement['temps_tour'])
            tour.count = evenement['numero']
            tour.total = float(evenement['temps_total'])
            self.get_logger().info(f"Tour {tour.count} : {tour.time:.2f} s (total {tour.total:.2f} s)")
        if evenement['suspect']:
            self.get_logger().warn('Passage pendant une coupure GPS : temps peu fiable')
        self.publication.publish(tour)


def main(args=None):
    rclpy.init(args=args)
    noeud = NoeudChronometrage()
    try:
        rclpy.spin(noeud)
    except KeyboardInterrupt:
        pass
    finally:
        r = noeud.compteur.resultat()
        noeud.get_logger().info(f"Bilan : {r['tours']} tours, temps {r['temps_tours']}")
        noeud.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
