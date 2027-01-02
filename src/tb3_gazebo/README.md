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

| topic | 向き |
|---|---|
| `/clock`、`/scan_raw`、`/scan`、`/odom`、`/tf`、`/imu`、`/joint_states` | 出す |
| `/cmd_vel`（`geometry_msgs/msg/TwistStamped`） | 受け取る |

シミュレーションなので、ノードはいつも `/clock` の時刻を使う（`use_sim_time` は `True`）。`deskew:=False` のときは、`/scan_raw` がなく、歪んだままの点群が `/scan` に出る。

| ファイル | 役割 |
|---|---|
| `launch/simulation_launch.py` | ワールド、車体、センサーを組み合わせて、Gazeboを起動する |
| `tb3_gazebo/position.py` | ロボットの実際の位置をGazeboに聞く。`tb3_operation` の `navigate.py` が使う |
