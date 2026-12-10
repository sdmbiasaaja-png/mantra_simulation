#!/usr/bin/env python3

import rclpy
from rclpy.action import ActionClient
from rclpy.node import Node

from mavros_msgs.srv import SetMode
from orca_msgs.action import TargetMode
from std_srvs.srv import SetBool


class ManualModeRunner(Node):
    def __init__(self):
        super().__init__('manual_mode_runner')
        self.mode_client = self.create_client(SetMode, '/mavros/set_mode')
        self.arbiter_client = self.create_client(SetBool, '/control/set_autonomous')
        self.action_client = ActionClient(self, TargetMode, '/set_target_mode')

    def run(self):
        self.get_logger().info('Menunggu service/action untuk mode manual...')
        if not self.mode_client.wait_for_service(timeout_sec=10.0):
            self.get_logger().error('/mavros/set_mode tidak tersedia.')
            return False
        if not self.arbiter_client.wait_for_service(timeout_sec=10.0):
            self.get_logger().error('/control/set_autonomous tidak tersedia.')
            return False
        if not self.action_client.wait_for_server(timeout_sec=10.0):
            self.get_logger().error('/set_target_mode tidak tersedia.')
            return False

        goal = TargetMode.Goal()
        goal.target_mode = TargetMode.Goal.ORCA_MODE_ROV
        goal_future = self.action_client.send_goal_async(goal)
        rclpy.spin_until_future_complete(self, goal_future)
        goal_handle = goal_future.result()
        if goal_handle is not None and goal_handle.accepted:
            result_future = goal_handle.get_result_async()
            rclpy.spin_until_future_complete(self, result_future)

        mode_request = SetMode.Request()
        mode_request.base_mode = 0
        mode_request.custom_mode = 'MANUAL'
        mode_future = self.mode_client.call_async(mode_request)
        rclpy.spin_until_future_complete(self, mode_future)
        mode_response = mode_future.result()
        if mode_response is None or not mode_response.mode_sent:
            self.get_logger().error('Gagal mengubah ArduSub ke mode MANUAL.')
            return False

        arbiter_request = SetBool.Request()
        arbiter_request.data = False
        arbiter_future = self.arbiter_client.call_async(arbiter_request)
        rclpy.spin_until_future_complete(self, arbiter_future)
        arbiter_response = arbiter_future.result()
        if arbiter_response is None or not arbiter_response.success:
            self.get_logger().error('Gagal mengaktifkan jalur manual.')
            return False

        self.get_logger().info('Mode MANUAL aktif: manager ROV, ArduSub MANUAL, arbiter MANUAL.')
        return True


def main(args=None):
    rclpy.init(args=args)
    node = ManualModeRunner()
    success = node.run()
    node.destroy_node()
    rclpy.shutdown()
    return 0 if success else 1


if __name__ == '__main__':
    raise SystemExit(main())
