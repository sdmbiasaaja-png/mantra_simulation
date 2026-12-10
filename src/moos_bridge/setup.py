import os
from glob import glob
from setuptools import find_packages, setup

package_name = 'moos_bridge'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'launch'), glob('launch/*.launch.py')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='celvin',
    maintainer_email='celvin@todo.todo',
    description='ROS 2 <-> MOOS-IvP bridge for BlueROV2',
    license='MIT',
    extras_require={
        'test': [
            'pytest',
        ],
    },
    entry_points={
        'console_scripts': [
            'ros2_moos_bridge = moos_bridge.ros2_moos_bridge:main',
        ],
    },
)

