#!/usr/bin/env python3
from action_msgs.msg import GoalStatus
import rclpy
from rclpy.node import Node
from rclpy.action import ActionClient
from orca_msgs.action import TargetMode
from std_srvs.srv import SetBool

def main(args=None):
    rclpy.init(args=args)
    node = Node('moos_mission_starter')
    
    action_client = ActionClient(node, TargetMode, '/set_target_mode')
    arbiter_client = node.create_client(SetBool, '/control/set_autonomous')
    
    node.get_logger().info('Menunggu action server /set_target_mode...')
    action_client.wait_for_server()
    node.get_logger().info('Menunggu service /control/set_autonomous...')
    if not arbiter_client.wait_for_service(timeout_sec=10.0):
        node.get_logger().error('Service /control/set_autonomous tidak tersedia.')
        node.destroy_node()
        rclpy.shutdown()
        return
    
    node.get_logger().info('Mengirim perintah mode AUV...')
    goal_msg = TargetMode.Goal()
    goal_msg.target_mode = TargetMode.Goal.ORCA_MODE_AUV
    
    future = action_client.send_goal_async(goal_msg)
    rclpy.spin_until_future_complete(node, future)
    
    goal_handle = future.result()
    if goal_handle is None or not goal_handle.accepted:
        node.get_logger().error('Manager menolak mode AUV; arbiter tetap MANUAL.')
        node.destroy_node()
        rclpy.shutdown()
        return 1

    node.get_logger().info('Mode AUV diterima manager, menunggu proses aktivasi...')
    result_future = goal_handle.get_result_async()
    rclpy.spin_until_future_complete(node, result_future)
    mode_result = result_future.result()
    if mode_result is None or mode_result.status != GoalStatus.STATUS_SUCCEEDED:
        node.get_logger().error('Manager gagal menyelesaikan mode AUV; arbiter tetap MANUAL.')
        node.destroy_node()
        rclpy.shutdown()
        return 1

    request = SetBool.Request()
    request.data = True
    arbiter_future = arbiter_client.call_async(request)
    rclpy.spin_until_future_complete(node, arbiter_future)
    response = arbiter_future.result()
    if response is None or not response.success:
        node.get_logger().error('Gagal mengaktifkan arbiter autonomous.')
        node.destroy_node()
        rclpy.shutdown()
        return 1
    else:
        node.get_logger().info(
            'SUKSES! Arbiter AUTONOMOUS aktif. MOOS-IvP sekarang memegang kendali.'
        )
    node.destroy_node()
    rclpy.shutdown()

if __name__ == '__main__':
    raise SystemExit(main())
