# tb3_robot

実機のTurtleBot3（LiDARはLDS-03）のドライバと、それと一緒にロボットの中で動かすものを起動する。

```mermaid
flowchart LR
    opencr["基板 OpenCR<br>車輪、IMU"]:::ext
    lds["LDS-03"]:::ext
    subgraph robot["robot_launch.py"]
        base["turtlebot3_node"]:::ext
        driver["coin_d4_driver"]:::ext
        deskew["歪みの補正<br>deskew_launch.py"]:::own
        mux["切り替えと停止<br>joy_launch.py"]:::own
        tf["robot_state_publisher"]:::ext
        raw(["/scan_raw"])
        cmd(["/cmd_vel"])
        driver --> raw --> deskew
        mux --> cmd --> base
    end
    opencr <-->|USB| base
    lds -->|USB| driver
    base --> odom(["/odom、/imu、<br>/joint_states、TF"])
    odom --> deskew --> scan(["/scan"])
    tf --> static(["センサーの位置のTF"])
    auto(["/cmd_vel_auto<br>Nav2から"]) --> mux
    joy(["/joy<br>joy.pyから"]) --> mux
    classDef own fill:#ffe0b2,stroke:#e65100,stroke-width:2px,color:#000
    classDef ext fill:#eceff1,stroke:#78909c,color:#000
```

橙色は、このプロジェクトで作ったか、直したもの。角の丸い枠はtopicである。

```bash
ros2 launch tb3_robot robot_launch.py body_model:=tb3_burger sensor_model:=tb3_burger_kit
```

| 引数 | 標準 | 内容 |
|---|---|---|
| `body_model`、`sensor_model` | `tb3_waffle`、`tb3_waffle_kit` | 車体とセンサー |
| `opencr_port` | `/dev/ttyACM0` | 車輪とIMUの基板 |
| `lidar_port` | `/dev/tb3_lidar` | LiDAR |

- 速度の指令は、`/cmd_vel` ではなく `/cmd_vel_auto` に送る。0.5秒以上途切れると、`stop.py` の速度0が通り、ロボットが止まる。
- `/odom` は、`turtlebot3_node` が、進んだ距離を車輪から、向きをIMUから求める。起動のときの約5秒は、IMUを調整しているので、ロボットを動かさない。
- 車輪の間隔と半径は、車体のURDFから読む。そのほかのドライバの設定は `config/robot.yaml` にある。
- `turtlebot3_bringup` は使わない。センサーの位置のTFが、2か所から出てしまうためである。
- LDS-03のほかのLiDARには、対応していない。
