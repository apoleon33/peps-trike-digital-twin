import os
import re
from datetime import datetime
import rclpy
from rclpy.node import Node
from std_msgs.msg import String


class MinimalSubscriber(Node):

    def __init__(self, base_archive_dir='/home/foucault/Documents/peps-trike-digital-twin/archives'):
        super().__init__('minimal_subscriber')
        self.subscription = self.create_subscription(
            String,
            'topic',
            self.listener_callback,
            10
        )
        self.subscription = self.create_subscription(
            String,
            'fix',
            self.listener_callback,
            10
        )
        self.subscription = self.create_subscription(
                    String,
                    'vel',
                    self.listener_callback,
                    10
                )

    def listener_callback(self, msg):
        self.get_logger().info(f'Reçu : "{msg.data}"')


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