# tb3_operation

ロボット（標準はGazeboの中のTurtleBot3 Waffle）を、手動か、Nav2の自律走行で動かすROS 2パッケージ

## 使い方

コマンド実行は、以下を参照ください。

```bash
colcon build --packages-up-to tb3_operation tb3_gazebo --symlink-install     # 最初と、ファイルを加えたとき

# 端末1：どれか1つを起動する
ros2 launch tb3_operation nav2_launch.py headless:=False
ros2 launch tb3_operation manual_launch.py headless:=False
ros2 launch tb3_operation nav2_teleop_launch.py headless:=False slam:=True

# 端末2：手動で操作する
ros2 run tb3_operation joy.py

# 端末3：目的地を回る（nav2_launch.py か nav2_teleop_launch.py のとき。地図ありなら --slam を外す）
ros2 run tb3_operation navigate.py --slam
```

| 起動ファイル | Gazeboとロボット | 手動操作 | Nav2 |
|---|---|---|---|
| `nav2_launch.py` | あり | なし | あり |
| `manual_launch.py` | あり | あり | なし |
| `nav2_teleop_launch.py` | あり | あり | あり |
| `joy_launch.py` | なし（別に起動する） | あり | なし |

`manual_launch.py` と `nav2_teleop_launch.py` は、中で `joy_launch.py` を起動する。

## ロボットを動かすものの指定

引数 `platform` で、ロボットを何の上で動かすかを選ぶ。`navigate.py` にも、`--platform` で同じ名前を付ける。

| `platform` | 起動するもの | `use_sim_time` | `navigate.py` の判定 |
|---|---|---|---|
| `gazebo`（標準） | パッケージ `tb3_gazebo` の `simulation_launch.py` | 自動で `True` | Nav2の報告と、Gazebo上の実際の位置 |
| `loopback` | `loopback_launch.py`。Nav2に付属の簡易シミュレータ | 自動で `True` | Nav2の報告だけ |
| `real` | パッケージ `tb3_robot` の `robot_launch.py`。実機の中で使う | `False` | Nav2の報告だけ |
| `remote` | なし。別のコンピュータ（実機の中）で動く `robot_launch.py` を使う | `False` | Nav2の報告だけ |
| `none` | なし。そのほかの、別に動かしたロボットを使う | `False` | Nav2の報告だけ |

- このパッケージは、Gazeboや実機のドライバのパッケージに依存しない。起動するときに名前で探し、なければエラーで終わる。`loopback` だけはNav2の一部なので、このパッケージから起動する。
- `loopback` は、物理の計算をせず、指令どおりに動いたことにする。壁もすり抜ける。地図上の正しい位置を出すので、AMCLは起動しない。壁は地図から作るので、`slam:=True` はエラーになる。位置を受け取るまで動かないため、`start_pose.py` が `world.yaml` の `start` を伝える。
- `use_sim_time` の標準は `False` である。`/clock` を出すシミュレータを別に動かしているときは、`platform:=none use_sim_time:=True` にし、`navigate.py` には `--platform none --use-sim-time` を付ける。
- `real` と `remote` では、`joy_launch.py` がロボットの中で動く。Nav2との通信が切れても、ロボットを止めるためである。Nav2の指令は自動で `/cmd_vel_auto` に送られ、`nav2_launch.py` のままでも手動で割り込める。
- どの `platform` でも、ロボットの側が次のtopicを受け持つ。`none` と `remote` のときは、別に動かしたロボットが出す。

| topic | Gazebo | 実機 |
|---|---|---|
| `/scan_raw` → `/scan` | LiDARのプラグインと、歪みの補正 | LiDARのドライバと、歪みの補正 |
| `/imu` | `sensor_model` のIMU | `turtlebot3_node`（基板OpenCRのIMU） |
| `/joint_states` | 車輪の関節 | `turtlebot3_node` |
| `/odom`、TFの `odom` → `base_footprint` | `tb3_gazebo` の `imu_odometry_node` が、車輪の回転とIMUの向きで計算 | `turtlebot3_node` が、同じ方法で計算 |
| `base_footprint` からセンサー（`base_scan`、`imu_link`）までのTF | `robot_state_publisher` | 同じ |
| `/cmd_vel`（受け取る） | 駆動のプラグイン | `turtlebot3_node`。Nav2は、その手前の `/cmd_vel_auto` に送る |

- このパッケージとNav2は、`/imu` を直接は使わない。IMUが止まると `/odom` も止まり、LiDARの補正とNav2も動かなくなる。
- Gazebo以外では、`navigate.py` は、`world.yaml` の `start` にロボットがいるとみなす。
- シミュレータを加えるときは、そのパッケージに起動ファイルと、できれば、実際の位置を返す `real_position()` のあるモジュールを作り、`tb3_operation/platforms.py` の表に1行加える。


## ワールド、車体、センサーの指定

起動ファイルの引数で、名前を指定する。`joy_launch.py` は、手動の速度を決めるために `body_model` だけを受け取る。

| 引数 | 標準の値 | 決まるもの |
|---|---|---|
| `world_model` | `tb3_sandbox` | Gazeboのワールド、地図、開始位置、目的地 |
| `body_model` | `tb3_waffle` | 車体の形、駆動、手動の速度、Nav2に伝える半径と速度 |
| `sensor_model` | `tb3_waffle_kit` | センサーの形と取り付け位置、Nav2に伝える `scan` の設定 |

```bash
ros2 launch tb3_operation nav2_launch.py world_model:=depot body_model:=tb3_burger sensor_model:=tb3_burger_kit
ros2 run tb3_operation navigate.py --world-model depot
```

- 名前は、このパッケージではなく、`tb3_sandbox_world`、`tb3_body_model`、`tb3_sensor_model` などのパッケージの中にある、フォルダの名前である。ビルドされたパッケージから自動で探す。見つからなければ、使える名前を表示して終わる。
- センサーは、車体に合うものを選ぶ。取り付け位置が、車体ごとに違うためである。
- ワールドを替えたら、`navigate.py` にも `--world-model` で同じ名前を付ける。
- `use_camera:=True` を付けると、センサーのカメラも動かす。Nav2は、その点群も使って障害物を避ける。カラー画像、深度の画像、点群は、RVizにも表示される。標準では動かさない。このときのRVizの設定は一時的なファイルなので、RVizで保存しても残らない。表示を変えるときは `config/camera.rviz` を直す。

```mermaid
flowchart LR
    world["world_model"] -->|"ワールド、開始位置"| gazebo["Gazebo"]
    body["body_model"] -->|"形、駆動"| robot["robot.urdf.xacro"]
    sensor["sensor_model"] -->|"形、取り付け位置"| robot
    robot --> gazebo
    robot --> rsp["robot_state_publisher"]
    world -->|"地図"| nav2["Nav2"]
    body -->|"半径、速度"| nav2
    sensor -->|"scanの設定"| nav2
    body -->|"手動の速度"| joy["joy_launch.py"]
    world -->|"開始位置、目的地"| navigate["navigate.py"]
```

Nav2の設定は、引数 `params_file` のファイルに、このパッケージの `config/nav2.yaml`、車体、センサーの順で値を上書きして作る。
`config/nav2.yaml` には、どのロボットにも共通の変更を書く。今は、次の2つを変えている。

| 変更 | 理由 |
|---|---|
| 経路に沿うのをやめて、目的地へまっすぐ向かい始める距離を、1.4mから0.6mにする | 目的地の手前に急な曲がり角があると、障害物の方を向いたまま止まることがあった |
| 経路の上でロボットの位置を探す範囲を、最初の1.5mから全体に広げる | 止まった後に同じ経路で走り直すとき、ロボットが経路の先の方にいると失敗した |

`params_file` を指定しても、この2つの値は `config/nav2.yaml` のものになる。

`slam:=True` のときは、経路を計画するための地図（グローバルコストマップ）の大きさを、`world.yaml` の `bounds` の範囲に固定する。標準ではSLAMの地図に大きさを合わせ、それが変わるたびに障害物をすべて忘れる。カメラだけに見える低い障害物は、カメラがもう一度そちらを向くまで戻らず、その間は障害物を通る経路が作られてしまう。`bounds` の外には行けない。`bounds` のないワールドは、標準のまま動く。

## LiDARの歪みの補正

LiDARは、回りながら1点ずつ測る。走っていると、1周する間に車体が動き、点群が歪む。Nav2とSLAMは、1周分を同じ瞬間の値として扱うので、その前に補正する。

```mermaid
flowchart LR
    gazebo["Gazeboのプラグイン<br>gazebo_turning_2dlidar_system"] --> t_raw(["/scan_raw<br>歪んだ点群。10Hz"])
    driver["実機のドライバ"] -.-> t_raw
    t_raw --> deskew["ros2_deskew_laser_scan"]
    t_odom(["/odom"]) --> deskew
    deskew --> t_scan(["/scan<br>補正した点群。10Hz"])
    t_scan --> nav2["Nav2、SLAM、RViz"]
```

- `gazebo_turning_2dlidar_system` は、歪んだ点群を、実機のドライバと同じ形式で出す。仕組みと設定は、[中のREADME](../gazebo_turning_2dlidar_system/README.md) にある。
- `ros2_deskew_laser_scan` は、各点を測った時刻のLiDARの位置をオドメトリから求め、1周の終わりの位置から見た値に直す。点の数は、いつも同じにする。実機では1周ごとに変わり、`slam_toolbox` が点の数の違うものを受け付けないためである。
- 測れなかった方向は `NaN` にする。
- 1周を覆うオドメトリが届くまで待つので、`/scan` は少し遅れる（シミュレーションで平均0.014秒）。オドメトリが届かないと `/scan` は出ず、`Dropped a scan` という警告が出る。
- `deskew:=False` を付けると、`ros2_deskew_laser_scan` を動かさず、歪んだままの点群を `/scan` に出す。
- `ros2_deskew_laser_scan` は、[公開されているノード](https://github.com/tosbaja/ros2_deskew_laser_scan)をForkして直した、別のパッケージである。`ros_ws/src/perception/` にある。設定は、その中の `config/lds_03.yaml` を使い、点の数、点の順番、時刻の付け方だけを `lidar.yaml` の値に替える。
- `ros2_deskew_laser_scan` は、センサーのフォルダに `config/lidar.yaml` があるときだけ動く。

補正は、ロボットの側の処理である。`launch/deskew_launch.py` が起動し、LiDARを動かすものが、それを同じコンピュータで使う。Gazeboでは `tb3_gazebo` の `simulation_launch.py`、実機では `tb3_robot` の `robot_launch.py` が自動で起動する。

**ほかのロボットで使うとき**：ロボットの中で、次を起動する。ドライバのtopicは `scan_raw` に変える（`coin_d4_driver` では、パラメータ `topic_name`）。車体の `/odom` と、LiDARの位置のTFが要る。実機では、まだ確かめていない。

```bash
ros2 launch tb3_operation deskew_launch.py sensor_model:=tb3_burger_kit
```

LiDARを替えるときは、ドライバの時刻と点の順番を確かめる。違うと、補正で歪みが増える。上下が逆の取り付けは、計算のテストだけで確かめた。傾いた取り付けには対応していない。

## 手動とNav2の切り替え

`twist_mux` が、手動とNav2の指令のどちらか一方だけをロボットに送る。どちらも途切れたら、速度0を送って止める。次の図は、`nav2_teleop_launch.py` を起動したときの、速度の指令の流れである。四角がノード、角の丸い枠がtopicを表す。

```mermaid
flowchart TD
    subgraph input["joy.py（どちらか一方）"]
        joy_linux["joy_linux_node<br>Joypad"]
        joy_keyboard["joy_keyboard<br>キーボード"]
    end
    subgraph nav2["Nav2"]
        controller["controller_server"]
        behavior["behavior_server"]
        t_nav(["/cmd_vel_nav"])
        smoother["velocity_smoother"]
        t_smoothed(["/cmd_vel_smoothed"])
        monitor["collision_monitor<br>衝突防止"]
        controller --> t_nav
        behavior --> t_nav
        t_nav --> smoother --> t_smoothed --> monitor
    end
    subgraph joy_launch["joy_launch.py"]
        teleop["teleop_twist_joy_node"]
        t_joy_vel(["/cmd_vel_joy<br>優先度 100"])
        mux["twist_mux"]
        stop["cmd_vel_stop<br>stop.py"]
        t_stop(["/cmd_vel_stop<br>優先度 1"])
        teleop --> t_joy_vel --> mux
        stop --> t_stop --> mux
    end
    t_joy(["/joy"])
    t_auto(["/cmd_vel_auto<br>優先度 10"])
    t_cmd(["/cmd_vel"])
    bridge["ros_gz_bridge"]
    robot["Gazeboのロボット"]

    joy_linux --> t_joy
    joy_keyboard --> t_joy
    t_joy --> teleop
    monitor --> t_auto --> mux
    mux --> t_cmd --> bridge --> robot
```

| topic | 型 | 内容 |
|---|---|---|
| `/joy` | `sensor_msgs/msg/Joy` | スティックとボタンの状態。キーボードのときも同じ形で送る |
| `/cmd_vel_joy` | `geometry_msgs/msg/TwistStamped` | 手動の速度。LBかRBを押している間と、離したときの停止だけ |
| `/cmd_vel_auto` | `geometry_msgs/msg/TwistStamped` | Nav2の速度。衝突防止を通った後のもの |
| `/cmd_vel_stop` | `geometry_msgs/msg/TwistStamped` | 速度0。`stop.py` が常に10Hzで送る |
| `/cmd_vel` | `geometry_msgs/msg/TwistStamped` | `twist_mux` が選んだ速度 |

**切り替わり方**

`twist_mux` は、待ち時間以内に届いた指令のうち、優先度の数字が最も大きいものだけを通す。値は `config/teleop.yaml` の `priority` と `timeout` で決める。

| 入力 | topic | 優先度 | 待ち時間 |
|---|---|---|---|
| 手動 | `/cmd_vel_joy` | 100 | 0.5秒 |
| Nav2 | `/cmd_vel_auto` | 10 | 0.5秒 |
| 停止 | `/cmd_vel_stop` | 1 | 0.5秒 |

- 手動の指令が届いている間は、優先度の低いNav2の指令を通さない。
- 手動の指令が0.5秒届かなければ、Nav2の指令に戻る。
- 手動とNav2の指令が両方とも0.5秒届かなければ、速度0が通って止まる。
- 手動の指令は、Nav2の `collision_monitor`（衝突防止）を通らない。

Nav2の標準の構成では、`collision_monitor` が `/cmd_vel` に直接送る。`nav2_teleop_launch.py` は、パラメータの `cmd_vel_out_topic` で、送り先を `/cmd_vel_auto` に変えている。

**Nav2なしの場合**：`manual_launch.py` では、図の「Nav2」の部分がない。`/cmd_vel_auto` に送るノードがないので、手動の指令か、途切れたときの速度0が通る。

**図に含めていないもの**：Nav2の `docking_server` と `following_server` は、`twist_mux` を通らず `/cmd_vel` に直接送る。ドッキングと追従の機能を使うときだけ動くもので、今は使っていない。使うときは、`stop.py` の速度0とぶつかるので、その指令も `twist_mux` に通す必要がある。

## 手動で操作する

`joy.py` は、`/dev/input/js0` があればJoypadを、なければキーボードを使う。

| 引数 | 内容 |
|---|---|
| `--device <パス>` | `/dev/input/js0` 以外のJoypadを使う |
| `--keyboard` | Joypadがあっても、キーボードを使う |
| `--use-sim-time` | 指令に、シミュレーションの時刻を付ける |

操作は次のとおりである。

| Joypad | キーボード | 動き |
|---|---|---|
| LB（L1）を押しながら左スティック | `u` `i` `o` / `j` `l` / `m` `,` `.` を押し続ける | 最大0.15m/s |
| RB（R1）を押しながら左スティック | Shiftと一緒に押し続ける | 最大0.26m/s（Burgerは0.22m/s） |
| ボタンを離す | キーを離す。ほかのキーを押すと、すぐに止まる | 止まる |

- `nav2_teleop_launch.py` では、自律走行の途中でも割り込める。手を離すと、自律走行に戻る。操作している間も `navigate.py` の制限時間（1か所90秒）は進み、過ぎるとその目的地は `TIMEOUT` になる。
- ロボットを別に起動してNav2なしで動かす構成（`platform:=none`）では、`joy_launch.py` だけを起動する。操作は同じである。指令には、標準でPCの時刻が付く。シミュレーションの時刻にそろえるときは、`joy_launch.py` に `use_sim_time:=True`、`joy.py` に `--use-sim-time` を付ける。

```bash
ros2 launch tb3_operation joy_launch.py
```

速度は、パッケージ `tb3_body_model` の `<車体>/config/teleop.yaml`、ボタンの番号は `config/teleop.yaml` にある。変えたら、起動し直す。

**制限**

- **手動では、障害物の手前で止まらない。** Nav2の衝突防止は、自律走行の指令だけを確かめる。
- **`twist_mux` か `stop.py` が落ちたときは、走り続けることがある。** ロボットは最後の速度を保つ。`stop.py` は、落ちても1秒後に起動し直される。
- **`joy_launch.py` は、ロボットと同じコンピュータで動かす。** 別のコンピュータで動かすと、通信が切れたときに走り続ける。

`joy.py` が強制終了したときや、Joypadのボタンを押したまま `Ctrl+C` で終えたときは、0.5秒ほどで止まる。

**キーを離したことの検出**：端末からは、キーを離したことが分からない。文字が来なくなったら、離したとみなす。キーの繰り返しが始まるまでに時間がかかるため、1回目は0.6秒、その後は0.2秒待つ。軽く1回押すと、0.6秒ほど動く。同時に押した2つのキーは区別できないので、斜めには専用のキーを使う。

## ファイル

| ファイル | 役割 |
|---|---|
| `launch/nav2_launch.py` | シミュレーションとNav2 |
| `launch/manual_launch.py` | Nav2なしのシミュレーションと手動操作 |
| `launch/nav2_teleop_launch.py` | Nav2のシミュレーションと手動操作 |
| `launch/deskew_launch.py` | LiDARの点群の歪みを補正する。Gazeboと実機で共通 |
| `launch/loopback_launch.py` | 簡易シミュレータと、ロボットの形を出すノード |
| `launch/joy_launch.py` | `/joy` を速度に変えて、`twist_mux` に通す。`stop.py` も起動する |
| `scripts/joy.py` | Joypadかキーボードの操作を `/joy` に送る |
| `scripts/start_pose.py` | 簡易シミュレータに開始位置を伝える。伝わると終わる |
| `scripts/stop.py` | 速度0を送り続ける。ほかの指令が途切れたときに、ロボットを止めるため |
| `scripts/navigate.py` | 目的地を回り、シミュレータ上の実際の位置で判定する |
| `config/nav2.yaml` | Nav2の標準の設定から、どのロボットにも共通で変える値 |
| `config/teleop.yaml` | ボタンの番号、`twist_mux` の優先度と待ち時間 |
| `tb3_operation/environment.py` | 引数で指定された対象のフォルダを探す。探して読む処理は、`ros_ws/src/environment/` にあるパッケージ `model_definition` を使う |
| `tb3_operation/platforms.py` | 引数 `platform` で選ばれたものを起動し、`use_sim_time` を決める |
| `tb3_operation/robot.py` | 車体とセンサーをまとめ、`robot_state_publisher` を起動する。どの `platform` でも共通 |
| `urdf/robot.urdf.xacro` | 車体にセンサーを付けて、1つのロボットにまとめる |
| `config/manual.rviz` | `manual_launch.py` のRVizの表示 |
| `config/camera.rviz` | カメラの表示。`use_camera:=True` のときだけ、`manual.rviz` かNav2の標準の表示に加える |
| `tb3_operation/rviz.py` | 上の表示を加えた設定を作る |

`--symlink-install` を付けてビルドしていれば、どれも、変更は起動し直すだけで反映される。
