# 07. ビルドと実行の切り替え（プロファイル）

シミュレータなし、異なるシミュレータ、実機のデバッグとリリースを切り替えるための構成と、進み具合をまとめる。使い方は [README](../README.md) にある。

- 時期：2027年1月
- 状態：手順1（`core` と `gazebo`）と手順2（`loopback`）を実装した。実機と箱庭のプロファイルは、まだない（5節）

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
    robot["tb3_robot（予定）"] -.->|依存| operation
    hakoniwa["tb3_hakoniwa（予定）"] -.->|依存| operation
    operation -->|依存| nav2["Nav2、SLAM"]
    operation -. "platform で指定されたときだけ、名前で探す" .-> gazebo
```

`tb3_operation` は、シミュレータの名前を `package.xml` に書かない。`platform` で選べるものは、`tb3_operation/platforms.py` の表にある。

**Gazeboと実機で共通の処理は、`tb3_operation` に置く。** LiDARの歪みの補正（`deskew_launch.py`）がその例で、`tb3_gazebo` も `tb3_robot` も、これを起動する。Nav2の起動ファイルからは起動しない。Nav2をPCで動かすとき、補正はロボットの中で動かすためである。

---

## 3. 実機のプロファイル（予定）

Nav2をPCで動かす場合と、ロボットで動かす場合の両方を、プロファイルで切り替えられるようにする。

| `PROFILE` | Nav2を動かす場所 | 最適化 | `platform` |
|---|---|---|---|
| `robot-pc-debug` | PC（x86_64） | `-O2 -g`、`assert` は有効 | `none` |
| `robot-pc-release` | PC（x86_64） | `-O3 -DNDEBUG`、デバッグ情報なし | `none` |
| `robot-onboard-debug` | ロボット（arm64） | `-O2 -g`、`assert` は有効 | `real` |
| `robot-onboard-release` | ロボット（arm64） | `-O3 -DNDEBUG`、デバッグ情報なし | `real` |
| `robot-driver` | `robot-pc-*` のときに、ロボット側で使う。Nav2は含まない | `-O3 -DNDEBUG` | `real` |

- デバッグ用でも `-O0` にしないのは、制御の周期に間に合わないおそれがあるためである。
- リリース用は `symlink-install` を外し、`install/` だけを運べるようにする。小さな試作では、リンクが0個になることを確かめた。
- `robot-pc-*` では、ロボット側で、車体のドライバ（車輪、IMU、オドメトリ）、LiDARのドライバと補正、`robot_state_publisher`、指令が途切れたときの停止を動かす。無線が切れたときに止まれるようにするためである。
- `turtlebot3_node` と `coin_d4_driver`（LDS-03）は、aptにamd64用とarm64用の両方がある。Nav2も、同じ版 `1.5.4` がarm64用のaptにある。

**IMUの扱い**

IMUは、ロボットの基板（OpenCR）に載っている。どの実機のプロファイルでも、ロボット側の `turtlebot3_node` が `/imu` を出す。

- `turtlebot3_node` は、標準の設定（`use_imu: true`）で、向きをIMUから、進んだ距離を車輪から求めて `/odom` を作る。`/joint_states` と `/imu` の時刻をそろえて計算するので、この計算はロボットの中で済ませ、PCには `/odom` を送る。
- Gazeboの `/odom` も、`tb3_gazebo` の `imu_odometry_node` で同じ計算をする。ただし、GazeboのIMUの向きは真の値で、実機のようなずれはない（[05](05_gazebo-to-ros.md) の4章）。
- 座標系の名前は、どちらも `imu_link` である。取り付け位置は `sensor_model` の `calibration.yaml` を使う。TFの親が2つにならないように、`turtlebot3_bringup` の `robot_state_publisher` は起動しない。
- 手順3で、`/imu` の頻度と `imu_link` のTF、その場で旋回したときの `/odom` の向きを、実機で確かめる。

`turtlebot3_node` の動きは、ROBOTISのソース（`68c1092`、`humble` ブランチ）を読んで確かめた。aptの `2.4.0` とは比べていない。

**まだ決めていないこと**

- シミュレーションのIMUの向きに、実機のようなずれを加えるか。大きさを、先に実機で測る

- arm64用に、変更したNav2をビルドする方法。ロボットの中では、メモリが足りないおそれがある
- コンテナと、ロボットのROS 2との通信。`ros2-devenv` は `network_mode: host` を使わない方針である
- 無線が切れたときに、ロボットが実際に止まるか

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

---

## 5. 進める順番

| 手順 | 内容 | 状態 |
|---|---|---|
| 1 | プロファイルの仕組み、パッケージの分割、`platform` の引数、`use_sim_time` の自動の設定 | 完了 |
| 2 | Nav2に付属の簡易シミュレータ（`nav2_loopback_sim`）を `platform` に加える | 完了 |
| 3 | 実機のプロファイル、`tb3_robot`（車輪、IMU、LiDARのドライバとTF）、通信 | これから |
| 4 | 箱庭（MuJoCo、Godot）との中継と、`hakoniwa` のプロファイル | これから |
