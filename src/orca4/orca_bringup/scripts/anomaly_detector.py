#!/usr/bin/env python3
"""
Real-time visual anomaly (corrosion) detector for the stereo camera feed.
Uses HSV color thresholding to find reddish-brown corrosion patches on
the pipeline, and publishes both a status string and an annotated debug
image showing what was detected.

Usage:
-- python3 anomaly_detector.py
"""

import cv2
import numpy as np
import rclpy
from cv_bridge import CvBridge
from rclpy.node import Node
from sensor_msgs.msg import Image
from std_msgs.msg import String

LOWER_HSV = np.array([0, 80, 40])
UPPER_HSV = np.array([15, 255, 180])
MIN_PIXEL_AREA = 150


class AnomalyDetector(Node):
    def __init__(self):
        super().__init__('anomaly_detector')
        self.bridge = CvBridge()
        self.last_status = 'CLEAR'

        self.sub = self.create_subscription(
            Image, '/stereo_left', self.image_callback, 10)
        self.status_pub = self.create_publisher(String, '/inspection/vision_status', 10)
        self.debug_pub = self.create_publisher(Image, '/inspection/debug_image', 10)

        self.get_logger().info('Anomaly detector started, watching /stereo_left...')

    def image_callback(self, msg: Image):
        try:
            frame = self.bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8')
        except Exception as e:
            self.get_logger().warn(f'cv_bridge conversion failed: {e}')
            return

        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        mask = cv2.inRange(hsv, LOWER_HSV, UPPER_HSV)
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        best_area = 0
        best_box = None
        for c in contours:
            area = cv2.contourArea(c)
            if area > best_area:
                best_area = area
                best_box = cv2.boundingRect(c)

        detected = best_area > MIN_PIXEL_AREA
        total_px = frame.shape[0] * frame.shape[1]
        confidence = round(100.0 * best_area / total_px, 2) if detected else 0.0

        status = f'ANOMALY_DETECTED:{confidence}' if detected else 'CLEAR'
        if status != self.last_status:
            if detected:
                self.get_logger().info(
                    f'Visual anomaly detected! area={best_area:.0f}px confidence={confidence}%')
            else:
                self.get_logger().info('Field of view clear, no anomaly visible')
            self.last_status = status

        self.status_pub.publish(String(data=status))

        annotated = frame.copy()
        if detected and best_box is not None:
            x, y, w, h = best_box
            cv2.rectangle(annotated, (x, y), (x + w, y + h), (0, 0, 255), 2)
            cv2.putText(annotated, f'ANOMALY {confidence}%', (x, max(y - 10, 10)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)

        debug_msg = self.bridge.cv2_to_imgmsg(annotated, encoding='bgr8')
        debug_msg.header = msg.header
        self.debug_pub.publish(debug_msg)


def main():
    rclpy.init()
    node = AnomalyDetector()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()