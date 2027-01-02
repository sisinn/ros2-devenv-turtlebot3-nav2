# 07. ビルドと実行の切り替え（プロファイル）

シミュレータなし、異なるシミュレータ、実機のデバッグとリリースを切り替えるための構成と、進み具合をまとめる。使い方は [README](../README.md) にある。

- 時期：2027年1月
- 状態：手順1から3を実装した。実機のプロファイルは、実機では確かめていない。arm64は、`robot-driver` だけをエミュレーションで確かめた。箱庭のプロファイルは、まだない（5節）

---

## 1. 決めたこと

| 決めたこと | 理由 |
|---|---|
| `PROFILE` の1つの値で、ビルドするもの、最適化、出力先をまとめて選ぶ | 別々に選ぶと、合わない組み合わせができる |
| 出力先は `ros_ws/out/<プロファイル>/`。コンテナの中では、どれも `/ws/build`、`/ws/install`、`/ws/log` に見せる | コマンドと `ros-env` を変えずに済む。CMakeが記録するパスも同じなので、以前の結果をビルドし直さずに移せる |
| コンテナは、プロファイルで分けずに1つにする | シミュレーションと実機を同時に動かして、指令が混ざるのを防ぐ |
| `colcon/` は、イメージに入れずにマウントする | 設定を変えても、イメージを作り直さなくてよい |
| シミュレータは、`base-paths` で探すフォルダから外す | `packages-skip` で外すと、`package.xml` に名前のある `nav2_bringup` のビルドがエラーになる。見つからないパッケージなら、無視される |
| `use_sim_time` の標準は `False`。シミュレータを起動するときだけ、自動で `True` にする | 実機で、来ない `/clock` を待ち続けるのを防ぐ |

---

## 2. パッケージ

```mermaid
flowchart LR
    gazebo["tb3_gazebo"] -->|依存| operation["tb3_operation"]
    robot["tb3_robot"] -->|依存| operation
    hakoniwa["tb3_hakoniwa（予定）"] -.->|依存| operation
    operation -->|依存| nav2["Nav2、SLAM"]
    operation -. "platform で指定されたときだけ、名前で探す" .-> gazebo
    operation -. "同じ" .-> robot
```

`tb3_operation` は、シミュレータの名前を `package.xml` に書かない。`platform` で選べるものは、`tb3_operation/platforms.py` の表にある。

**Gazeboと実機で共通の処理は、`tb3_operation` に置く。** LiDARの歪みの補正（`deskew_launch.py`）がその例で、`tb3_gazebo` も `tb3_robot` も、これを起動する。Nav2の起動ファイルからは起動しない。Nav2をPCで動かすとき、補正はロボットの中で動かすためである。

---

## 3. 実機のプロファイル

Nav2をPCで動かす場合と、ロボットで動かす場合の両方を、プロファイルで切り替える。

| `PROFILE` | Nav2を動かす場所 | 最適化 | `platform` |
|---|---|---|---|
| `robot-pc-debug` | PC（x86_64） | `-O2 -g`、`assert` は有効 | `remote` |
| `robot-pc-release` | PC（x86_64） | `-O3 -DNDEBUG`、デバッグ情報なし | `remote` |
| `robot-onboard-debug` | ロボット（arm64） | `-O2 -g`、`assert` は有効 | `real` |
| `robot-onboard-release` | ロボット（arm64） | `-O3 -DNDEBUG`、デバッグ情報なし | `real` |
| `robot-driver` | `robot-pc-*` のときに、ロボット側で使う。Nav2は含まない | `-O3 -DNDEBUG` | `tb3_robot` を直接起動する |

| 決めたこと | 理由 |
|---|---|
| ロボットの中では、ソースをビルドしない。PCでarm64用にビルドし、`install/` だけを運ぶ | ロボットでは、メモリと時間が足りない |
| ロボットで使うプロファイルは `symlink-install` を外す | リンクの先の `src/` と `build/` を運ばずに済む |
| 無線は `rmw_zenoh_cpp` を使う。PCとロボットのそれぞれでルーターを動かし、PCからロボットの7447番につなぐ | 同じLANの中でも、DDSの自動発見（マルチキャスト）は、コンテナのネットワークの外に届かない。`ros2-devenv` は `network_mode: host` を使わない方針である |
| `platform` を、`none` と `remote` に分ける | `remote` では、Nav2の指令を `/cmd_vel` ではなく `/cmd_vel_auto` に送る。ロボットの中の `twist_mux` と `stop.py` を必ず通すためである |
| `compose.robot.yaml` と `Dockerfile.robot` は、`ros2-devenv` を使わない | 共通イメージにはGazeboが入っている。ロボットに置くものも減る |
| `turtlebot3_node` は、ソースの `2.4.1` をビルドする | aptの `2.4.0` は、`libturtlebot3_node_lib.so` がパッケージに入っておらず、起動しない |
| ロボット用のイメージは、ビルド用（`<PROFILE>-build`）と実行用（`<PROFILE>`）に分ける | ロボットではビルドしないので、コンパイラは要らない。実行用は `ros:lyrical-ros-core` から作る |
| 実行用のイメージに `cv_bridge` を入れない | OpenCVが約1.4GBある。使うのは、標準では使わないプラグイン `PhotoAtWaypoint` だけ |
| `robot-onboard-*` は、RVizに関わるものをビルドしない | 表示はPCで行う。イメージも、ビルドするものも小さくなる |
| 車輪の間隔と半径は、URDFから読む | 同じ値を2か所に書かない。URDFの値は、車体の `config/drive.yaml` から来る |

- デバッグ用でも `-O0` にしないのは、制御の周期に間に合わないおそれがあるためである。

**RVizに関わるものの外し方**

| 対象 | 方法 |
|---|---|
| `nav2_rviz_plugins` | ビルド用のコンテナで、そのフォルダに空の `tmpfs` を重ねて、`colcon` から見えなくする。`packages-skip` では、依存先として名前のある `navigation2` が止まる |
| `slam_toolbox` のRVizのパネル | 本体と同じパッケージで、外す設定がない。`patches/slam_toolbox.patch` で `BUILD_RVIZ_PLUGIN` を加え、`robot-onboard-*` だけで `OFF` にする |
| イメージの中のRVizとQt | `Dockerfile.robot` に書かない |

- パッチは `setup.sh` が当てる。`slam_toolbox` の版を変えて合わなくなったら、そこでエラーになる。
- 実機用の `Dockerfile` を別に持つので、PC用のプロファイルは変わらない。

**IMUの扱い**

IMUは、ロボットの基板（OpenCR）に載っている。どの実機のプロファイルでも、ロボット側の `turtlebot3_node` が `/imu` を出す。

- `turtlebot3_node` は、標準の設定（`use_imu: true`）で、向きをIMUから、進んだ距離を車輪から求めて `/odom` を作る。`/joint_states` と `/imu` の時刻をそろえて計算するので、この計算はロボットの中で済ませ、PCには `/odom` を送る。
- Gazeboの `/odom` も、`tb3_gazebo` の `imu_odometry_node` で同じ計算をする。ただし、GazeboのIMUの向きは真の値で、実機のようなずれはない（[05](05_gazebo-to-ros.md) の4章）。
- 座標系の名前は、どちらも `imu_link` である。取り付け位置は `sensor_model` の `calibration.yaml` を使う。TFの親が2つにならないように、`turtlebot3_bringup` の `robot_state_publisher` は起動しない。
- 実機で、`/imu` の頻度と `imu_link` のTF、その場で旋回したときの `/odom` の向きを、実機で確かめる。

`turtlebot3_node` の動きは、ROBOTISのソース `2.4.1` を読んで確かめた。

**実機がないと確かめられないこと**

- [ ] ロボットのコンピュータでの実行（CPU、メモリ、Nav2の制御の周期）
- [ ] 本物のOpenCRとLDS-03との接続。デバイスの名前と権限
- [ ] LiDARの0度の向きと、`base_scan` の向きが合っているか。壁の前に置き、RVizで見る
- [ ] `/odom` の向きと距離。1m進めて、1周回して測る
- [ ] 無線での遅れと、途切れの多さ。切れたときに止まるか
- [ ] `twist_mux` やドライバのプログラムが落ちたとき、OpenCRが自分で止まるか
- [ ] PCとロボットの時刻のずれ

**まだ決めていないこと**

- シミュレーションのIMUの向きに、実機のようなずれを加えるか。大きさを、先に実機で測る
- `tb3_waffle` の `nav2.yaml` の速度の上限（0.5m/s）を、実機の0.26m/sに下げるか。シミュレーションの速さも変わる

---

## 4. 確認した結果

`ros_ws` の複製と、別のComposeプロジェクトで試した。画面はなし（RVizだけは仮想の画面）、ワールドは `tb3_sandbox`、ロボットはWaffleである。

| 項目 | 結果 |
|---|---|
| 以前のビルドの結果を `out/gazebo/` に移して `colcon build` | 57パッケージが14秒で終わった。全体のビルドし直しは起きない |
| `core` を何もない状態からビルド | 52パッケージ、9分3秒。`build` 6.4GB、`install` 1.8GB。シミュレータのパッケージは入っていない |
| `gazebo`、地図あり（`nav2_launch.py`） | 3か所すべてに到着。ずれ0.07〜0.20m |
| `gazebo`、SLAM（`nav2_teleop_launch.py`） | 3か所すべてに到着。ずれ0.13〜0.19m |
| `core` のNav2（`platform:=none use_sim_time:=True`）で、別のコンテナのロボットを動かす | Nav2の報告では、3か所すべてに到着。最後の位置をGazeboに聞くと、ずれは0.14m |
| `manual_launch.py` | 手動の指令で進み、途切れると止まった |
| `use_sim_time` | Gazeboでは、答えたノードのうち、時刻を出す `clock_bridge` と起動ファイル自身のノードを除いて `True`。`platform:=none` では、答えたノードがすべて `False` |
| `core` で `platform` を指定しない | `platform "gazebo" is not built` と出て終わる |
| 同じコンテナの `PROFILE` を、`gazebo`、`core`、`gazebo` の順に切り替える | `/ws/install` の中身が替わった |

**`core` でも、ビルドの時間はあまり減らない。** 大部分がNav2だからである。利点は、シミュレータに依存しないことである。

**オドメトリの向きをIMUから求める変更**

`/odom`（IMUを使う）と `/odom_wheels`（車輪だけ）を、Gazeboでの実際の向きと比べた。

| 動き | 車輪だけ | IMUを使う |
|---|---|---|
| その場で旋回、円を描く | 0.01度未満 | 0.01度未満 |
| 左右に振りながら25秒進む | 1.28度 | 0.01度未満 |
| 柱に当たったまま、12秒進もうとする | **65.6度** | 0.01度未満 |

- **車輪が滑らなければ、結果は変わらない。** Gazeboの車輪は、障害物に当たらない限り、ほとんど滑らない。
- 左右に振る動きの1.28度は、途中で柱に触れたためかもしれない。Burgerで同じ動きを16秒したときは、0.01度未満だった。
- 柱に当たって空転した分の距離は、IMUを使っても直らない。位置のずれは、どちらも1.4mだった。
- 自律走行は、地図あり、SLAMとも、変更の前後で3か所すべてに到着した（Waffle、各1回。ずれは0.05〜0.20m）。Burgerも、変更後の地図ありで到着した（0.17〜0.23m）。回数が少なく、到着の精度の差は分からない。

**簡易シミュレータ（`loopback`）**

| 項目 | 結果 |
|---|---|
| `tb3_sandbox`、Waffle（`nav2_launch.py` と `nav2_teleop_launch.py`） | どちらも3か所すべてに到着。1か所7〜14秒で、Gazeboとほぼ同じ |
| `depot`、Burger | 3か所すべてに到着。1か所24〜35秒 |
| シミュレータのパッケージを見えなくした環境（`core` の代わり） | 3か所すべてに到着 |
| `manual_launch.py` | 手動の指令で0.5m進み、途切れると止まった |
| `/scan` | 400点、10Hz、0.1〜12m。`lidar.yaml` のとおり |
| `slam:=True` | 理由を表示して終わる |
| 共通にした `robot.py` を使うGazeboの走行 | 3か所すべてに到着。ずれ0.05〜0.19m |

- 走行は、それぞれ1回である。`core` でのビルドからの確認と、RVizの表示の確認はしていない。
- 位置の判定は、Nav2の報告だけにした。Nav2が使う位置そのものがシミュレータの位置なので、比べても誤りは見つからない。

**実機のプロファイル（代役での確認）**

本物の `turtlebot3_node` と `coin_d4_driver` を、OpenCRとLDS-03の通信をまねるプログラムに、疑似シリアルでつないだ。まねたロボットは、4m四方の何もない部屋を走る。arm64と書いたもののほかは、amd64である。

| 項目 | 結果 |
|---|---|
| `robot-driver` のビルド | 8パッケージ、38秒。`install` は7.3MB |
| `robot-onboard-release` のビルド（ほかのビルドと同時） | 53パッケージ、10分4秒（後で加えた `turtlebot3_node` を除く）。`install` は229MBで、リンクは0個 |
| `robot-pc-debug` のビルド（ほかのビルドと同時） | 52パッケージ、12分17秒 |
| topicの頻度 | `/odom`、`/imu`、`/joint_states` は20Hz、`/scan_raw` と `/scan` は10Hz |
| 歪みの補正。1.5rad/sで旋回中の、点群と壁のずれ（90周の平均） | 左は5.6cm → 0.8cm、右は8.0cm → 2.1cm。止まっているときは、どちらも1.4cm |
| `robot-driver` のarm64（エミュレーション）でのビルド | イメージ2分25秒、ソース4分。できたものはarm64用 |
| 同じく、ドライバの起動と走行 | topicの頻度、`/odom` の向き、停止はamd64と同じ。補正も、5.7cm → 0.8cm、8.1cm → 2.1cmで同じ |
| 車輪を1割滑らせて2周した後の、`/odom` の向き | 誤差0.00度。IMUが使われている |
| PCの `robot-pc-debug` から、Zenoh越しにSLAMで走る | 3か所すべてに到着 |
| `robot-onboard-release` のコンテナ1つの中で、ドライバ、SLAM、Nav2を動かす | 3か所すべてに到着。ずれ0.13〜0.27m（Nav2の許容値は0.25m）。メモリ約0.4GB |
| 走行中に通信を5秒切る | 切ってから0.5秒で止まった。戻すと走り直し、到着した |
| 通信が戻ったときの、古い指令 | まとめて届くが、4ミリ秒で最新の指令になった |
| PCの `/joy` で手動操作 | 0.5m進み、離すと止まった |
| arm64用のaptのパッケージ | `robot-onboard-*` の分も、すべてそろう。動かしたのは `robot-driver` の分だけ |

- RVizに関わるものを外した後の `robot-onboard-release`（amd64）は、53パッケージ、6分39秒で、SLAMの走行も3か所すべてに到着した（ずれ0.19〜0.24m）。足りないライブラリはない。`install` は229MBから226MB、イメージは5.98GBから5.66GBになった。PC用の `slam_toolbox` には、今までどおりRVizのパネルが入る。

**ビルド用と実行用のイメージ（amd64）**

| | ビルド用 | 実行用 |
|---|---|---|
| `robot-driver` | 1.48GB | 1.45GB |
| `robot-onboard-release` | 5.47GB | 1.97GB |
| `robot-onboard-debug`（実行用に `gdb` を加える） | 5.47GB | 2.00GB |

- 実行用のイメージで、`install/` のすべてのプログラムとライブラリを `ldd` で調べた。足りないのは、わざと外した `libphoto_at_waypoint.so` のものだけである。起動ファイルなどが使うPythonのモジュールも、そろっている。
- 実行用のイメージで、`robot-onboard-release` はSLAMで3か所すべてに到着した（ずれ0.14〜0.21m）。`robot-onboard-debug` も、最初からビルドして（53パッケージ、8分45秒）、同じく到着した（ずれ0.14〜0.23m）。`gdb` でソースの行が見える。`install` は2.1GBある。
- `robot-driver` も、実行用のイメージで起動し、旋回中の歪みの補正は前と同じだった。
- **`Dockerfile.robot` のビルド用にパッケージを加えたら、実行用にも要るかを確かめる。** 足りないと、ビルドは通り、ロボットで起動したときに初めてエラーになる。
- ビルド用のコンテナには `RMW_IMPLEMENTATION` を渡さない。CMakeが、そのRMWを探して止まる。

**そのほか**

- エミュレーションでは、`robot-onboard-*` をビルドしていない。1〜2時間かかる見込みである。
- Composeの `platform` は、イメージの作成には効かない。`build.platforms` も書かないと、PC用のイメージができ、エラーも出ない。
- まねたロボットには、滑りのほかの誤差がない。実機の精度は分からない。
- 走行は、それぞれ1回か2回である。`robot-pc-release` は、`slam_toolbox` とその依存先だけをビルドした。

---

## 5. 進める順番

| 手順 | 内容 | 状態 |
|---|---|---|
| 1 | プロファイルの仕組み、パッケージの分割、`platform` の引数、`use_sim_time` の自動の設定 | 完了 |
| 2 | Nav2に付属の簡易シミュレータ（`nav2_loopback_sim`）を `platform` に加える | 完了 |
| 3 | 実機のプロファイル、`tb3_robot`（車輪、IMU、LiDARのドライバとTF）、通信 | 実装は完了。実機では未確認 |
| 4 | 箱庭（MuJoCo、Godot）との中継と、`hakoniwa` のプロファイル | これから |
