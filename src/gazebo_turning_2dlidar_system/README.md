# gazebo_turning_2dlidar_system

回りながら1点ずつ測るLiDARを再現する、Gazeboのプラグイン

実機のLiDARは、1周する間に車体が動くので、走ると点群が歪む。Gazeboの標準のLiDAR（`gpu_lidar`、`cpu_lidar`）は、全周を同じ瞬間に測るので、この歪みが出ない。このプラグインは、歪んだ点群を、実機のドライバと同じ形式でROSに出す。シミュレーション専用で、実機では使わない。

歪みの補正は、別のパッケージ `ros2_deskew_laser_scan` が行う。補正まで含めた流れは、[tb3_operationのREADME](../tb3_operation/README.md) にある。

## 仕組み

```mermaid
flowchart LR
    plugin["gazebo_turning_2dlidar_system"] -->|"1. 今のステップで測る方向"| physics["Gazeboの物理エンジン"]
    physics -->|"2. 当たった距離"| plugin
    plugin -->|"3. 1周分がそろったら出す"| topic(["/scan_raw<br>sensor_msgs/LaserScan"])
```

- シミュレーションの1ステップ（3ミリ秒）ごとに、その間にLiDARが向く方向だけを測る。LDS-03（1周0.1秒、400点）では、約12本になる。
- 距離は、物理エンジンの光線で求める。公式のプラグイン `CpuLidar` と同じ仕組みである。**当たり判定（`<collision>`）のある物だけが見える。** 見た目（`<visual>`）だけの物は見えない。
- ROSに直接出し、`ros_gz_bridge` は通らない。Gazeboの `LaserScan` には1点ごとの時間の欄がなく、`ros_gz_bridge` を通すと `time_increment` が0になる。それでは、歪みを補正できない。
- Gazeboのtopicには出さないので、Gazeboの画面に光線は表示できない。RVizで見る。
- 測れなかった方向は `NaN` にする。

## 計算はCPUだけで行う

距離の計算は、CPUだけで行う。GPUで計算する実装や、切り替える設定はない。GPUのないPCでも、計算方法は変わらない。GPUを使うのは、カメラの画像と、GazeboやRVizの画面の描画である。

Gazebo標準の `gpu_lidar` とは、次の点が違う。

| | このプラグイン | `gpu_lidar` |
|---|---|---|
| 計算 | 物理エンジンの光線（CPU） | 描画の仕組み（GPU） |
| 見える物 | 当たり判定（`<collision>`）のある物 | 見た目（`<visual>`）のある物 |
| 測る時刻 | 回転に合わせて、1ステップ分ずつ | 全周を同じ瞬間に |
| 距離の誤差の中央値（`depot` の3か所で測定） | 0.000 m | 0.010〜0.014 m |

CPUだけにした理由は、次の2つである。

- **回転の再現**：`gpu_lidar` の方式で1ステップ分ずつ測るには、3ミリ秒ごと（1秒に約333回）に描画することになる。
- **軽さ**：1ステップに約12本で済む。毎ステップ400本に増やしても、実時間の速さで動いた。

GPUでの計算を検討するのは、3DのLiDARのように光線が桁違いに増えるときや、当たり判定のない物も測りたいときである。

## 使い方

ロボットのモデルに、種類が `lidar` のセンサーと、このプラグインを書く。次は、URDFに書く例である。今は、`model-definition-turtlebot3-nav2` の `lds_03.urdf.xacro` が使っている。

```xml
<gazebo reference="base_scan">
  <sensor name="lidar" type="lidar">
    <update_rate>10</update_rate>
    <topic>/scan_raw</topic>
    <frame_id>base_scan</frame_id>
    <ray>
      <scan>
        <horizontal>
          <samples>400</samples>
          <min_angle>0</min_angle>
          <max_angle>6.267477</max_angle>
        </horizontal>
      </scan>
      <range><min>0.1</min><max>12.0</max></range>
    </ray>
  </sensor>
</gazebo>
<gazebo>
  <plugin filename="gazebo_turning_2dlidar_system" name="gazebo_turning_2dlidar_system::TurningLidar">
    <sensor>lidar</sensor>
    <reversed>true</reversed>
    <stamp_at_end>true</stamp_at_end>
    <noise_near>0.005</noise_near>
    <noise_far>0.01</noise_far>
  </plugin>
</gazebo>
```

センサーの側に書くもの：

| 要素 | 内容 |
|---|---|
| `update_rate` | 1秒に回る回数 |
| `topic` | 出力するROSのtopic |
| `frame_id` | 点群の基準になるリンク |
| `samples`、`min_angle`、`max_angle` | 1周の点の数と、最初と最後の点の角度 [rad]。全周を測るときは、最後の点が最初の点と重ならないようにする |
| `range` の `min`、`max` | 測れる距離 [m]。この外は `NaN` になる |

プラグインの側に書くもの：

| 要素 | 標準 | 内容 |
|---|---|---|
| `sensor` | `lidar` | 上のセンサーの名前 |
| `reversed` | `false` | 点を、測った順と逆に並べる |
| `stamp_at_end` | `false` | 1周の始まりではなく、終わりの時刻を付ける |
| `noise_near`、`noise_far` | 0 | 距離のノイズの標準偏差 [m]。1m未満と、1m以上 |

- `reversed` と `stamp_at_end` は、実機のドライバに合わせる。LDS-03のドライバ（`coin_d4_driver`）は、どちらも `true` に当たる。
- ワールドには、物理エンジンのプラグイン（`gz-sim-physics-system`）が要る。公式の `gz-sim-cpu-lidar-system` は、同じセンサーを取り合うので、一緒に使わない。
- 縦に1列だけを測る。3DのLiDARには対応していない。
- センサーの `<noise>` は使わない。

## ビルドとテスト

コンテナの中で実行する。

```bash
colcon build --packages-select gazebo_turning_2dlidar_system
```

初めてビルドしたときは、コンテナの `bash` に入り直す。入り直すまで、Gazeboがプラグインを見つけられない（次の節）。C++なので、ソースを変えたらビルドし直し、シミュレーションを起動し直す。

```bash
colcon build --packages-select gazebo_turning_2dlidar_system --cmake-args -DBUILD_TESTING=ON
colcon test --packages-select gazebo_turning_2dlidar_system
```

テストは、どの点をいつ測るかの計算（`turning_scan.cpp`）だけを確かめる。

## Gazeboがプラグインを見つける仕組み

`env-hooks/gazebo_turning_2dlidar_system.dsv.in` が、プラグインのある場所をGazeboに伝える。直接実行するものではない。中身は次の1行である。

```
prepend-non-duplicate;GZ_SIM_SYSTEM_PLUGIN_PATH;lib/@PROJECT_NAME@
```

| 部分 | 意味 |
|---|---|
| `prepend-non-duplicate` | 環境変数の先頭に加える。同じ値がすでにあれば加えない |
| `GZ_SIM_SYSTEM_PLUGIN_PATH` | Gazeboがプラグインを探すフォルダの一覧 |
| `lib/@PROJECT_NAME@` | 加えるフォルダ。パッケージのインストール先からの相対パス |

1. **ビルド**：`CMakeLists.txt` の `ament_environment_hooks()` が、`@PROJECT_NAME@` を `gazebo_turning_2dlidar_system` に置き換え、`.in` の取れた `.dsv` をインストールする。
2. **環境の読み込み**：`/ws/install/setup.bash` を読み込むと、`GZ_SIM_SYSTEM_PLUGIN_PATH` にフォルダが加わる。`ros-env` を付けたコマンドでは、毎回読み込まれる。
3. **Gazeboの起動**：モデルの `<plugin filename="gazebo_turning_2dlidar_system">` を見て、そのフォルダの `libgazebo_turning_2dlidar_system.so` を読み込む。

`.dsv` は、ROS 2のビルドの仕組みが使う、環境変数の設定の形式である。シェルごとに書き分けなくてよい。変えるのは、`.so` のインストール先を変えたときだけである。

`/scan_raw` が出ないときは、次で場所が加わっているかを確かめる。

```bash
echo $GZ_SIM_SYSTEM_PLUGIN_PATH     # /ws/install/gazebo_turning_2dlidar_system/lib/gazebo_turning_2dlidar_system が含まれる
```

## ファイル

| ファイル | 役割 |
|---|---|
| `src/turning_lidar.cpp` | プラグイン。設定を読み、物理エンジンに測らせ、ROSに出す |
| `src/turning_scan.cpp`、`include/` | どの点をいつ測るかの計算。GazeboもROSも使わない |
| `test/test_turning_scan.cpp` | 上の計算のテスト |
| `env-hooks/gazebo_turning_2dlidar_system.dsv.in` | プラグインのある場所をGazeboに伝える |
