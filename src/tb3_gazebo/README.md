# tb3_gazebo

`tb3_operation` のロボットを、Gazeboで動かすROS 2パッケージ

普段は直接使わない。`tb3_operation` の起動ファイルが、`platform:=gazebo`（標準）のときに `simulation_launch.py` を起動する。Gazeboとロボットだけを動かしたいときは、次のようにする。

```bash
ros2 launch tb3_gazebo simulation_launch.py headless:=False
```

| 引数 | 標準の値 | 内容 |
|---|---|---|
| `world_model`、`body_model`、`sensor_model` | `tb3_sandbox`、`tb3_waffle`、`tb3_waffle_kit` | ワールド、車体、センサー |
| `headless` | `True` | Gazeboの画面を出さない |
| `use_camera` | `False` | センサーのカメラも動かす |
| `deskew` | `True` | 走行で歪んだLiDARの点群を補正する |
| `imu_odometry` | `True` | `/odom` の向きをIMUから求める。`False` では車輪だけから求める |

| topic | 向き |
|---|---|
| `/clock`、`/scan_raw`、`/scan`、`/odom`、`/tf`、`/imu`、`/joint_states` | 出す |
| `/cmd_vel`（`geometry_msgs/msg/TwistStamped`） | 受け取る |

シミュレーションなので、ノードはいつも `/clock` の時刻を使う（`use_sim_time` は `True`）。`deskew:=False` のときは、`/scan_raw` がなく、歪んだままの点群が `/scan` に出る。

## オドメトリ

実機の `turtlebot3_node` と同じように、進んだ距離を車輪から、向きをIMUから求める。

```mermaid
flowchart LR
    wheels(["/odom_wheels<br>車輪だけのオドメトリ。30Hz"]) --> node["imu_odometry_node"]
    imu(["/imu<br>200Hz"]) --> node
    node --> odom(["/odom と、TFの odom → base_footprint"])
```

- 車輪の値と同じ時刻の向きを、前後のIMUの値から補間する。次のIMUの値を待つので、`/odom` は数ミリ秒遅れる。
- 実機と同じく、`/imu` が止まると `/odom` も止まる。
- `/imu` を出さない `sensor_model` では、自動で車輪だけの計算になる。
- **GazeboのIMUの向きには、誤差がない。** 実機では、時間とともにずれる。シミュレーションでうまくいっても、実機の精度の根拠にはならない。

| ファイル | 役割 |
|---|---|
| `launch/simulation_launch.py` | ワールド、車体、センサーを組み合わせて、Gazeboを起動する |
| `src/imu_odometry.cpp` | 車輪とIMUから位置と向きを求める計算。`test/` にテストがある |
| `src/imu_odometry_node.cpp` | 上の計算をするノード |
| `tb3_gazebo/position.py` | ロボットの実際の位置をGazeboに聞く。`tb3_operation` の `navigate.py` が使う |
