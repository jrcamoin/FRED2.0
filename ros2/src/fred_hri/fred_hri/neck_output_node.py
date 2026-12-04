"""Forward fresh joint targets to FRED's on-device Pico owner."""

import json
import math
import socket
import time

from rclpy.node import Node
from sensor_msgs.msg import JointState

from .common import latest_qos, parameter, run


class NeckOutputNode(Node):
    def __init__(self):
        super().__init__("neck_output_node")
        self.path = parameter(self, "socket_path", "")
        if not self.path.startswith("/"):
            raise ValueError("Set socket_path to the absolute path of the local neck socket")
        self.output = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
        self.output.setblocking(False)
        self.last_stamp = -1
        self.next_warning = 0.0
        self.subscription = self.create_subscription(
            JointState, "/hardware/neck_targets", self.forward, latest_qos())

    def forward(self, message):
        stamp = message.header.stamp.sec * 10**9 + message.header.stamp.nanosec
        age = (self.get_clock().now().nanoseconds - stamp) / 10**9
        if stamp <= self.last_stamp or not 0 <= age < 0.15:
            return
        try:
            pan, tilt = (message.name.index(name) for name in ("neck_pan", "neck_tilt"))
            angles = [math.degrees(message.position[i]) for i in (pan, tilt)]
            speeds = [math.degrees(message.velocity[i]) for i in (pan, tilt)]
        except (IndexError, ValueError):
            return
        if not all(math.isfinite(value) for value in angles + speeds):
            return

        self.last_stamp = stamp
        now = time.monotonic()
        command = [now - age, max(-60, min(60, angles[0])),
                   max(-25, min(25, angles[1])), min(45, max(map(abs, speeds)))]
        try:
            self.output.sendto(json.dumps(command).encode(), self.path)
        except OSError as error:
            if now >= self.next_warning:
                self.get_logger().warning(f"Neck receiver unavailable: {error}")
                self.next_warning = now + 5

    def destroy_node(self):
        self.output.close()
        return super().destroy_node()


def main():
    run(NeckOutputNode)
