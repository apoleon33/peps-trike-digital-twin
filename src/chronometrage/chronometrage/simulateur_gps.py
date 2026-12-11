import math

import rclpy
from rclpy.node import Node
from sensor_msgs.msg import NavSatFix, NavSatStatus

from chronometrage.simulation import generer_points


class SimulateurGps(Node):

    def __init__(self):
        super().__init__('simulateur_gps')
        self.declare_parameter('topic_gps', '/fix')
        self.declare_parameter('ligne_a_lat', 50.6327610)
        self.declare_parameter('ligne_a_lon', 3.0497774)
        self.declare_parameter('ligne_b_lat', 50.6328999)
        self.declare_parameter('ligne_b_lon', 3.0499576)
        self.declare_parameter('vitesse', 8.0)        # m/s (≈ 29 km/h) -> un tour ≈ 48,6 s
        self.declare_parameter('frequence', 1.0)      # Hz, comme le vrai GPS
        self.declare_parameter('nb_tours', 1000)

        def p(nom):
            return self.get_parameter(nom).value

        # Départ de la piste simulée = milieu de la ligne de départ
        lat0 = (p('ligne_a_lat') + p('ligne_b_lat')) / 2
        lon0 = (p('ligne_a_lon') + p('ligne_b_lon')) / 2
        self.points, duree_tour = generer_points(lat0, lon0, nb_tours=p('nb_tours'), vitesse=p('vitesse'),
                                                 frequence=p('frequence'), coupure=None)
        self.indice = 0
        self.publication = self.create_publisher(NavSatFix, p('topic_gps'), 10)
        self.create_timer(1.0 / p('frequence'), self.publier)
        self.get_logger().info(f"Faux GPS sur {p('topic_gps')} : un tour ≈ {duree_tour:.1f} s")

    def publier(self):
        if self.indice >= len(self.points):
            return
        _, lat, lon, fix_ok = self.points[self.indice]
        self.indice += 1

        msg = NavSatFix()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.header.frame_id = 'gps'
        msg.status.status = NavSatStatus.STATUS_FIX if fix_ok else NavSatStatus.STATUS_NO_FIX
        msg.status.service = NavSatStatus.SERVICE_GPS
        msg.latitude = lat if fix_ok else math.nan
        msg.longitude = lon if fix_ok else math.nan
        self.publication.publish(msg)


def main(args=None):
    rclpy.init(args=args)
    noeud = SimulateurGps()
    try:
        rclpy.spin(noeud)
    except KeyboardInterrupt:
        pass
    finally:
        noeud.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
