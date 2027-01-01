# 04. ワールド、車体、センサーを入れ替える構成

シミュレーションのワールド、ロボットの車体、センサーを、フォルダごとに入れ替える構成と、その理由をまとめる。使い方は [README](../README.md) にある。

- 時期：2027年1月
- 状態：段階2まで実装し、シミュレーションで確認した（4章）。ほかの車体やセンサーの一式は、まだない（3章）

---

## 1. 構成

`environment/` の3つのフォルダが、それぞれ1つのROSパッケージである。その中の1つのフォルダが、1つの対象を表す。起動ファイルの引数で、フォルダの名前を指定する。

| 引数とパッケージ | 標準の対象 | 入れるもの |
|---|---|---|
| `world_model` | `tb3_sandbox` | ワールド、地図、開始位置、目的地 |
| `body_model` | `tb3_waffle` | 筐体、駆動、速度、Nav2に伝える大きさ。アームの制御もここに置く |
| `sensor_model` | `tb3_waffle_kit` | LiDAR、IMU、カメラの一式と、その取り付け位置 |

```mermaid
flowchart LR
    world["world_model"] -->|"ワールド、開始位置"| gazebo["Gazebo"]
    body["body_model"] -->|"車体の形、駆動"| robot["robot.urdf.xacro"]
    sensor["sensor_model"] -->|"センサー、取り付け位置"| robot
    robot --> gazebo
    robot --> rsp["robot_state_publisher"]
    body -->|"topicの一覧"| bridge["ros_gz_bridge"]
    sensor -->|"topicの一覧"| bridge
    world -->|"地図"| nav2["Nav2"]
    body -->|"半径、速度"| params["nav2_params.yaml に上書き"]
    sensor -->|"scanの設定"| params
    params --> nav2
    body -->|"手動の速度"| joy["joy_launch.py"]
    world -->|"開始位置、目的地"| navigate["navigate.py"]
```

**対象のフォルダに必要なファイル**：足りなければ、起動時に名前を示すエラーになる。

| 対象 | ファイル | 内容 |
|---|---|---|
| `world_model` | `world.sdf.xacro` | Gazeboのワールド。引数 `headless` を受け取る |
| | `world.yaml` | 地図、モデルの場所、開始位置、目的地 |
| `body_model` | `urdf/body.urdf.xacro` | 車体の形と、Gazeboでの駆動 |
| | `config/bridge.yaml` | `odom`、`tf`、`joint_states`、`cmd_vel` |
| | `config/nav2.yaml` | Nav2の設定のうち、車体で決まる値 |
| | `config/teleop.yaml` | 手動の速度 |
| `sensor_model` | `urdf/sensors.urdf.xacro` | センサーの形と性能 |
| | `config/calibration.yaml` | 取り付け位置 |
| | `config/bridge.yaml` | `scan`、`imu`、カメラの画像 |
| | `config/nav2.yaml` | Nav2の設定のうち、センサーで決まる値 |

- **ワールドには、`Physics`、`UserCommands`、`Sensors`、`Imu` のプラグインが要る。** ないと、ロボットを置けなかったり、センサーの値が出なかったりする。画面に表示するには `SceneBroadcaster` も要る。
- 地図の原点は、ワールドの原点に合わせる。`navigate.py` は、両者が同じ座標だとみなして判定する。
- 2つのxacroは、`tb3_operation` の `urdf/robot.urdf.xacro` が1つのロボットにまとめる。車体は `base_link` を必ず持ち、センサーはその下に付く。Nav2の標準の設定では、`base_footprint` も要る。
- 形のファイルは、各フォルダの `meshes/` に置き、`package://${body_share}/meshes/…` か `package://${sensor_share}/meshes/…` と書く。フォルダをコピーしても、自分のファイルを指す。
- Nav2の設定は、`params_file`、`body_model`、`sensor_model` の順に重ね、後のものが優先される。リストは、全体が置き換わる。

**取り付け位置**：`calibration.yaml` は2段に分かれている。単位はmとrad。

| 段 | 内容 | 直すとき |
|---|---|---|
| `base_link` → `sensor_kit_base_link` | 車体から見た、センサー一式の位置。原点はLiDAR | 一式を別の車体に載せる |
| `sensor_kit_base_link` → 各センサー | 一式の中での位置 | センサーを1つずつ校正する |

値を変えると、TFとGazeboの両方に反映される。ビルドは要らず、起動し直すだけでよい。

---

## 2. この構成にした理由

[Autowareの構成](https://github.com/autowarefoundation/autoware-documentation/blob/main/docs/tutorials/integrating-autoware/creating-vehicle-and-sensor-model/index.md)を参考にした。

| 決めたこと | Autoware | 理由 |
|---|---|---|
| 起動の引数で、対象の名前を指定する | 同じ | |
| センサーは、1つずつではなく一式を単位にする | 同じ | |
| 取り付け位置は、センサー側の校正ファイルに書く | 同じ | 実機で校正した値を、センサー一式と一緒に管理するため。同じセンサーでも、車体や個体が違えば別のフォルダにする |
| パッケージは種類ごとに1つ | 対象ごとに2つ | フォルダを加えるだけで、対象を増やせる |
| ワールドも同じ仕組みにする | なし | シミュレーションの場所も入れ替えるため |

`nav2_bringup` の `tb3_simulation_launch.py` は使わない。URDFとtopicの一覧が固定されていて、車体を入れ替えられないためである。自分の起動ファイルでは、ワールドのファイルを作り終えてからGazeboを起動する。

---

## 3. 進め方

| 段階 | 内容 | 状態 |
|---|---|---|
| 1 | フォルダと引数を作り、起動ファイルを共通にする。形は `nav2_minimal_tb3_sim` のものを参照する（段階2で置き換えた） | 済み |
| 2 | 車体とセンサーの形を分け、取り付け位置を校正ファイルにする | 済み |
| 3 | 別のワールド（`depot`）と車体（TurtleBot3 Burger）を加え、片方ずつ入れ替えて走らせる | 未着手 |
| 4 | 対象を加える手順書を作る | 未着手 |

**段階2で直したこと**

| 変更前 | 変更後 |
|---|---|
| 同じロボットが、URDFとSDFの2か所に書かれていた | URDFだけにした。Gazeboが自分でSDFに変換する |
| LiDARの高さが、URDFでは地面から0.132m、SDFでは0.160mだった | 校正ファイルの値（0.132m）だけを使う |
| 左右の車輪の間隔が、位置では0.288m、駆動の計算では0.287mだった | 0.288mにそろえた |
| LiDARの最短距離が0.00001mだった | 実物と同じ0.12mにした。位置を下げたので、短いままだと自分の外装が見えるおそれがある |
| カメラの位置が二重に足され、画像もROSに渡っていなかった | 位置を直した。`use_camera:=True` を付けると、深度の画像が `/camera/depth/image_raw` に出る |
| 後ろのキャスターは、転がる球だった | URDFに球の関節がないので、摩擦のない、滑る箱にした |
| 質量は、SDFの丸めた値だった | URDFの値にした |
| 車体の形のファイルを、`nav2_minimal_tb3_sim` から読んでいた | `body_model` と `sensor_model` に置いた。実機では、シミュレーションのパッケージが要らない |

## 4. 確認した結果

### 段階1（2027年1月1日）

| 項目 | 結果 |
|---|---|
| ロボット、ワールド、Nav2の設定を、変更前のものと比べる | 内容が一致した |
| `nav2_launch.py` で `navigate.py`（地図あり2回、SLAM 2回） | 4回とも3か所すべてに到着。ずれ0.07〜0.20m |
| `nav2_teleop_launch.py` で同じもの（地図あり1回、SLAM 1回） | 2回とも3か所すべてに到着。ずれ0.07〜0.19m |
| `manual_launch.py` で、キーボードの入力を2秒送る | 0.34m進み、入力が途切れると止まった |
| 仮想の画面で `manual_launch.py` と `nav2_launch.py` | GazeboとRVizに表示された |
| フォルダを加えてビルドし、ワールドと車体の設定を替える | 空のワールドの指定した位置に現れ、Nav2の半径と速度も変わった |
| ない名前を指定する | 使える名前を示すエラーになった |

起動直後にGazeboが終了する問題（[01](01_verification.md) の2章）は、11回の起動では起きなかった。元の頻度が低いので、解消したとはまだ言えない。

### 段階2（2027年1月1日）

| 項目 | 結果 |
|---|---|
| TFの位置を、変更前のURDFと比べる | すべて一致。加わったのは `sensor_kit_base_link` だけ |
| `navigate.py`（`nav2_launch.py` で地図ありとSLAM、`nav2_teleop_launch.py` でSLAM） | 3回とも3か所すべてに到着。ずれ0.13〜0.19m |
| 校正ファイルで、センサー一式を0.1m高くする | TFの全センサーと、GazeboのLiDARが0.1m上がった |
| 約1.0rad/sで6.28秒旋回したときの、オドメトリと実際の向きの差 | 0.001rad未満。段階1の構成では0.022rad |
| LiDARに自分の車体が写るか | 写らない（0.25m以内の値は0個） |
| 深度カメラの正面の距離を、LiDARと比べる | 4.55m。LiDARの4.69mから、取り付け位置の差0.13mを引いた値とほぼ同じ |
| `manual_launch.py` でキーボードの入力を2秒送る | 0.35m進み、入力が途切れると止まった |
| 仮想の画面で `manual_launch.py` | GazeboとRVizに表示された |

手動での割り込み、Joypadの実物、実機での校正は、確認していない。
