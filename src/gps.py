#!/usr/bin/env python3
"""Noeud RTK : port série <-> ROS2 <-> caster NTRIP.

- Lit les trames NMEA du GPS et les publie sur /nmea_sentence
  (nmea_navsat_driver/nmea_topic_driver en déduit /fix).
- Se connecte au caster NTRIP et écrit les corrections RTCM sur le port série.
- Renvoie périodiquement la dernière trame GGA au caster (nécessaire pour
  les mountpoints "NEAR" / VRS).
"""
import base64
import socket
import threading
import time

import rclpy
import serial
from nmea_msgs.msg import Sentence
from rclpy.node import Node


class RtkNode(Node):
    def __init__(self):
        super().__init__('rtk_node')
        d = self.declare_parameter
        self.port = d('port', '/dev/ttyUSB0').value
        self.baud = d('baud', 38400).value
        self.frame_id = d('frame_id', 'gps').value
        self.host = d('ntrip_host', 'caster.centipede.fr').value
        self.nport = d('ntrip_port', 2101).value
        self.mount = d('ntrip_mountpoint', 'NEAR').value
        self.user = d('ntrip_user', 'centipede').value
        self.pwd = d('ntrip_password', 'centipede').value
        self.send_gga = d('send_gga', True).value

        self.ser = serial.Serial(self.port, self.baud, timeout=1)
        self.pub = self.create_publisher(Sentence, 'nmea_sentence', 10)
        self.last_gga = None
        self.rtcm_bytes = 0

        threading.Thread(target=self.serial_loop, daemon=True).start()
        threading.Thread(target=self.ntrip_loop, daemon=True).start()
        self.create_timer(10.0, self.report)

    # ---------- Série -> ROS ----------
    def serial_loop(self):
        while rclpy.ok():
            try:
                line = self.ser.readline()
            except serial.SerialException as e:
                self.get_logger().error(f'Port série: {e}')
                time.sleep(1)
                continue
            if not line:
                continue
            s = line.decode('ascii', errors='ignore').strip()
            if not s.startswith('$'):
                continue
            msg = Sentence()
            msg.header.stamp = self.get_clock().now().to_msg()
            msg.header.frame_id = self.frame_id
            msg.sentence = s
            self.pub.publish(msg)
            if s[3:6] == 'GGA':
                self.last_gga = s

    # ---------- NTRIP -> série ----------
    def ntrip_loop(self):
        while rclpy.ok():
            try:
                self.ntrip_session()
            except Exception as e:  # noqa: BLE001
                self.get_logger().warn(f'NTRIP: {e} (nouvel essai dans 5 s)')
            time.sleep(5)

    def gga_has_position(self):
        if not self.last_gga:
            return False
        f = self.last_gga.split(',')
        return len(f) > 6 and f[2] != '' and f[6] not in ('', '0')

    def ntrip_session(self):
        auth = base64.b64encode(f'{self.user}:{self.pwd}'.encode()).decode()
        req = (
            f'GET /{self.mount} HTTP/1.0\r\n'
            f'Host: {self.host}:{self.nport}\r\n'
            'Ntrip-Version: Ntrip/2.0\r\n'
            'User-Agent: NTRIP rtk_node/1.0\r\n'
            f'Authorization: Basic {auth}\r\n\r\n'
        )
        with socket.create_connection((self.host, self.nport), timeout=10) as sock:
            sock.sendall(req.encode())
            buf = b''
            while b'\r\n\r\n' not in buf:
                chunk = sock.recv(1024)
                if not chunk:
                    raise ConnectionError('connexion fermée pendant les en-têtes')
                buf += chunk
            head, _, rest = buf.partition(b'\r\n\r\n')
            status = head.split(b'\r\n')[0].decode(errors='ignore')
            if '200' not in status:
                raise ConnectionError(f'réponse du caster: {status}')
            self.get_logger().info(f'NTRIP connecté: {self.host}/{self.mount}')

            if rest:
                self.write_rtcm(rest)
            sock.settimeout(1.0)
            last_gga_sent = 0.0
            while rclpy.ok():
                if (self.send_gga and self.gga_has_position()
                        and time.time() - last_gga_sent > 10):
                    sock.sendall((self.last_gga + '\r\n').encode())
                    last_gga_sent = time.time()
                try:
                    data = sock.recv(4096)
                except socket.timeout:
                    continue
                if not data:
                    raise ConnectionError('le caster a fermé la connexion')
                self.write_rtcm(data)

    def write_rtcm(self, data):
        self.ser.write(data)
        self.rtcm_bytes += len(data)

    def report(self):
        self.get_logger().info(f'RTCM envoyés au GPS: {self.rtcm_bytes} octets')


def main():
    rclpy.init()
    node = RtkNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()