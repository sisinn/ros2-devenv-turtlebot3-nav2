# ワールド、車体、センサーを加える手順

[model-definition-turtlebot3-nav2](https://github.com/sisinn/model-definition-turtlebot3-nav2) に新しい対象を加え、走らせて確かめるまでの手順をまとめる。

```
ros_ws/src/environment/    setup.sh が model-definition-turtlebot3-nav2 を取得した場所
  add-model.md          この手順書と同じ内容
  model_definition/     対象を名前で探して読むPythonの部品。対象を加えるときは変えない
  body_model/
    tb3/                パッケージ tb3_body_model
      parts/            TurtleBot3の車体が共有する部品
      tb3_waffle/       対象
      tb3_burger/
  sensor_model/
    tb3/                パッケージ tb3_sensor_model
      parts/            TurtleBot3のセンサー一式が共有する部品
      tb3_waffle_kit/
      tb3_burger_kit/
  world_model/
    tb3_sandbox/        パッケージ tb3_sandbox_world（1つの対象が1つのパッケージ）
    depot/              パッケージ depot_world
```

`tb3_operation` の起動ファイルは、引数 `world_model`、`body_model`、`sensor_model` で指定された名前のフォルダを探し、車体にセンサーを付けて1つのロボットにまとめる。

フォルダの場所は、`ros_ws/src/environment/` から書く。表の中のファイル名は、作る対象のフォルダから書く。

| 加えたいもの | 読む章 |
|---|---|
| ワールド | 2章 |
| TurtleBot3の、別の車体 | 3章と4章 |
| センサーの一式、実機1台ごとの校正値 | 4章 |
| TurtleBot3以外の機種 | 5章 |

---

## 1. 共通の決まり

- 対象の名前は、フォルダの名前で決まる。ほかのパッケージの対象とも重ならない名前にする。
- ファイルは、PCの `ros_ws/src/environment/` で編集する。コンテナの中では、`/ws/src/environment/` に見える。
- コマンドは、このリポジトリの一番上で `docker compose exec dev bash` を実行し、入ったコンテナの中で実行する。
- **ファイルやフォルダを加えたら、ビルドし直す。** 中身を変えただけなら、起動し直すだけでよい。
- **新しいパッケージを作ったときは、ビルドの後にコンテナの `bash` に入り直す。** 入り直すまで、新しいパッケージは見つからない。
- 起動し直すときは、前の起動を `Ctrl+C` で止めてからにする。
- 1つずつ替える。ワールドと車体を同時に新しくすると、うまく動かないときに原因が分からない。

---

## 2. ワールドを加える

ここでは、部屋 `my_room` を作る例で説明する。

### 2.1 フォルダを作る

`world_model/tb3_sandbox/` を `world_model/my_room/` にコピーし、次のように変える。

| ファイル | 変えるところ |
|---|---|
| `package.xml` | `<name>` を `my_room_world` にする。`<description>` も直す。`exec_depend` は、`world.sdf.xacro` と `world.yaml` で使うパッケージだけにする（`xacro` は残す） |
| `CMakeLists.txt` | `project()` を `my_room_world` にする。ほかは変えない |
| `world.sdf.xacro` | 2.2節 |
| `world.yaml` | 2.3節 |

### 2.2 `world.sdf.xacro` を書く

次の例は、8m×6mの部屋の中央に、0.5m角の柱を置いたものである。

```xml
<?xml version="1.0"?>
<sdf version="1.9" xmlns:xacro="http://www.ros.org/wiki/xacro">
  <xacro:arg name="headless" default="true"/>

  <!-- x, y: center [m], dx, dy: size [m] -->
  <xacro:macro name="box" params="name x y dx dy">
    <model name="${name}">
      <static>true</static>
      <pose>${x} ${y} 0.5 0 0 0</pose>
      <link name="link">
        <collision name="collision">
          <geometry><box><size>${dx} ${dy} 1.0</size></box></geometry>
        </collision>
        <visual name="visual">
          <geometry><box><size>${dx} ${dy} 1.0</size></box></geometry>
        </visual>
      </link>
    </model>
  </xacro:macro>

  <world name="my_room">
    <physics name="3ms" type="ode">
      <max_step_size>0.003</max_step_size>
      <real_time_factor>1</real_time_factor>
    </physics>
    <plugin filename="gz-sim-physics-system" name="gz::sim::systems::Physics"/>
    <plugin filename="gz-sim-user-commands-system" name="gz::sim::systems::UserCommands"/>
    <plugin filename="gz-sim-sensors-system" name="gz::sim::systems::Sensors">
      <render_engine>ogre2</render_engine>
    </plugin>
    <plugin filename="gz-sim-imu-system" name="gz::sim::systems::Imu"/>
    <xacro:unless value="$(arg headless)">
      <plugin filename="gz-sim-scene-broadcaster-system"
              name="gz::sim::systems::SceneBroadcaster"/>
    </xacro:unless>

    <light name="sun" type="directional">
      <pose>0 0 10 0 0 0</pose>
      <direction>-0.5 0.1 -0.9</direction>
    </light>
    <model name="ground_plane">
      <static>true</static>
      <link name="link">
        <collision name="collision">
          <geometry><plane><normal>0 0 1</normal><size>100 100</size></plane></geometry>
        </collision>
        <visual name="visual">
          <geometry><plane><normal>0 0 1</normal><size>100 100</size></plane></geometry>
        </visual>
      </link>
    </model>

    <xacro:box name="wall_north" x="0" y="3" dx="8.2" dy="0.2"/>
    <xacro:box name="wall_south" x="0" y="-3" dx="8.2" dy="0.2"/>
    <xacro:box name="wall_east" x="4" y="0" dx="0.2" dy="6.2"/>
    <xacro:box name="wall_west" x="-4" y="0" dx="0.2" dy="6.2"/>
    <xacro:box name="pillar" x="0" y="0" dx="0.5" dy="0.5"/>
  </world>
</sdf>
```

- **プラグインは、どれも省かない。** ないと、次のようになる。

| プラグイン | ないとき |
|---|---|
| `Physics` | 何も動かず、LiDARの値も出ない |
| `UserCommands` | ロボットを置けない |
| `Sensors` | カメラの値が出ない |
| `Imu` | IMUの値が出ない |
| `SceneBroadcaster` | Gazeboの画面に何も出ない。画面なしのときは要らない |

- **LiDARに見せたい物には、`<visual>` だけでなく `<collision>` も書く。** LiDARは、物理エンジンの当たり判定で測る。カメラは逆に、`<visual>` だけを見る。配布されているモデルには、`<collision>` のない物がある。中身を変えずに加えるには、`depot` の `world.sdf.xacro` のように `experimental:params` を使う。
- すでにあるワールドを使うときは、`tb3_sandbox` のように `xacro:include` で読み込む。そのワールドにも、上のプラグインがあるかを確かめる。
- `model://<名前>` でモデルを読み込むときは、その親フォルダを `world.yaml` の `model_paths` に書く。

### 2.3 `world.yaml` を書く

最初は、地図なしで書く。

```yaml
# x and y in the world [m]. The robot starts facing along x.
start: [-2.0, -1.5]
# min x, min y, max x, max y in the world [m]: the outer walls and about 1 m more
bounds: [-5.0, -4.0, 5.0, 4.0]
# For navigate.py
goals:
  - [2.0, -1.5]
  - [2.0, 1.5]
  - [-2.0, -1.5]
```

| 項目 | 内容 |
|---|---|
| `start` | 開始位置。ロボットは、x軸の正の向きで始まる |
| `bounds` | 走る範囲。外側の壁より1mほど広くする。SLAMで、経路を計画する地図の大きさになる。この外には行けない。省くと、SLAMの地図が広がるたびに、カメラだけに見える低い障害物を忘れる |
| `goals` | `navigate.py` の目的地。障害物から0.5m以上離す |
| `map` | 地図。なければ、`slam:=True` でだけ動く |
| `map_origin` | 地図の原点の、ワールドでの位置。省くと `[0.0, 0.0]` |
| `graph` | Nav2の経路のグラフ。なくてもよい |
| `model_paths` | `model://` のモデルがあるフォルダの一覧。なくてもよい |

ファイルは、このフォルダからの相対パスか、`package://<パッケージ>/<パス>` で書く。

### 2.4 SLAMで走らせ、地図を作る

```bash
colcon build --packages-select my_room_world

# 端末1
ros2 launch tb3_operation nav2_launch.py headless:=True use_rviz:=False world_model:=my_room slam:=True

# 端末2
ros2 run tb3_operation navigate.py --world-model my_room --slam
mkdir -p /ws/src/environment/world_model/my_room/map
ros2 run nav2_map_server map_saver_cli -f /ws/src/environment/world_model/my_room/map/map \
  --ros-args -p use_sim_time:=true
```

地図は、端末1を止める前に保存する。まだ見えていない場所があれば、`goals` を増やすか、`nav2_teleop_launch.py` で手動で走ってから保存する。

### 2.5 地図を登録する

`world.yaml` に、次の2つを加える。**SLAMの地図は、ロボットの開始位置が原点になる。** そのため、`map_origin` は `start` と同じ値にする。

```yaml
map: map/map.yaml
map_origin: [-2.0, -1.5]
```

端末1を止めてから、ビルドし直し、地図ありで走らせる。

```bash
colcon build --packages-select my_room_world
ros2 launch tb3_operation nav2_launch.py headless:=True use_rviz:=False world_model:=my_room    # 端末1
ros2 run tb3_operation navigate.py --world-model my_room                                        # 端末2
```

ほかで作られた地図を使うときは、原点がワールドのどこにあるかを調べて `map_origin` に書く。向きがワールドと違う地図は使えない。分からないときは、上の手順で作り直すほうが早い。

---

## 3. TurtleBot3の車体を加える

`body_model/tb3/tb3_burger/` をコピーして、`body_model/tb3/<車体>/` を作る。`package.xml` と `CMakeLists.txt` は変えなくてよい。

| ファイル | 変えるところ |
|---|---|
| `urdf/body.urdf.xacro` | 筐体の形、質量、キャスターの位置 |
| `config/drive.yaml` | 車輪の間隔と半径、最高の速度と加速度、`/odom` と `/joint_states` の頻度。必ず要る |
| `meshes/` | 筐体の形のファイル。元のファイルのライセンスを確かめ、出典をxacroの先頭に書く |
| `config/nav2.yaml` | 下の表 |
| `config/teleop.yaml` | 手動の速度 |
| `config/bridge.yaml` | 車輪だけの車体なら、変えない |

- リンク `base_footprint`（地面の高さ）と `base_link` は、必ず残す。センサーは `base_link` に付く。
- 車輪の間隔は、`drive.yaml` の `wheel_separation` の1か所だけに書く。位置と駆動の計算で値が違うと、オドメトリがずれる。
- 車輪の高さは、`drive.yaml` の `wheel_radius` から計算する。見た目の形（`tire.dae`）の大きさは変わらない。
- 形のファイルは、`package://${body_share}/meshes/<ファイル>` と書く。

**`config/nav2.yaml` の値**

| 値 | 決め方 |
|---|---|
| `robot_radius` | `base_link` から、車体の最も遠い角までの距離。2か所にある |
| `vx_max`、`max_velocity` | 実機の最高速度以下。2つをそろえる |
| `inflation_radius` | **0.7のまま始める。** Burgerでは、0.5にすると柱の間で止まった |
| `vx_std` | **書かない（標準の0.2を使う）。** Burgerでは、0.1にすると目的地の手前で止まった |

LiDARの高さなどが変わるので、センサーの一式も作る（4章）。

---

## 4. センサーの一式を加える

次のどちらの場合も、`sensor_model/tb3/` の近いものをコピーして作る。

- **別の車体に載せる、センサーを替える**：`<車体>_kit` のように名前を付ける。
- **実機を1台ずつ校正する**：`tb3_burger_kit_01` のように、1台ごとに作る。変えるのは `config/calibration.yaml` だけである。

| ファイル | 変えるところ |
|---|---|
| `config/calibration.yaml` | 取り付け位置。1段目は車体から一式まで、2段目は一式から各センサーまで |
| `config/lidar.yaml` | LiDARの点の数、回転の速さ、測れる距離、ドライバの時刻と点の順番。回りながら測るLiDARだけに要る |
| `config/imu.yaml` | IMUの頻度と誤差。必ず要る |
| `config/camera.yaml` | カメラの画角、解像度、更新の頻度、見える距離。`r200.urdf.xacro` を使う一式だけに要る |
| `urdf/sensors.urdf.xacro` | 使うセンサーの一覧。`parts/` の部品を読み込んで並べる |
| `config/bridge.yaml` | ROSに渡すtopic |
| `config/nav2.yaml` | Nav2が使うセンサーと、その距離 |

**新しい種類のセンサー**は、`parts/urdf/` に部品を1つ加える。`lds_03.urdf.xacro` をコピーし、次をそろえる。

1. マクロの先頭で `<xacro:mount parent="${parent}" child="<リンク>"/>` を呼ぶ。
2. 同じ名前のリンクを、`calibration.yaml` の `sensor_kit_base_link` の下に書く。なければ、起動時に `The yaml dictionary has no key` というエラーになる。
3. センサーの `<topic>` と、`bridge.yaml` の `topic_name` をそろえる。`<frame_id>` は、値の基準になるリンクにする。
4. 最短距離（LiDARの `min`、カメラの `near`）は、自分の外装より遠くする。短いと、外装が障害物に見える。

**回りながら測るLiDAR**は、1周する間に車体が動くので、走ると点群が歪む。`lds_03.urdf.xacro` は、プラグイン `gazebo_turning_2dlidar_system`（このリポジトリの `src/gazebo_turning_2dlidar_system/`）で、この歪みも再現する。一式に `config/lidar.yaml` があると、起動ファイルが、補正するノードを加える。

- センサーの種類は `lidar` にし、topicは `$(arg scan_topic)` にする。起動ファイルが、補正の有無に合わせて名前を渡す。プラグインがROSに直接出すので、`bridge.yaml` には書かない。
- `reversed` と `stamp_at_end` は、実機のドライバのソースで確かめる。違うと、補正で歪みが増える。`reversed` は、点を測った順と逆に並べているとき、`stamp_at_end` は、1周の終わりの時刻を付けているときに `true` にする。
- 歪みを考えないときは、`lidar.yaml` を置かず、プラグインの代わりに、種類を `gpu_lidar`、topicを `/scan` にして、`bridge.yaml` にも書く。

カメラのように計算の重いセンサーは、`r200.urdf.xacro` のように `$(arg use_camera)` で囲む。

**深度カメラの点群をNav2に使わせるとき**は、`tb3_waffle_kit` の設定をコピーし、次に気を付ける。

- Gazeboの点群は、xが前を向く。`<frame_id>` の光学フレーム（zが前）とは合わないので、`bridge.yaml` の `frame_id` で、xが前を向くリンクに変える。合わないと、障害物が違う場所に現れる。
- `nav2.yaml` の `qos_overrides` を残す。ないと、大きな点群はNav2にほとんど届かず、エラーも出ない。topicの名前を変えたら、ここも変える。
- `min_obstacle_height` は、床を障害物と間違えない高さにする。
- カラーと深度を別の位置から撮るために、`r200.urdf.xacro` ではセンサーを2つに分けている。
- センサーの種類を `rgbd_camera` にすると、カラー画像、深度の画像、点群が1つのセンサーから出る。Gazeboのtopicは `<topic>` の下に `/image`、`/depth_image`、`/points`、`/camera_info` が付くので、`bridge.yaml` でROSの名前に変える。
- global costmapでは、LiDARと別の層（`camera_layer`）にする。同じ層だと、低い物の上を通るLiDARが、カメラの見つけた物を消す。

---

## 5. TurtleBot3以外の機種を加える

機種ごとに、車体とセンサーのパッケージを1つずつ作る。`tb3/parts/` は、ほかの機種から使わない。ここでは、機種 `mybot` を例にする。

1. `body_model/tb3/` を `body_model/mybot/` に、`sensor_model/tb3/` を `sensor_model/mybot/` にコピーする。
2. コピーした先で、使わない対象のフォルダを消し、残した対象の名前を変える。**名前を変えないと、TurtleBot3のものと重なってエラーになる。**
3. 2つの `mybot/` の中で、パッケージの名前を書き換える。`package.xml`、`CMakeLists.txt`、xacroの `$(find …)` と `package://…` が変わる。

   ```bash
   cd /ws/src/environment
   grep -rlI tb3_body_model body_model/mybot | xargs sed -i 's/tb3_body_model/mybot_body_model/g'
   grep -rlI tb3_sensor_model sensor_model/mybot | xargs sed -i 's/tb3_sensor_model/mybot_sensor_model/g'
   ```

4. 3章と4章と同じように、中身を直す。`parts/` も、その機種のものにする。

- `CMakeLists.txt` の `ament_index_register_resource(…)` は、`body_model` か `sensor_model` のまま変えない。起動ファイルが、これを目印に探す。
- 左右の車輪の差で曲がらない車体は、xacroの駆動のプラグインのほかに、`config/nav2.yaml` の `motion_model` と `robot_model_type` も変える。この環境では、まだ試していない。
- アームを付けるときは、`gz_ros2_control` などをこのリポジトリの `Dockerfile` に加え、制御の設定を車体の `config/` に置く。これも、まだ試していない。

---

## 6. 確かめる

3章から5章で作ったものは、次の順に確かめる。`<車体>` と `<センサー>` は、作った対象の名前にする。

**1. 形**：ビルドして、エラーなく組み立てられるかを見る。

```bash
colcon build --packages-select tb3_body_model tb3_sensor_model    # 5章なら mybot_body_model mybot_sensor_model
BODY=$(ros2 pkg prefix --share tb3_body_model)/<車体>
SENSOR=$(ros2 pkg prefix --share tb3_sensor_model)/<センサー>
xacro $(ros2 pkg prefix --share tb3_operation)/urdf/robot.urdf.xacro \
  body_folder:=$BODY sensor_folder:=$SENSOR > /tmp/robot.urdf
gz sdf -p /tmp/robot.urdf > /tmp/robot.sdf && echo OK
```

**2. 手動**：標準のワールドで動かし、見た目とセンサーの値を見る。

```bash
ros2 launch tb3_operation manual_launch.py headless:=False body_model:=<車体> sensor_model:=<センサー>   # 端末1
ros2 run tb3_operation joy.py                                                                            # 端末2
```

- [ ] ロボットが傾いたり、震えたり、沈んだりしない
- [ ] RVizで、センサーが車体の正しい位置にある
- [ ] RVizで、LiDARの点が壁と柱の形になり、車体の近くに余分な点がない
- [ ] `ros2 topic hz /scan` と `ros2 topic hz /imu` に、値が出る
- [ ] 前後と旋回ができ、キーを離すと止まる

**3. オドメトリ**：少し走ってから、止まった状態で次の2つを比べる。`/odom` は開始位置からの値なので、`start` を足すと、Gazeboの位置とほぼ同じになる。大きくずれるときは、車輪の間隔と半径を確かめる。

```bash
gz model -m robot -p
ros2 topic echo --once /odom --field pose.pose
```

**4. 自律走行**：地図ありとSLAMの両方で、`navigate.py` の終了コードが0になるかを見る。

```bash
ros2 launch tb3_operation nav2_launch.py headless:=True use_rviz:=False body_model:=<車体> sensor_model:=<センサー>   # 端末1
ros2 run tb3_operation navigate.py                                                                                     # 端末2
```

SLAMでは、端末1に `slam:=True`、端末2に `--slam` を加える。1回の成功は偶然のこともあるので、何回か走らせる。

**5. 記録**：[README](README.md) の「ワールド、車体、センサーを替える」の表と、`ros_ws/src/environment/README.md` の「入っているもの」の表に、名前を加える。加えた対象は、`ros_ws/src/environment/` の中でコミットする。

---

## 7. うまくいかないとき

| 起きたこと | 確かめること |
|---|---|
| `no body_model "…"` | 名前の間違い。フォルダを加えた後に、ビルドしたか。新しいパッケージなら、コンテナに入り直したか |
| `… lacks: …` | 表示されたファイルを加えて、ビルドし直す |
| `… lacks: config/drive.yaml` か `config/imu.yaml` | 定義が `0.0.6` までのときに作った対象には、このファイルがない。近い対象のものをコピーして値を直し、xacroも、それを読む形に変える。コピー元の `urdf/body.urdf.xacro` か `urdf/sensors.urdf.xacro` の `xacro.load_yaml` の行が手本になる |
| `more than one …` | 同じ名前の対象が2つある。表示された一方の名前を変える |
| `world.yaml names no map` | 地図がない。`slam:=True` を付けるか、2.5節のとおりに登録する |
| `The yaml dictionary has no key '…'` | `calibration.yaml` に、そのセンサーのリンクがない |
| ロボットの形が表示されない | 形のファイルの `package://` のパス。加えた後に、ビルドしたか |
| ロボットが現れない、センサーの値が出ない | ワールドのプラグイン（2.2節） |
| `Detected jump back in time` が続き、Nav2が落ちる | 前の起動が残り、シミュレーションが2つ動いている。`docker compose restart dev` で、すべて止める |
| `Failed to make progress` で止まる | `inflation_radius`、`vx_std`、`vx_max`（3章） |
| `nav2=SUCCEEDED` なのに、ずれが大きくて `NG` になる | `map_origin`（2.5節）。どの目的地でも同じ向きにずれるなら、これが原因である |
| `<ワールド>/world.yaml: … is outside of bounds` | `start` か `goals` が `bounds` の外にある（2.3節） |
| `navigate.py` の目的地がおかしい | `--world-model` を付けたか |
