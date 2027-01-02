# 04. ワールド、車体、センサーを入れ替える構成

シミュレーションのワールド、ロボットの車体、センサーを、フォルダごとに入れ替える構成と、その理由をまとめる。使い方は [README](../README.md)、対象を加える手順は [add-model.md](../add-model.md) にある。

- 時期：2027年1月
- 状態：段階4まで終え、シミュレーションで確認した（4章）。Burgerで `depot` をSLAMで走ると、まれに失敗する（5章）

---

## 1. 構成

車体とセンサーは機種ごと、ワールドは1つごとに、ROSパッケージを分ける。起動ファイルの引数で、対象のフォルダの名前を指定する。

置き場所は、独立したリポジトリ [model-definition-turtlebot3-nav2](https://github.com/sisinn/model-definition-turtlebot3-nav2) である。`ws.repos` に書いてあり、`setup.sh` がワークスペースの `src/environment/` に取得する。2027年1月までは、このリポジトリの `environment/` にあった。

```
ros_ws/src/environment/
  model_definition/     パッケージ model_definition。対象を探して読むPythonの部品
  body_model/
    tb3/                パッケージ tb3_body_model
      parts/            TurtleBot3の車体が共有する部品
      tb3_waffle/
      tb3_burger/
  sensor_model/
    tb3/                パッケージ tb3_sensor_model
      parts/            TurtleBot3のセンサー一式が共有する部品
      tb3_waffle_kit/
      tb3_burger_kit/
  world_model/
    tb3_sandbox/        パッケージ tb3_sandbox_world
    depot/              パッケージ depot_world
```

- 引数には、パッケージの名前を書かない。`tb3_operation` が、ビルドされたパッケージの中から、その名前のフォルダを探す。同じ名前が2つあると、エラーになる。
- フォルダを探す処理と `world.yaml` を読む処理は、ROSに依存しないパッケージ `model_definition` にある。箱庭側の [hakoniwa-turtlebot3-sim](https://github.com/sisinn/hakoniwa-turtlebot3-sim) と共有するためである。`tb3_operation/environment.py` は、ビルドされたパッケージの場所を渡して、これを呼ぶ。起動の引数や、必要なファイルの一覧など、この環境に固有のものだけを持つ。
- 探せるように、各パッケージの `CMakeLists.txt` で `ament_index_register_resource(body_model)` のように種類を登録する。
- TurtleBot3以外の機種は、`body_model/<機種>/` と `sensor_model/<機種>/` に、別のパッケージとして加える。`tb3/parts/` はTurtleBot3専用とし、ほかの機種からは使わない。

| 引数 | 対象（太字が標準） | 入れるもの |
|---|---|---|
| `world_model` | **`tb3_sandbox`**、`depot` | ワールド、地図、開始位置、目的地 |
| `body_model` | **`tb3_waffle`**、`tb3_burger` | 筐体、駆動、速度、Nav2に伝える大きさ。アームの制御もここに置く |
| `sensor_model` | **`tb3_waffle_kit`**、`tb3_burger_kit` | LiDAR、IMU、カメラの一式と、その取り付け位置 |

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
| | `config/drive.yaml` | 車輪の間隔と半径、速度と加速度の上限、オドメトリの頻度。URDFが読む |
| `sensor_model` | `urdf/sensors.urdf.xacro` | センサーの形と性能 |
| | `config/calibration.yaml` | 取り付け位置 |
| | `config/bridge.yaml` | `imu`、カメラの画像。LDS-03は、プラグインがROSに直接出すので書かない |
| | `config/imu.yaml` | IMUの頻度と誤差。URDFが読む |
| | `config/lidar.yaml` | なくてもよい。回りながら測るLiDARの性能（[06](06_lidar-deskew.md)） |
| | `config/nav2.yaml` | Nav2の設定のうち、センサーで決まる値 |

- **ワールドには、`Physics`、`UserCommands`、`Sensors`、`Imu` のプラグインが要る。** ないと、ロボットを置けなかったり、センサーの値が出なかったりする。画面に表示するには `SceneBroadcaster` も要る。
- 地図の原点がワールドの原点と違うときは、`world.yaml` の `map_origin` にワールドでの位置を書く。向きは同じでなければならない。`navigate.py` が使う。
- `depot` の建物（82MB）は、最初の起動のときにインターネットから取得する。コンテナの `home` に残るので、2回目からは要らない。
- **センサーの一式は、車体に合うものを選ぶ。** 取り付け位置は車体ごとに違うため、Burgerには `tb3_burger_kit` を使う。
- 2つのxacroは、`tb3_operation` の `urdf/robot.urdf.xacro` が1つのロボットにまとめる。車体は `base_link` を必ず持ち、センサーはその下に付く。Nav2の標準の設定では、`base_footprint` も要る。
- 形のファイルは、各フォルダの `meshes/` に置き、`package://${body_share}/meshes/…` か `package://${sensor_share}/meshes/…` と書く。フォルダをコピーしても、自分のファイルを指す。
- `tb3/parts/` は、対象ではなく、TurtleBot3の複数の対象が使う部品である。車輪、LiDAR、IMU、カメラのxacroと形のファイルがある。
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
| 車体とセンサーのパッケージは、機種ごとに1つ | 対象ごとに2つ | 同じ機種の対象は、フォルダを加えるだけで増やせる。部品も機種の中で共有できる |
| ワールドのパッケージは、1つごとに分ける | なし | 必要なワールドだけをビルドできる。依存するパッケージも、ワールドごとに違う |
| ワールドも同じ仕組みにする | なし | シミュレーションの場所も入れ替えるため |

`nav2_bringup` の `tb3_simulation_launch.py` は使わない。URDFとtopicの一覧が固定されていて、車体を入れ替えられないためである。自分の起動ファイルでは、ワールドのファイルを作り終えてからGazeboを起動する。

---

## 3. 進め方

| 段階 | 内容 | 状態 |
|---|---|---|
| 1 | フォルダと引数を作り、起動ファイルを共通にする。形は `nav2_minimal_tb3_sim` のものを参照する（段階2で置き換えた） | 済み |
| 2 | 車体とセンサーの形を分け、取り付け位置を校正ファイルにする | 済み |
| 3 | 別のワールド（`depot`）と車体（TurtleBot3 Burger）を加え、片方ずつ入れ替えて走らせる | 済み |
| 4 | 対象を加える手順書（[add-model.md](../add-model.md)）を作る | 済み |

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
| 車体の形のファイルを、`nav2_minimal_tb3_sim` から読んでいた | `tb3_body_model` と `tb3_sensor_model` に置いた。実機では、シミュレーションのパッケージが要らない |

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

### 段階3（2027年1月1日）

最終の設定で、画面なしで `navigate.py` を走らせた。目的地はどれも3か所である。

| ワールド | 車体 | センサー | 地図あり | SLAM | ずれ |
|---|---|---|---|---|---|
| `tb3_sandbox` | Waffle | Waffle用 | 1回中1回成功 | 1回中1回成功 | 0.09〜0.18m |
| **`depot`** | Waffle | Waffle用 | 1回中1回成功 | 4回中4回成功 | 0.03〜0.16m |
| `tb3_sandbox` | **Burger** | **Burger用** | 1回中1回成功 | 1回中1回成功 | 0.10〜0.23m |
| **`depot`** | **Burger** | **Burger用** | 1回中1回成功 | **6回中5回成功** | 0.10〜0.26m（失敗を除く） |
| `tb3_sandbox` | Waffle | **Burger用** | 1回中1回成功 | なし | 0.06〜0.20m |

- Waffleの形は、部品を `parts/` に分けた後も、Gazebo用に変換した結果が同じだった。
- Burgerの直進と旋回で、オドメトリと実際の位置の差は3mm、向きの差は0.001rad以内だった。
- `depot` の `map_origin` は、LiDARの値を地図に重ねて求めた。平均のずれは0.02mだった。
- 仮想の画面で、Burgerと `depot` が表示された。

**Burgerの設定で分かったこと**：はじめは、Nav2の2つの値をBurger用に小さくしたため、途中で進まなくなった。標準の値に戻すと、直った。

| 値 | 小さくしたとき | 標準 |
|---|---|---|
| `inflation_radius`（障害物から離れようとする範囲） | 0.5m：柱の間で止まった | 0.7m |
| FollowPathの `vx_std`（試す速度のばらつき） | 0.1：目的地の手前で止まった | 0.2 |

### パッケージの分け直し（2027年1月1日）

段階3の後に、パッケージを機種とワールドごとに分けた。Waffleの形は、分ける前と同じだった。`tb3_sandbox` のWaffleと `depot` のBurgerは、地図ありで3か所すべてに到着した（1回ずつ）。ワールドを1つだけビルドできることと、同じ名前が2つあるとエラーになることも確かめた。

### 段階4（2027年1月1日）

[add-model.md](../add-model.md) の手順どおりに、新しい対象を作って確かめた。作ったものは、リポジトリには入れていない。

| 手順 | 結果 |
|---|---|
| 2章：部屋 `my_room` を作り、SLAMで地図を作って、地図ありで走る | SLAMと地図ありで、3か所すべてに到着。ずれ0.03〜0.19m |
| 3章：Burgerの車輪の間隔を0.2mにした車体 | 直進と旋回のオドメトリが、実際の位置と3mm以内で一致した |
| 4章：センサー一式の向きを変えた校正 | 起動でき、LiDARの値が変わった |
| 5章：機種 `mybot` のパッケージ（中身はBurgerと同じ） | 3か所すべてに到着。ずれ0.13〜0.20m |
| 7章：地図がない、校正ファイルにリンクがない | 手順書に書いたエラーが出た |

画面を使う確認の項目（6章の2）、新しい種類のセンサー、左右の車輪の差で曲がらない車体、アームは、試していない。

### 共通パッケージ `model_definition` への置き換え（2027年1月2日）

定義を `0.0.6` から `0.0.7` に上げ、`ros_ws` の複製で確かめた。画面はなし、ワールドは `tb3_sandbox` である。

| 項目 | 結果 |
|---|---|
| BurgerとWaffleのURDF（`use_camera` の有無で計4通り）を、`0.0.6` のものと比べる | 数値はすべて同じ。違いは `1` と `1.0` のような書き方と、コメントだけ |
| Nav2に渡す設定（2つのワールド、2つの車体、地図ありとSLAMの計8通り）を、変更前のコードのものと比べる | すべて一致 |
| ない名前を指定する、`drive.yaml` か `imu.yaml` を消す | 使える名前か、足りないファイルの名前を示すエラーになった |
| `gazebo`、Waffle、地図ありとSLAM（各1回） | 3か所すべてに到着。ずれは地図あり0.09〜0.19m、SLAM 0.10〜0.19m |
| `gazebo`、Burger、地図あり | 5回のうち3回は、3か所すべてに到着。ずれ0.06〜0.23m。2回は起動の段階で失敗した（下） |
| `core` を何もない状態からビルドし、`platform:=loopback` で走る | 53パッケージ、9分51秒。3か所すべてに到着 |
| `robot-driver`（amd64）をビルドし、実行用のイメージで読み込む | 9パッケージ、30秒。`model_definition` と `tb3_operation.environment` を読み込め、URDFから求めた車輪の寸法も正しい |

- **Burgerの失敗した2回は、`core` をビルドしながら、2つを同時に起動したときのものである。** Nav2は起動していたが、`navigate.py` が `did not become active` と表示して終わった。READMEの「分かっている問題」にある、応答が失われる症状とみられる。ビルドの後に、CPUを分けて走らせ直した2回では起きなかった。
- 到着したBurgerの3回のうち1回は、途中で `Failed to make progress` を4回繰り返し、自分で回復した。3か所目に63秒かかった（ほかは21秒）。このときも `core` をビルドしていた。変更前のコードでも1回走らせ、ずれ0.11〜0.20mで到着した。回数が少なく、起きやすさの差は分からない。

**`0.0.8` への更新（2027年1月2日）**：車輪の高さが、`drive.yaml` の半径から計算されるようになった。同じように複製で確かめ、BurgerとWaffleのURDFは、`0.0.7` と数値が同じだった。Waffleの地図ありとSLAM、Burgerの地図あり、`gazebo` のプロファイルでの `platform:=loopback` を1回ずつ走らせ、どれも3か所すべてに到着した（Gazeboでのずれ0.07〜0.23m）。

---

## 5. 残っている問題

**Burgerで `depot` をSLAMで走ると、6回のうち1回、2つ目の目的地に向かわずに失敗した。** 同じ条件のほかの記録では、経路を計画する `planner_server` が `Failed to create a plan from potential when a legal potential was found` を繰り返していた。失敗した回の記録は残っていないが、同じ原因と考えられる。多くは自分で回復する。Waffleでも1件出たが、走行には影響しなかった。Nav2の側の問題とみられ、原因は調べていない。

手動での割り込み、Joypadの実物、実機での校正は、確認していない。
