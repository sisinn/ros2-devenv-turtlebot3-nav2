# 05. GazeboからROSに渡せる値

Gazeboから `ros_gz_bridge` でROSに渡せる値と、IMUの値の求め方をまとめる。センサーを加える手順は [add-model.md](../add-model.md) にある。

- 時期：2027年1月
- 状態：ソースを読んで調べた。動作確認はしていない

**調べた版**

| 対象 | 版 | 備考 |
|---|---|---|
| gz-sim、gz-sensors、gz-physics | 10.7.0、10.2.0、9.6.1 | イメージ `osrf/ros:lyrical-simulation` に入っている版 |
| ros_gz | 3.0.12 | 同上 |
| `model-definition-turtlebot3-nav2` | 0.0.5 | LiDARだけは、LDS-03に替えた後のもの |
| `nav2_minimal_turtlebot_simulation` | 1.3.0 | `ws.repos` の版 |
| DART（物理エンジン） | 6.13.2 | イメージの版とは合わせていない |

---

## 1. 渡すための条件

次の2つがそろうと、ROSに渡せる。

1. Gazeboのセンサーかプラグインが、値をtopicに出している。
2. その型が、`ros_gz_bridge` の対応表にある。

対応表は、[ros_gzの `mappings.py`](https://github.com/gazebosim/ros_gz/blob/3.0.12/ros_gz_bridge/ros_gz_bridge/mappings.py) にある。表にない型（風の `gz.msgs.Wind` など）は、変換の処理を書かないと渡せない。

---

## 2. 今、渡している値

| ROSのtopic | ROSの型 | 内容 | 出どころ |
|---|---|---|---|
| `/clock` | `rosgraph_msgs/Clock` | シミュレーションの時刻 | Gazebo本体 |
| `/odom_wheels` | `nav_msgs/Odometry` | 車輪の回転角から計算した位置と速度（30Hz） | DiffDrive |
| `/odom` | `nav_msgs/Odometry` | 進んだ距離を `/odom_wheels`、向きを `/imu` から計算した位置と速度（30Hz） | `tb3_gazebo` の `imu_odometry_node` |
| `/tf` | `tf2_msgs/TFMessage` | `odom` → `base_footprint` | 同上 |
| `/joint_states` | `sensor_msgs/JointState` | 左右の車輪の角度、速度、力（30Hz） | JointStatePublisher |
| `/imu` | `sensor_msgs/Imu` | 角速度、加速度、姿勢（200Hz、4章） | `imu` センサー |
| `/scan_raw` | `sensor_msgs/LaserScan` | LiDARの距離（400点、10Hz）。`ros_gz_bridge` を通らず、プラグインが直接出す（[06](06_lidar-deskew.md)） | 自作のプラグイン `gazebo_turning_2dlidar_system` |
| `/camera/color/image_raw`、`camera_info` | `sensor_msgs/Image`、`CameraInfo` | カラー画像 | `camera` センサー |
| `/camera/depth/image_raw`、`camera_info`、`points` | `sensor_msgs/Image`、`CameraInfo`、`PointCloud2` | 深度の画像と点群 | `rgbd_camera` センサー |

- カメラの値は、`tb3_waffle_kit` で `use_camera:=True` のときだけ出る。
- `imu_odometry:=False` のときは、DiffDriveの値がそのまま `/odom` と `/tf` に出る。
- `/cmd_vel` は逆向きで、ROSからGazeboに渡す。
- `/clock` は `tb3_gazebo` の `simulation_launch.py`、ほかは車体とセンサーの `config/bridge.yaml` に書いてある。

---

## 3. 加えれば渡せる主な値

### センサー

「ワールドのプラグイン」は、今のワールドに足す必要があるもの。

| 値 | ROSの型 | ワールドのプラグイン |
|---|---|---|
| GPS | `sensor_msgs/NavSatFix`、`gps_msgs/GPSFix` | `NavSat` |
| 地磁気 | `sensor_msgs/MagneticField` | `Magnetometer` |
| 気圧 | `sensor_msgs/FluidPressure` | `AirPressure` |
| 高度 | `ros_gz_interfaces/Altimeter` | `Altimeter` |
| 対気速度 | `ros_gz_interfaces/AirSpeed` | `AirSpeed` |
| 力とトルク | `geometry_msgs/Wrench`、`WrenchStamped` | `ForceTorque` |
| 接触（バンパーなど） | `ros_gz_interfaces/Contacts` | `Contact` |
| 視野の中のモデルの名前と位置 | `ros_gz_interfaces/LogicalCameraImage` | `LogicalCamera` |
| 水中の対地速度（DVL） | `marine_acoustic_msgs/Dvl` | `DopplerVelocityLogSystem` |
| 熱、セグメンテーション、広角の画像 | `sensor_msgs/Image` | 不要（今ある `Sensors` で動く） |
| 物体を囲む2D、3Dの枠 | `vision_msgs/Detection2DArray`、`Detection3DArray` | 不要（同上） |

- GPSには、ワールドに緯度と経度の基準（`<spherical_coordinates>`）も要る。ないと警告が出て、位置が更新されない。今のワールドには書かれていない。
- セグメンテーションと物体の枠には、対象のモデルに `Label` プラグインで番号を付ける必要がある。

### シミュレーションの状態

| 値 | ROSの型 | 出どころ |
|---|---|---|
| ロボットの実際の位置と速度 | `nav_msgs/Odometry` | プラグイン `OdometryPublisher` |
| モデルやリンクの姿勢 | `tf2_msgs/TFMessage`、`geometry_msgs/PoseArray` | プラグイン `PosePublisher` |
| 電池の残量 | `sensor_msgs/BatteryState` | プラグイン `LinearBatteryPlugin` |
| 実時間に対する速さなど | `ros_gz_interfaces/WorldStatistics` | Gazebo本体（プラグインは不要） |

`std_msgs` の `Bool`、`Float64`、`String` や、`geometry_msgs` の `Pose`、`Twist` などの汎用の型も、対応表にある。

**まず加えるなら、ロボットの実際の位置がよい。** `/odom` は車輪の回転から計算するので、車輪が滑るとずれる。実際の位置があれば、`/odom`、SLAM、自己位置推定の誤差を測れる。

### 変える場所

| 場所 | 変えること |
|---|---|
| センサーか車体のxacro | `<sensor>` か `<plugin>` を足す |
| `world.sdf.xacro` が読み込むワールド | 上の表のプラグインを足す |
| `config/bridge.yaml` | topicの名前、両側の型、向き（`GZ_TO_ROS`）を足す |

---

## 4. IMUの値の求め方

物理エンジンが計算したロボットの運動（真の値）を、IMUの座標系に直し、重力とノイズを加味して作る。

```mermaid
flowchart TD
    dart["DART：3msごとに、力、拘束、接触を解く"] --> physics["Physics：IMUの位置での姿勢、角速度、加速度を求める"]
    physics --> imu["Imu：値をセンサーに渡す"]
    imu --> sensor["ImuSensor：重力を引き、ノイズを足す"]
    sensor -->|"gz.msgs.IMU"| bridge["ros_gz_bridge"]
    bridge -->|"/imu"| ros["ROS"]
```

`R` はワールドから見たIMUの姿勢、`g` は重力 `(0, 0, 約-9.8)` である。

| 値 | 計算 | ノイズの標準偏差 |
|---|---|---|
| `angular_velocity` | `R⁻¹ · ω_world` | 2e-4 rad/s |
| `linear_acceleration` | `R⁻¹ · a_world − R⁻¹ · g` | 1.7e-2 m/s² |
| `orientation` | `R_初期⁻¹ · R` | なし |

- **加速度**：DARTが運動方程式と接触を解いた結果で、センサーの側で速度を微分したものではない。取り付け位置のずれによる分（`α×r + ω×(ω×r)`）も含む。重力を引くので、水平に止まっていると `z` は約+9.8になる。
- **姿勢**：角速度の積分ではなく、真の姿勢である。センサーができたときの姿勢を基準にする。
- **ノイズ**：平均0の正規乱数を、軸ごとに毎回足す。バイアスは設定していない。
- **共分散**：角速度と加速度は、対角成分が標準偏差の2乗になる。姿勢はすべて0で、ROSの規約では「不明」を表す。

**設定の場所**（`model-definition-turtlebot3-nav2` の中）

| 内容 | ファイル |
|---|---|
| ノイズ、周期 | `sensor_model/tb3/parts/urdf/tb3_imu.urdf.xacro` |
| 取り付け位置 | `sensor_model/tb3/<センサー一式>/config/calibration.yaml` の `imu_link` |

**使うときの注意**

- 実機の姿勢には誤差やドリフトがある。`orientation` に頼る処理は、シミュレーションでうまくいっても、実機では精度が落ちる。
- 間隔は一定にならない。物理演算が3ms刻みなので、平均は200Hzでも、6、6、3msの繰り返しになる計算である。
- `/odom` の向きは、`orientation` から求める。このため、シミュレーションの `/odom` の向きは、実機より正確である。

---

## 5. 根拠にしたソース

| 内容 | ファイル |
|---|---|
| ROSとGazeboの型の対応 | ros_gz：`ros_gz_bridge/ros_gz_bridge/mappings.py` |
| IMUの型の変換 | ros_gz：`ros_gz_bridge/src/convert/sensor_msgs.cpp` |
| センサーの位置での姿勢、角速度、加速度 | gz-sim：`src/systems/physics/Physics.cc` |
| IMUへの値の受け渡し、姿勢の基準 | gz-sim：`src/systems/imu/Imu.cc` |
| 重力、ノイズ、共分散 | gz-sensors：`src/ImuSensor.cc`、`src/GaussianNoiseModel.cc` |
| 画像とLiDARのセンサーの種類 | gz-sim：`src/systems/sensors/Sensors.cc` |
| 実際の位置 | gz-sim：`src/systems/odometry_publisher/OdometryPublisher.cc` |
