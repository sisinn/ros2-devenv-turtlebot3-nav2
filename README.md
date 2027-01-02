# ros2-devenv-turtlebot3-nav2

TurtleBot3のシミュレーションで、自律移動（Nav2）を動かす

ROS 2 Lyrical、Gazebo Jetty、Nav2を、すべてDocker上で動かす。
Nav2、SLAM、ロボットのモデルは、直したり、機能やデバッグ用の出力を加えたりできるように、ソースからビルドする。
ロボットは3つの目的地を順に回る。到着したかは、Nav2の報告に加えて、Gazebo上の実際の位置とも照合して判定する。

- 地図がある場合と、地図を作りながら走る場合（SLAM）の両方を試せる
- 画面もGPUもない環境でも動く
- 共通環境 `ros2-devenv` に、プロジェクトごとの環境を重ねる例にもなっている

## システムの構成

システムは、ロボットの側（センサー、オドメトリ、駆動）と、Nav2の側（地図、自己位置、経路）に分かれる。2つの間でやり取りするtopicは、どの構成でも同じである。このため、Nav2の側を変えずに、ロボットの側をシミュレータや実機に取り替えられる。

- **`PROFILE`** は、何をビルドするかを選ぶ（`.env` か、`docker compose up` のとき）。
- **`platform`** は、ロボットの側として何を起動するかを選ぶ（起動ファイルの引数）。

| `PROFILE` | `platform` | ロボットの側 | Nav2の側 | 状態 |
|---|---|---|---|---|
| `gazebo`（標準） | `gazebo`（標準） | Gazebo | 同じPC | 使える |
| `gazebo` か `core` | `loopback` | Nav2に付属の簡易シミュレータ | 同じPC | 使える |
| `core` | `none` | 別に動かしたもの | このPC | 使える |
| `robot-pc-debug`、`robot-pc-release` | `remote` | 実機。ロボットでは `robot-driver` を使う | PC | 実機では未確認 |
| `robot-onboard-debug`、`robot-onboard-release` | `real` | 実機 | ロボットの中 | 実機では未確認 |

箱庭（`hakoniwa`）も、ロボットの側として加える予定である。

図の見方：

- **橙色の四角**：このプロジェクトで作ったか、直したもの
- **灰色の四角**：ほかから取得して、そのまま使うもの
- **角の丸い枠**：topic

センサーの位置のTFを出す `robot_state_publisher` は、どの構成でもロボットの側にあるので、図では省いた。どの構成でも、ロボットの形の定義は共通である。

### Gazebo（`PROFILE=gazebo`、`platform:=gazebo`）

実機のドライバと同じ形のデータを、Gazeboから作る。`/scan` と `/odom` を作るところが、このプロジェクトの中心である。

```mermaid
flowchart TB
    subgraph robot["ロボットの側：tb3_gazebo"]
        model["ワールド、車体、<br>センサーの定義"]:::own
        gazebo["Gazebo"]:::ext
        lidar["LiDARの再現<br>gazebo_turning_2dlidar_system"]:::own
        imu_odom["オドメトリ<br>imu_odometry_node"]:::own
        raw(["/scan_raw"])
        wheels(["/odom_wheels、/imu"])
        deskew["点群の歪みの補正<br>ros2_deskew_laser_scan"]:::own
        model --> gazebo
        gazebo --> lidar --> raw --> deskew
        gazebo -->|ros_gz_bridge| wheels --> imu_odom
    end
    scan(["/scan"])
    odom(["/odom、TF"])
    cmd(["/cmd_vel"])
    subgraph nav["Nav2の側：tb3_operation"]
        nav2["Nav2、SLAM<br>設定だけを変更"]:::ext
        navigate["走行と判定<br>navigate.py"]:::own
        navigate -->|目的地| nav2
    end
    deskew --> scan --> nav2
    imu_odom --> odom --> nav2
    odom --> deskew
    nav2 --> cmd -->|ros_gz_bridge| gazebo
    gazebo -.->|実際の位置| navigate
    classDef own fill:#ffe0b2,stroke:#e65100,stroke-width:2px,color:#000
    classDef ext fill:#eceff1,stroke:#78909c,color:#000
```

時刻は、Gazeboが出す `/clock` を使う。手動の操作（`joy.py`）を加えると、`/cmd_vel` の手前に、Nav2と手動の指令を切り替える `twist_mux` が入る。

### 簡易シミュレータ（`PROFILE` は `gazebo` か `core`、`platform:=loopback`）

物理の計算をせず、指令どおりに動いたことにする。軽く、Gazeboのない `core` でも動くので、Nav2の設定や経路の計画を手早く試せる。

```mermaid
flowchart LR
    subgraph robot["ロボットの側"]
        map["地図、開始位置<br>（ワールドの定義）"]:::own
        start["開始位置を伝える<br>start_pose.py"]:::own
        loopback["簡易シミュレータ<br>nav2_loopback_sim"]:::ext
        map --> start --> loopback
        map -->|壁| loopback
    end
    data(["/scan、/odom、TF<br>（地図上の正しい位置）"])
    cmd(["/cmd_vel"])
    subgraph nav["Nav2の側：tb3_operation"]
        nav2["Nav2<br>位置の推定なし"]:::ext
        navigate["走行と判定<br>navigate.py"]:::own
        navigate -->|目的地| nav2
    end
    loopback --> data --> nav2 --> cmd --> loopback
    classDef own fill:#ffe0b2,stroke:#e65100,stroke-width:2px,color:#000
    classDef ext fill:#eceff1,stroke:#78909c,color:#000
```

時刻は、簡易シミュレータが出す `/clock` を使う。歪みの補正とオドメトリの計算は、通らない。

### シミュレータなし（`PROFILE=core`、`platform:=none`）

Nav2の側だけを起動する。ロボットの側は、同じtopicを出すものなら何でもよい。時刻は、PCの時刻を使う。

```mermaid
flowchart LR
    other["別に動かした<br>ロボット"]:::ext
    input(["/scan、/odom、TF"])
    cmd(["/cmd_vel"])
    subgraph nav["Nav2の側：tb3_operation"]
        nav2["Nav2、SLAM"]:::ext
        navigate["走行と判定<br>navigate.py"]:::own
        navigate -->|目的地| nav2
    end
    other --> input --> nav2 --> cmd --> other
    classDef own fill:#ffe0b2,stroke:#e65100,stroke-width:2px,color:#000
    classDef ext fill:#eceff1,stroke:#78909c,color:#000
```

### 実機、Nav2はPC（`PROFILE=robot-pc-*`、`platform:=remote`）

歪みの補正と、指令が途切れたときの停止は、ロボットの中で動かす。無線が切れても、止まれるようにするためである。

```mermaid
flowchart LR
    subgraph pc["PC：PROFILE=robot-pc-*、platform:=remote"]
        nav2["Nav2、SLAM"]:::ext
        navigate["navigate.py"]:::own
        navigate -->|目的地| nav2
    end
    data(["/scan、/odom、TF"])
    auto(["/cmd_vel_auto"])
    subgraph robot["ロボット：PROFILE=robot-driver、tb3_robot"]
        lds["LiDAR<br>coin_d4_driver"]:::ext
        raw(["/scan_raw"])
        deskew["点群の歪みの補正<br>ros2_deskew_laser_scan"]:::own
        base["車輪、IMU<br>turtlebot3_node"]:::ext
        mux["切り替えと停止<br>twist_mux<br>stop.py"]:::own
        cmd(["/cmd_vel"])
        lds --> raw --> deskew
        base -->|/odom| deskew
        mux --> cmd --> base
    end
    deskew --> data
    base --> data
    data ==>|無線| nav2
    nav2 --> auto ==>|無線| mux
    classDef own fill:#ffe0b2,stroke:#e65100,stroke-width:2px,color:#000
    classDef ext fill:#eceff1,stroke:#78909c,color:#000
```

ロボットの側は、`tb3_robot` の `robot_launch.py` がまとめて起動する。PCとロボットは、Zenoh（`rmw_zenoh_cpp`）の1本の接続でつながる。

### 実機、Nav2もロボット（`PROFILE=robot-onboard-*`、`platform:=real`）

すべてをロボットの中で動かすので、走行は無線に頼らない。PCは、表示と操作だけに使う。

```mermaid
flowchart LR
    subgraph robot["ロボット：PROFILE=robot-onboard-*、platform:=real"]
        drivers["ドライバ<br>coin_d4_driver<br>turtlebot3_node"]:::ext
        raw(["/scan_raw"])
        deskew["点群の歪みの補正<br>ros2_deskew_laser_scan"]:::own
        scan(["/scan"])
        odom(["/odom、TF"])
        nav2["Nav2、SLAM"]:::ext
        mux["切り替えと停止<br>twist_mux<br>stop.py"]:::own
        cmd(["/cmd_vel"])
        drivers --> raw --> deskew --> scan --> nav2
        drivers --> odom --> nav2
        odom --> deskew
        nav2 -->|/cmd_vel_auto| mux --> cmd --> drivers
    end
    pc["PC<br>RViz、joy.py"]:::own
    pc -.->|"無線（操作、表示）"| robot
    classDef own fill:#ffe0b2,stroke:#e65100,stroke-width:2px,color:#000
    classDef ext fill:#eceff1,stroke:#78909c,color:#000
```

### 直しているものの置き場所

| 直しているもの | 置き場所 | 使う構成 |
|---|---|---|
| 起動ファイル、`navigate.py`、手動操作、Nav2の設定の変更 | このリポジトリの `src/tb3_operation/` | すべて |
| Gazeboの起動、車輪とIMUのオドメトリ | このリポジトリの `src/tb3_gazebo/` | Gazebo |
| 回りながら測るLiDAR | このリポジトリの `src/gazebo_turning_2dlidar_system/` | Gazebo |
| 実機のドライバの起動と設定 | このリポジトリの `src/tb3_robot/` | 実機 |
| 点群の歪みの補正 | [ros2_deskew_laser_scan](https://github.com/sisinn/ros2_deskew_laser_scan)（公開されているノードのフォーク） | Gazebo、実機 |
| ワールド、車体、センサーの定義 | [model-definition-turtlebot3-nav2](https://github.com/sisinn/model-definition-turtlebot3-nav2) | すべて。ワールドの形は、Gazeboだけが使う |

## 準備

共通環境の `ros2-devenv` を、このリポジトリの隣に置く。ソースを置く `ros_ws` は、`setup.sh` が作る。

```
<作業フォルダ>/
├ ros2-devenv/
├ ros2-devenv-turtlebot3-nav2/
└ ros_ws/
   ├ src/<役割>/<リポジトリ>/      場所は ws.repos で決まる
   ├ src/bringup/tb3_operation/    コンテナの中でだけ、このリポジトリの src/tb3_operation/ が見える
   ├ src/simulation/gazebo_turning_2dlidar_system/、tb3_gazebo/    同じように、このリポジトリの src/ の中が見える
   ├ src/robot/tb3_robot/          同じように、このリポジトリの src/tb3_robot/ が見える
   ├ src/environment/              ワールド、車体、センサーの定義と、それを読む部品（model-definition-turtlebot3-nav2）
   ├ out/<プロファイル>/           ビルドの結果（build/、install/、log/）
   └ build/、install/、log/       いつも空。コンテナの中で、out/ の中のものが見える
```

`ros2-devenv` のREADMEに従って `.env` を用意し、`docker compose build` でイメージ `ros-dev:lyrical` を作る。
`setup.sh` は [uv](https://docs.astral.sh/uv/) の `uvx` を使う。`uvx --version` がエラーになるPCでは、次でインストールし、端末を開き直す。コンテナの中ではなく、PCに入れる。

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

その後、このリポジトリで次を実行する。

```bash
cp ../ros2-devenv/.env .env
./setup.sh                                         # ソースを取得する
docker compose build
docker compose up -d
docker compose exec dev ros-env colcon build       # 10分ほどかかる
```

- `ros2-devenv` を別の場所に置いた場合は、`.env` に `ROS2_DEVENV=<パス>` を加える。
- 同じ作業フォルダに、ほかのシステムの `ros_ws` があるときは、混ざらないように `.env` に `ROS_WS=<絶対パス>` を加えてから `setup.sh` を実行する。
- ビルドには、メモリを最大で約16GB使う。結果は8GBほどになる。メモリの少ないPCでは、`.env` に `ROS_MAKEFLAGS=-j2` などを加える。

## プロファイルを切り替える

何をビルドするかを、`PROFILE` で選ぶ。

| `PROFILE` | ビルドするもの | 用途 |
|---|---|---|
| `gazebo`（標準） | 実機のドライバを除くすべて | Gazeboでのシミュレーション |
| `core` | `gazebo` から、`ros_ws/src/simulation/` を除いたもの | シミュレータなしで、Nav2などをビルドする。ロボットは別に動かす |
| `robot-pc-debug`、`robot-pc-release` | `core` と同じ | 実機を、PCのNav2で動かす |
| `robot-onboard-debug`、`robot-onboard-release` | `core` に実機のドライバを加え、RVizに関わるものを除いたもの | 実機の中で、Nav2も動かす |
| `robot-driver` | 実機のドライバと、点群の歪みの補正 | `robot-pc-*` のときに、ロボットで使う |

`debug` は、`-O2` で最適化し、`assert` とデバッグ情報を残す。`release` は、`-O3` で最適化し、どちらも外す。`robot-onboard-*` と `robot-driver` は、次のコマンドではビルドしない。「実機で動かす」を見る。

```bash
PROFILE=core docker compose up -d                  # コンテナが、このプロファイルのものに替わる
docker compose exec dev ros-env colcon build       # コマンドは、どのプロファイルでも同じ
```

- `PROFILE` を付けずに `docker compose up -d` を実行すると、標準に戻る。いつも使うプロファイルは、`.env` に `PROFILE=core` のように書く。
- ビルドの結果は、プロファイルごとに `ros_ws/out/` に残る。一度ビルドすれば、切り替えた後も、変えた部分だけがビルドされる。時間と容量は、プロファイルごとにかかる。
- 設定は `colcon/<プロファイル>.yaml` にある。ファイルを加えるとプロファイルが増える。加えた後に `setup.sh` を実行する。
- `core` では、起動ファイルと `navigate.py` に、ロボットを起動しないことを伝える。付けないと、`platform "gazebo" is not built` というエラーで終わる。簡易シミュレータ（`platform:=loopback`）は、`core` でも使える。

```bash
docker compose exec dev ros-env ros2 launch tb3_operation nav2_launch.py platform:=none
docker compose exec dev ros-env ros2 run tb3_operation navigate.py --platform none
```

`platform:=none` のときは、`/scan`、`/odom`、`/imu`、`/joint_states`、TFを、別に動かしたロボットが出す。Nav2が直接使うのは `/scan`、`/odom`、TFで、IMUは `/odom` の計算に使われる。時刻はPCの時刻を使う（`use_sim_time` の標準は `False`）。Gazeboを起動するときは、自動で `True` になる。`navigate.py` は、実際の位置を調べられないので、Nav2の報告だけで判定する。

**プロファイルができる前のワークスペースを使うとき**：`docker compose down` の後に `./setup.sh` を実行する。今までのビルドの結果は `ros_ws/out/gazebo/` に移り、そのまま使える。その後、`docker compose up -d` と `colcon build` を実行する。

**`ros_ws/src/environment/` が古いワークスペースを使うとき**：`setup.sh` は、すでにあるリポジトリの版を変えず、`ws.repos` と違うものを最後に警告する（`WARNING: not at the version in ws.repos`）。`ws.repos` の版が `0.0.7` に上がる前に作ったワークスペースでは、起動ファイルと `navigate.py` が `No module named 'model_definition'` というエラーで終わる。次のように、手動で切り替える。

```bash
git -C ../ros_ws/src/environment status            # 自分の変更があれば、先にブランチにコミットする
git -C ../ros_ws/src/environment fetch --tags
git -C ../ros_ws/src/environment switch --detach 0.0.7
docker compose exec dev ros-env colcon build       # 使うプロファイルごとに行う
```

- コンテナの `bash` に入っていたときは、ビルドの後に入り直す。入り直すまで、新しいパッケージ `model_definition` は見つからない。
- 自分のブランチで対象を加えていたときは、切り替える代わりに、そのブランチで `git merge 0.0.7` を実行する。自分で加えた車体には `config/drive.yaml`、センサーには `config/imu.yaml` も要る。直し方は [add-model.md](add-model.md) の7章にある。

## 実行

端末1で、シミュレーションを起動する。

```bash
# 地図あり、画面あり
docker compose exec dev ros-env ros2 launch tb3_operation nav2_launch.py headless:=False

# 地図あり、画面なし
docker compose exec dev ros-env ros2 launch tb3_operation nav2_launch.py headless:=True use_rviz:=False

# 地図を作りながら（SLAM）、画面なし
docker compose exec dev ros-env ros2 launch tb3_operation nav2_launch.py headless:=True use_rviz:=False slam:=True
```

端末2で、走らせて判定する。

```bash
docker compose exec dev ros-env ros2 run tb3_operation navigate.py           # 地図あり
docker compose exec dev ros-env ros2 run tb3_operation navigate.py --slam    # SLAM
```

目的地ごとに、結果が1行ずつ表示される。

```
OK goal=(0.55, -0.55) real=(0.38, -0.49) error=0.18m time=7s nav2=SUCCEEDED
```

`real` はGazebo上の実際の位置、`error` は目的地とのずれである。すべて到着し、ずれが0.35m以内なら、終了コードは0になる。

**簡易シミュレータで、手早く試す**：Gazeboの代わりに、Nav2に付属の簡易シミュレータを使う。

```bash
# 端末1
docker compose exec dev ros-env ros2 launch tb3_operation nav2_launch.py platform:=loopback
# 端末2
docker compose exec dev ros-env ros2 run tb3_operation navigate.py --platform loopback
```

- ロボットは指令どおりに動き、滑らない。**壁もすり抜ける。** ぶつかったかどうかは分からない。
- 位置はいつも正しい。位置の推定（AMCL）は動かさず、SLAMも試せない。`slam:=True` を付けると、エラーで終わる。
- 点群は地図から作り、歪まない。地図にない物と、カメラは使えない。
- `navigate.py` は、Nav2の報告だけで判定する。
- `manual_launch.py` でも使えるが、地図を読み込まないので、壁は点群に出ない。

終わったら、端末1を `Ctrl+C` で止めて片付ける。

```bash
docker compose down
```

## ワールド、車体、センサーを替える

ワールド、車体、センサーは、別のリポジトリ [model-definition-turtlebot3-nav2](https://github.com/sisinn/model-definition-turtlebot3-nav2) にあり、`setup.sh` が `ros_ws/src/environment/` に取得する。その中のフォルダの名前を、起動ファイルの引数で指定する。省くと、次の値になる。

```bash
docker compose exec dev ros-env ros2 launch tb3_operation nav2_launch.py \
  world_model:=tb3_sandbox body_model:=tb3_waffle sensor_model:=tb3_waffle_kit
```

| 引数 | 選べるもの |
|---|---|
| `world_model` | `tb3_sandbox`（柱のある広場）、`depot`（30m×15mの倉庫） |
| `body_model` | `tb3_waffle`、`tb3_burger` |
| `sensor_model` | `tb3_waffle_kit`、`tb3_burger_kit`。車体に合うものを選ぶ |

たとえば、倉庫をBurgerで走るときは、次のようにする。`depot` の建物（82MB）は、先に取得しておく。取得は1回でよい。

```bash
docker compose exec dev ros-env gz fuel download -u https://fuel.gazebosim.org/1.0/OpenRobotics/models/Depot

# 端末1
docker compose exec dev ros-env ros2 launch tb3_operation nav2_launch.py \
  world_model:=depot body_model:=tb3_burger sensor_model:=tb3_burger_kit

# 端末2
docker compose exec dev ros-env ros2 run tb3_operation navigate.py --world-model depot
```

- ワールドを替えたら、`navigate.py` にも `--world-model <名前>` を付ける。
- センサーの取り付け位置は、`ros_ws/src/environment/sensor_model/tb3/<センサー>/config/calibration.yaml` にある。変えたら、起動し直す。
- LiDARは、今のTurtleBot3に付いているLDS-03（1周0.1秒、400点、0.1〜12m）である。性能は、同じフォルダの `lidar.yaml` にある。実機と同じように回りながら測るので、走ると点群が歪む。標準では、歪みをオドメトリで補正してからNav2とSLAMに渡す。`deskew:=False` を付けると、補正しないときの動きを試せる。
  - `/scan_raw`：補正する前。実機のドライバが出すものと同じ形式
  - `/scan`：補正した後。Nav2、SLAM、RVizが使う
- オドメトリ（`/odom`）は、実機と同じように、進んだ距離を車輪から、向きをIMUから求める。車輪が滑っても、向きは正しい。`imu_odometry:=False` を付けると、車輪だけの計算を試せる。
- LiDARに見えるのは、モデルに当たり判定（`<collision>`）のある物だけである。見た目（`<visual>`）だけの物は、カメラにしか見えない。
- カメラは、標準では動かさない。`use_camera:=True` を付けると、次のtopicに出る。RVizにも表示される。カメラがあるのは `tb3_waffle_kit` だけである。
  - `/camera/color/image_raw`：カラー画像。Nav2は使わない
  - `/camera/depth/image_raw`：深度の画像
  - `/camera/depth/points`：点群
- カメラの画角、解像度、更新の頻度は、`ros_ws/src/environment/sensor_model/tb3/tb3_waffle_kit/config/camera.yaml` で、カラーと深度を別々に変えられる。変えたら、起動し直す。深度の解像度を上げると、点群も大きくなり、計算と通信が増える。
- カラーと深度は、実物と同じように、約1cm離れた位置から撮る。2つの画素は対応しないので、重ねるときは、TFと `camera_info` で位置を合わせる。
- 自分のノードで画像を受け取るときは、QoSを `reliable` にする。`best effort` だと、大きな画像は一部が届かない。
- Nav2は、カメラの点群も使って障害物を避ける。LiDARは床から約13cmの高さしか見ないので、**それより低い物は、`use_camera:=True` を付けないと避けられない。** カメラを付けても、高さ5cm未満の物は床とみなす。衝突防止（`collision_monitor`）は、LiDARだけを使う。

| `ros_ws/src/environment/` の中のフォルダ | パッケージ | 内容 |
|---|---|---|
| `world_model/<ワールド>/` | `<ワールド>_world`。1つずつ分かれている | Gazeboのワールド、地図、開始位置、目的地 |
| `body_model/tb3/<車体>/` | `tb3_body_model` | 車体の形、駆動、手動の速度、Nav2に伝える半径と速度 |
| `sensor_model/tb3/<センサー>/` | `tb3_sensor_model` | センサーの形、取り付け位置、LiDARとIMUの性能、Nav2に伝える `scan` の設定 |
| `model_definition/` | `model_definition` | 上の対象を名前で探して読むPythonの部品。`tb3_operation` が使う |

起動ファイルは、車体にセンサーを付けて1つのロボットにまとめ、GazeboとRVizの両方で使う。`tb3/parts/` には、TurtleBot3の車輪やLiDARなど、共通の部品がある。

車輪の寸法、速度と加速度の上限は、車体の `config/drive.yaml` にある。実機のドライバに渡す車輪の寸法も、この値である。IMUの頻度と誤差は、センサーの `config/imu.yaml` にある。どちらも、自分で加える対象にも必ず要る。

新しいワールド、車体、センサーを加える手順は [add-model.md](add-model.md) にある。

## 手動で操作する

Joypadで操作する。Joypadがなければ、キーボードがJoypadの代わりになる。

**Joypadを使う準備**：キーボードで操作するなら、この準備は要らない。

JoypadをPCにつなぎ、`.env` を次のように変えて `docker compose up -d` を実行する。`COMPOSE_FILE` は、今の値の末尾に `:compose.joy.yaml` を加える。

```bash
COMPOSE_FILE=<今の値>:compose.joy.yaml    # 行がなければ compose.yaml:compose.joy.yaml
JOY_GID=994                    # stat -c %g /dev/input/js0 の結果
# JOY_DEVICE=/dev/input/js1    # js0でないとき
```

`compose.joy.yaml` を加えたままJoypadを外すと、コンテナが起動しない。Joypadを使わないときは、`COMPOSE_FILE` から外す。つなぎ直したときは、`docker compose up -d --force-recreate` を実行する。

この環境をIncusのコンテナの中で動かしている場合は、先に物理PCで次を実行し、Joypadをコンテナに渡す。`gid` は、Incusのコンテナの中の `input` グループの番号（`getent group input`）にする。

```bash
incus config device add <コンテナ名> joypad unix-char source=/dev/input/js0 path=/dev/input/js0 gid=<番号> mode=0660 required=false
```

この場合は `JOY_DEVICE` を使えない。`js0` でないときは、上の `source` だけを変える。

**起動と操作**：端末1では、上の `nav2_launch.py` の代わりに、次のどちらかを起動する。

```bash
# 手動だけ（Nav2なし）
docker compose exec dev ros-env ros2 launch tb3_operation manual_launch.py headless:=False

# 自律走行に手動で割り込む（Nav2あり）
docker compose exec dev ros-env ros2 launch tb3_operation nav2_teleop_launch.py headless:=False slam:=True
```

- `manual_launch.py` の引数は、`platform`、`headless`、`use_rviz`、`use_camera` と、ワールド、車体、センサーの指定だけである。画面なしで動かすときは `headless:=True use_rviz:=False` を付ける。地図は作らず、`navigate.py` も使えない。
- `nav2_teleop_launch.py` の引数は、`nav2_launch.py` と同じである。
- `nav2_launch.py` のままでは、`joy.py` で操作しても無視される。エラーも出ない。
- `nav2_launch.py` と `joy_launch.py` を別々に起動しない。Nav2と手動の指令が混ざり、動きが不安定になる。

端末2で次を実行する。上の準備でコンテナに渡したJoypadがあればそれを、なければキーボードを使う。`--keyboard` を付けると、必ずキーボードを使う。

```bash
docker compose exec dev ros-env ros2 run tb3_operation joy.py
```

| Joypad | キーボード | 動き |
|---|---|---|
| LB（L1）を押しながら左スティック | `u` `i` `o` / `j` `l` / `m` `,` `.` を押し続ける | 最大0.15m/s |
| RB（R1）を押しながら左スティック | Shiftと一緒に押し続ける | 最大0.26m/s（Burgerは0.22m/s） |
| ボタンを離す | キーを離す。ほかのキーを押すと、すぐに止まる | 止まる |

- `nav2_teleop_launch.py` では、自律走行の途中でも割り込める。手を離すと、自律走行に戻る。操作している間も `navigate.py` の制限時間（1か所90秒）は進み、過ぎるとその目的地は `TIMEOUT` になる。
- **手動のときは、障害物の手前で止まらない。** Nav2の衝突防止は、自律走行だけに効く。
- 操作の途中で `joy.py` が強制終了したり、信号が途切れたりしても、0.5秒ほどで止まる。自律走行の途中なら、自律走行に戻る。
- ロボットを別に起動してNav2なしで動かす構成（`platform:=none`）では、`joy_launch.py` だけを起動する。操作は同じである。指令には、標準でPCの時刻が付く。シミュレーションの時刻にそろえるときは、`joy_launch.py` に `use_sim_time:=True`、`joy.py` に `--use-sim-time` を付ける。

```bash
docker compose exec dev ros-env ros2 launch tb3_operation joy_launch.py
```

速度は `ros_ws/src/environment/body_model/tb3/<車体>/config/teleop.yaml`、ボタンの番号は `src/tb3_operation/config/teleop.yaml` にある。変えたら、起動し直す。

## ソースを変える

`ros_ws/src/` のファイルを、PCのエディタで直接編集できる。次のコマンドは、`docker compose exec dev bash` で入ったコンテナの中で実行する。

```bash
colcon build --packages-select nav2_controller            # 変えたパッケージだけをビルドする
colcon build --packages-above nav2_util                   # それを使うものもビルドする
```

- このリポジトリの `src/` にあるパッケージも、コンテナの中では `/ws/src/bringup/tb3_operation/`、`/ws/src/simulation/tb3_gazebo/`、`/ws/src/simulation/gazebo_turning_2dlidar_system/` にあり、同じようにビルドできる。PCでは `ros_ws` の側は空に見えるので、このリポジトリの側を編集する。
- Python、起動ファイル、設定（YAML）の変更は、ビルドし直さなくても反映される。ファイルを加えたときは、ビルドし直す。
- ヘッダーやメッセージの定義を変えたときは、2つ目の方法を使う。
- ビルドの後、シミュレーションを起動し直す。

**テスト**：普段のビルドでは、時間を減らすためにテストを作らない。テストするパッケージだけ、次のようにする。

```bash
colcon build --packages-select nav2_util --cmake-args -DBUILD_TESTING=ON
colcon test --packages-select nav2_util
colcon test-result --test-result-base build/nav2_util --verbose    # 失敗の詳細
```

**デバッグ**：デバッグ情報を付けてビルドしているので、`gdb` でソースの行を見られる。最適化を止めて変数をすべて見たいときは、そのパッケージだけをビルドし直す。`slam_toolbox` は種類を `Release` に固定しているので、2つ目の指定を使う。

```bash
colcon build --packages-select nav2_amcl --cmake-args -DCMAKE_BUILD_TYPE=Debug
colcon build --packages-select slam_toolbox --cmake-args "-DCMAKE_CXX_FLAGS_RELEASE=-O0 -g"
```

元に戻すときは、`colcon build --packages-select <パッケージ> --cmake-clean-cache` を実行する。

**変更を残す**：`ros_ws` はGitで管理しない。変更を残すときは、元のリポジトリをGitHubでフォークしてブランチにpushし、`ws.repos` の `url` と `version` をそれに変える。`ros_ws/src/environment/` は自分たちのリポジトリなので、フォークせず、その中で `git switch main` を実行してから編集し、コミットしてpushする。新しいタグを付けたら、`ws.repos` の `version` をそれに変える。`slam_toolbox` には、`setup.sh` が `patches/slam_toolbox.patch` を当てるので、はじめから変更が1つある。フォークするときは、それもコミットに含める。

## 実機で動かす

**実機では、まだ確かめていない。** 本物のドライバを、シリアル通信をまねるプログラムにつないで、PCの上で確かめた。arm64は、`robot-driver` だけを、PCのエミュレーションで確かめた。最初は、車輪を浮かせて試す。

対象は、LiDARがLDS-03のTurtleBot3と、64ビットのOS（arm64）とDockerの入ったロボットのコンピュータである。PCとロボットを、同じネットワークにつなぐ。**ロボットの中では、ソースをビルドしない。** PCでビルドし、結果をコピーする。

どこでNav2を動かすかで、使うプロファイルが変わる。

| Nav2を動かす場所 | ロボットの `PROFILE` | PCの `PROFILE` |
|---|---|---|
| PC | `robot-driver` | `robot-pc-debug` か `robot-pc-release` |
| ロボット | `robot-onboard-debug` か `robot-onboard-release` | 表示と操作だけに使うなら、どれでもよい。`core` など |

### 1. ロボットのためにビルドする（PC）

ロボットのCPUはPCと違うので、PCでarm64のプログラムを動かす設定（エミュレーション）を、先に入れる。PC全体の設定が変わり、PCを再起動すると元に戻る。

```bash
docker run --privileged --rm tonistiigi/binfmt --install arm64
docker run --rm --platform linux/arm64 alpine uname -m        # aarch64 と出れば使える
```

この環境をIncusのコンテナの中で動かしている場合は、登録がすぐに消えて、2行目が `exec format error` になる。先に次を実行し、登録を保つコンテナを動かしておく。その後、上の2行を実行する。設定が変わるのは、そのIncusのコンテナの中だけである。

```bash
docker run -d --name binfmt --privileged alpine \
  sh -c 'mount -t binfmt_misc binfmt /proc/sys/fs/binfmt_misc; exec sleep infinity'
```

使い終わったら、`docker rm -f binfmt` で元に戻す。

その後、ロボットの `PROFILE` を指定して、ビルド用のイメージを作り、ビルドする。次は `robot-driver` の例である。

```bash
PROFILE=robot-driver docker compose -f compose.robot.yaml build build
PROFILE=robot-driver docker compose -f compose.robot.yaml run --rm build
```

エミュレーションでのビルドは、6〜10倍の時間がかかる。`robot-driver` は、イメージが約2分、ソースが約4分だった。`robot-onboard-*` はNav2全体をビルドするので、1〜2時間かかる見込みである（試していない）。

### 2. ロボットを用意する（ロボット）

はじめの1回だけ、このリポジトリを取得し、その中に次の内容の `.env` を作る。

```bash
COMPOSE_FILE=compose.robot.yaml
PROFILE=robot-driver                  # または robot-onboard-debug、robot-onboard-release
HOST_UID=1000                         # id -u の結果
HOST_GID=1000                         # id -g の結果
OPENCR_DEVICE=/dev/ttyACM0            # 車輪とIMUの基板
LIDAR_DEVICE=/dev/ttyUSB0             # LiDAR
```

実行用のイメージを作る。aptのパッケージを入れるだけで、Nav2などのビルドはしない。コンパイラは入らず、大きさは `robot-driver` が約1.5GB、`robot-onboard-*` が約2GBである。

```bash
docker compose build robot
```

### 3. ビルドの結果をコピーして、起動する

ビルドするたびに、PCでこのリポジトリのフォルダから、次を実行する。`<ロボット>` は `ユーザー名@アドレス` である。送る量は、`robot-onboard-debug` が約2GBで、そのほかは約230MB以下である（2回目からは、変わった分だけ）。リポジトリを `~/work/` に置いた例なので、`ros_ws` がその隣になるように、コピー先を変える。

```bash
rsync -a --delete --mkpath ../ros_ws/out/robot-driver/install/ <ロボット>:work/ros_ws/out/robot-driver/install/
```

ロボットで、コンテナを起動する。コピーし直したときは、`--force-recreate` も付ける。

```bash
docker compose up -d robot
```

### 4. 走らせる

**Nav2をPCで動かすとき**：ロボットで、ドライバを起動する。起動して5秒ほどは、IMUを調整しているので、ロボットを動かさない。

```bash
docker compose exec robot ros-env ros2 launch tb3_robot robot_launch.py body_model:=tb3_burger sensor_model:=tb3_burger_kit
```

PCの `.env` に次を加える。

```bash
COMPOSE_FILE=<今の値>:compose.remote.yaml
ROBOT_ADDRESS=<ロボットのアドレス>
PROFILE=robot-pc-debug
```

PCで、コンテナを起動してビルドし、Nav2を起動する。車体とセンサーは、ロボットと同じものを指定する。目的地は、RVizの `Nav2 Goal` で指定する。

```bash
docker compose build                               # イメージが、この機能より古いときだけ
docker compose up -d
docker compose exec dev ros-env colcon build
docker compose exec dev ros-env ros2 launch tb3_operation nav2_launch.py \
  platform:=remote body_model:=tb3_burger sensor_model:=tb3_burger_kit slam:=True
```

**Nav2もロボットで動かすとき**：ロボットで、Nav2とドライバをまとめて起動する。

```bash
docker compose exec robot ros-env ros2 launch tb3_operation nav2_launch.py \
  platform:=real body_model:=tb3_burger sensor_model:=tb3_burger_kit slam:=True use_rviz:=False
```

PCは、`PROFILE` のほかは上と同じ `.env` にして、表示だけをする。

```bash
docker compose exec dev ros-env bash -c \
  'rviz2 -d $(ros2 pkg prefix --share nav2_bringup)/rviz/nav2_default_view.rviz'
```

ロボットにはRVizが入っていないので、ロボットでの起動には、いつも `use_rviz:=False` を付ける。OpenCVも入れていないので、目的地で写真を撮るNav2のプラグイン（`PhotoAtWaypoint`）は使えない。

どちらの場合も、PCから手動で割り込める。[手動で操作する](#手動で操作する) の `joy.py` を実行する。指令を切り替えるノードは、いつもロボットの中で動いているので、`nav2_teleop_launch.py` は要らない。

- 地図を作ってから走るときは、自分の部屋をワールドとして加え、`slam:=True` の代わりに `world_model:=<名前>` を付ける。手順は [model-definition-turtlebot3-nav2](https://github.com/sisinn/model-definition-turtlebot3-nav2) の `add-model.md` にある。
- **指令が途切れると、ロボットは約0.5秒で止まる。** 通信が戻ると、Nav2は目的地へ向かって、また走り出す。走らせたくないときは、先にNav2を止める。
- **ロボットは、ポート7447で指令を受ける。認証も暗号化もない。** 同じネットワークの誰でもロボットを動かせるので、信用できるネットワークだけで使う。受けるアドレスは、ロボットの `.env` の `ROBOT_LISTEN=<アドレス>` で絞れる。
- PCとロボットの時刻を、NTPで合わせておく。ずれていると、Nav2がセンサーの情報を捨てる。
- `ROS_DOMAIN_ID` は、PCとロボットで同じ値にする。
- **Waffleの実機では、先に速度の上限を下げる。** `tb3_waffle` の `config/nav2.yaml` は、シミュレーション用の0.5m/sになっている。実機の上限は0.26m/sである。`vx_max`、`vx_min`、`max_velocity`、`min_velocity` を変える。
- シミュレーションに戻るときは、PCの `.env` から、加えた3行の変更を外す。

## 内部ネットワークへの接続を止める

`.env` の `COMPOSE_FILE` に `compose.restricted.yaml` を加えると、コンテナからPCと内部ネットワークに接続できなくなる。
インターネットには接続できる。**この設定だけでは止まらない。** `ros2-devenv` にあるファイアウォールも、コンテナを起動する前に有効にする。nftablesを使うLinuxと、`sudo` の権限が要る。

```bash
docker compose down                                  # 動いていれば、先に止める
../ros2-devenv/firewall/ros2-firewall.sh on
docker compose up -d
```

止まっていることを確かめる。`<PCのアドレス>` は `ip addr` で調べる。`blocked` と出れば止まっている。PCでSSHのサーバが動いていないと、止まっていなくても `blocked` になるので、そのときは、動いているほかのサービスのポート番号を `22` の代わりに使う。

```bash
docker compose exec dev bash -c 'timeout 5 bash -c "</dev/tcp/<PCのアドレス>/22" 2>/dev/null && echo REACHED || echo blocked'
```

終わるときは、`docker compose down` の後に `../ros2-devenv/firewall/ros2-firewall.sh off` を実行する。PCを再起動したときも解除される。

信用しきれないコードを動かすときは、`COMPOSE_FILE` から `compose.gui.yaml` も外す。画面に接続できるプログラムは、PCのほかのウィンドウを操作できるためである。

## ファイル

| ファイル | 役割 |
|---|---|
| `ws.repos` | ソースからビルドするリポジトリの一覧と、置き場所 |
| `setup.sh` | `ros_ws` とプロファイルごとの出力先を作り、`ws.repos` のリポジトリを取得して、`patches/` を当てる。すでにあるリポジトリは変えず、版が `ws.repos` と違えば警告する |
| `patches/slam_toolbox.patch` | `slam_toolbox` に、RVizのパネルをビルドしない設定（`BUILD_RVIZ_PLUGIN`）を加える。標準の動きは変わらない |
| `Dockerfile` | 共通イメージに、ビルドと実行に必要なパッケージを加える |
| `colcon/<プロファイル>.yaml` | `colcon` の標準の設定。`PROFILE` で選んだものが使われる |
| `add-model.md` | ワールド、車体、センサーを加える手順 |
| `src/tb3_operation/` | 走行と操作のためのROSパッケージ。ノードとtopicの図は [中のREADME](src/tb3_operation/README.md) にある。シミュレータには依存しない。次の12行はその中のファイル |
| `launch/nav2_launch.py` | シミュレーションとNav2をまとめて起動する |
| `launch/deskew_launch.py` | LiDARの点群の歪みを補正する。Gazeboと実機で共通 |
| `launch/loopback_launch.py` | 簡易シミュレータを起動する |
| `scripts/start_pose.py` | 簡易シミュレータに、ロボットの開始位置を伝える |
| `config/nav2.yaml` | Nav2の標準の設定から、どのロボットにも共通で変える値 |
| `scripts/navigate.py` | 目的地を回り、結果を判定する |
| `launch/joy_launch.py`、`config/teleop.yaml` | `/joy` をロボットの速度に変えるノードの起動と、その設定。Nav2は要らない |
| `launch/manual_launch.py`、`config/manual.rviz` | Nav2なしのシミュレーションと `joy_launch.py` をまとめて起動する。RVizの表示の設定 |
| `launch/nav2_teleop_launch.py` | Nav2のシミュレーションと `joy_launch.py` をまとめて起動する |
| `config/camera.rviz` | `use_camera:=True` のときに、RVizの表示に加えるもの |
| `scripts/joy.py` | Joypadかキーボードの操作を `/joy` に送る |
| `scripts/stop.py` | 速度0を送り続ける。ほかの指令が途切れたときに、ロボットを止めるため |
| `src/tb3_gazebo/` | 指定したワールド、車体、センサーでGazeboを起動し、オドメトリを計算する。`tb3_operation` の起動ファイルが使う。[中のREADME](src/tb3_gazebo/README.md) |
| `src/gazebo_turning_2dlidar_system/` | 回りながら測るLiDARを再現する、Gazeboのプラグイン。仕組みと設定は [中のREADME](src/gazebo_turning_2dlidar_system/README.md) にある |
| `src/tb3_robot/` | 実機のドライバと、それと一緒に動かすものを起動する。[中のREADME](src/tb3_robot/README.md) |
| `compose.robot.yaml`、`Dockerfile.robot` | 実機の中で使うコンテナ（`robot`）と、そのためにPCでビルドするコンテナ（`build`）。イメージは別々である。単独で使い、`ros2-devenv` は要らない |
| `compose.remote.yaml` | PCのコンテナを、実機につなぐ |
| `compose.joy.yaml` | Joypadをコンテナに渡す |
| そのほかの `compose*.yaml` | 画面やGPUの設定を `ros2-devenv` から読み込む |

目的地を変えるときは、`ros_ws/src/environment/world_model/<ワールド>/world.yaml` の `goals` を直し、実行し直す。

## この構成にした理由

- **シミュレーションのために、ほかから取得してソースからビルドするのは、3つのリポジトリだけ**：直したくなるNav2、SLAM、ロボットのモデルに絞り、ROS 2本体とGazeboはaptのものを使う。共通のイメージをそのまま使え、ビルドも短い。
- **Nav2とSLAMは、aptでは入れない**：ビルドに失敗したときに、気付かずapt版で動くのを防ぐ。
- **シミュレータに依存するパッケージを分ける**：シミュレータのない環境でも、同じ起動ファイルでNav2を動かせる。
- **ビルドの結果を、プロファイルごとに分ける**：設定の違う結果が混ざらず、切り替えるたびに全体をビルドし直さずに済む。
- **PCとロボットはZenohでつなぐ**：標準のDDSは、コンテナのネットワークの外にある相手を自動で見つけられない。Zenohは、ポートを1つ開くだけでつながる。
- **実機の車輪のドライバ（`turtlebot3_node`）も、ソースからビルドする**：aptの2.4.0は、ライブラリが1つ足りず、起動しない。
- **手動とNav2の指令は、`twist_mux` を通す**：2つの指令が混ざらない。どちらも途切れたら、速度0を送って止める。
- **車体とセンサーを分け、取り付け位置はセンサー側に置く**：実機で校正した値を、1つのファイルで管理できる。
- **ワールド、車体、センサーの定義は、別のリポジトリに置く**：この環境とは別に版を管理でき、ほかの環境からも使える。

## 分かっている問題

- `depot` をSLAMで走ると、経路の計画が `Failed to create a plan from potential` というエラーを繰り返し、目的地に着けないことがある（Burgerで42回のうち12回）。遠くの地図は、LiDARの光線がまばらで、空いた場所と未知の場所が細かく混ざる。Nav2の経路計画（NavFn）は、そこで経路を引けなくなることがある。設定を `use_astar: true` にしても直らない。もう一度走らせる。
- SLAMでは、50cmほどの狭い隙間を通る経路と遠回りの経路が入れ替わり、数秒迷うことがある。地図の誤差で、通れるかどうかの判定が変わるためである。
- PCのCPUに余裕がないと、センサーや位置の情報が遅れて、目的地が `FAILED` になることがある。ログには `Unable to transform goal pose into costmap frame` か `Failed to transform end pose to global frame` と出る。ほかの重い処理を止めてから、もう一度走らせる。
- 起動の直後に、ノードの間の応答が失われることがある。`navigate.py` は、時間切れを設けて自動で送り直す。`did not become active` か `AMCL did not accept the initial pose` と表示して終わったときは、シミュレーションを起動し直す。
- シミュレーションのIMUの向きには誤差がない。実機では時間とともにずれるので、オドメトリの精度は実機のほうが低い。
- LiDARの歪みの補正は、実機では確かめていない。次のことが分かっている。
  - オドメトリを信じて直すので、車輪が滑ると、その分は直らない。動いている人や物の歪みも直らない。
  - 左に速く旋回している間は、正面の少し右に、最大で約11度の測れない範囲ができる。LiDARが1周する間に、車体が回るためである。
  - シミュレーションのLDS-03は、公式の仕様とドライバのソースに合わせたものである。形は、寸法だけを合わせた箱と円筒で、高さの内訳と回転軸の位置は推定である。
- `/cmd_vel` には、Nav2のドッキングと追従のノードも直接つながっている。この2つの機能を使うと、指令が `twist_mux` を通らない。使わなければ、何も送られない。
- 実機、arm64で動かすNav2、Joypadの実物、人や物が動く環境では、確かめていない。

## ライセンス

[Apache License 2.0](LICENSE)

対象は、このリポジトリのファイルである。取得するNav2やTurtleBot3のモデル、イメージに入るソフトウェアには、それぞれのライセンスが適用される。
