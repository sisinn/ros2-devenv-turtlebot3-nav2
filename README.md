# ros2-devenv-turtlebot3-nav2

TurtleBot3のシミュレーションで、自律移動（Nav2）を動かす

ROS 2 Lyrical、Gazebo Jetty、Nav2を、すべてDocker上で動かす。
Nav2、SLAM、ロボットのモデルは、直したり、機能やデバッグ用の出力を加えたりできるように、ソースからビルドする。
ロボットは3つの目的地を順に回る。到着したかは、Nav2の報告に加えて、Gazebo上の実際の位置とも照合して判定する。

- 地図がある場合と、地図を作りながら走る場合（SLAM）の両方を試せる
- 画面もGPUもない環境でも動く
- 共通環境 `ros2-devenv` に、プロジェクトごとの環境を重ねる例にもなっている

## 準備

共通環境の `ros2-devenv` を、このリポジトリの隣に置く。ソースを置く `ros_ws` は、`setup.sh` が作る。

```
<作業フォルダ>/
├ ros2-devenv/
├ ros2-devenv-turtlebot3-nav2/
└ ros_ws/
   ├ src/<役割>/<リポジトリ>/      場所は ws.repos で決まる
   └ build/、install/、log/
```

`ros2-devenv` のREADMEに従って `.env` を用意し、`docker compose build` でイメージ `ros-dev:lyrical` を作る。その後、このリポジトリで次を実行する（`setup.sh` には [uv](https://docs.astral.sh/uv/) が必要）。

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

## 実行

端末1で、シミュレーションを起動する。

```bash
# 地図あり、画面あり
docker compose exec dev ros-env ros2 launch nav2_bringup tb3_simulation_launch.py headless:=False

# 地図あり、画面なし
docker compose exec dev ros-env ros2 launch nav2_bringup tb3_simulation_launch.py headless:=True use_rviz:=False

# 地図を作りながら（SLAM）、画面なし
docker compose exec dev ros-env ros2 launch nav2_bringup tb3_simulation_launch.py headless:=True use_rviz:=False slam:=True
```

端末2で、走らせて判定する。

```bash
docker compose exec dev ros-env tb3-navigate           # 地図あり
docker compose exec dev ros-env tb3-navigate --slam    # SLAM
```

目的地ごとに、結果が1行ずつ表示される。

```
OK goal=(0.55, -0.55) real=(0.38, -0.49) error=0.18m time=7s nav2=SUCCEEDED
```

`real` はGazebo上の実際の位置、`error` は目的地とのずれである。すべて到着し、ずれが0.35m以内なら、終了コードは0になる。

終わったら、端末1を `Ctrl+C` で止めて片付ける。

```bash
docker compose down
```

## ソースを変える

`ros_ws/src/` のファイルを、PCのエディタで直接編集できる。次のコマンドは、`docker compose exec dev bash` で入ったコンテナの中で実行する。

```bash
colcon build --packages-select nav2_controller            # 変えたパッケージだけをビルドする
colcon build --packages-above nav2_util                   # それを使うものもビルドする
```

- Pythonと起動ファイルの変更は、ビルドし直さなくても反映される。ファイルを加えたときは、ビルドし直す。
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

**変更を残す**：`ros_ws` はGitで管理しない。変更を残すときは、元のリポジトリをGitHubでフォークしてブランチにpushし、`ws.repos` の `url` と `version` をそれに変える。

## 内部ネットワークへの接続を止める

`.env` の `COMPOSE_FILE` に `compose.restricted.yaml` を加えると、コンテナからPCと内部ネットワークに接続できなくなる。
コンテナを起動する前に、`ros2-devenv` の `doc/02_network-restriction.md` に従ってファイアウォールを有効にする。

## ファイル

| ファイル | 役割 |
|---|---|
| `ws.repos` | ソースからビルドするリポジトリの一覧と、置き場所 |
| `setup.sh` | `ros_ws` を作り、`ws.repos` のリポジトリを取得する |
| `Dockerfile` | 共通イメージに、ビルドと実行に必要なパッケージを加える |
| `colcon-defaults.yaml` | `colcon` の標準の設定。イメージに入る |
| `navigate.py` | 目的地を回り、結果を判定する。コンテナの中では `tb3-navigate` |
| `compose*.yaml` | 画面やGPUの設定を `ros2-devenv` から読み込む |

目的地を変えるときは、`navigate.py` の `GOALS` を直し、`docker compose build` と `docker compose up -d` をやり直す。

シミュレーションの起動には、Nav2に付属する `tb3_simulation_launch.py` を使っている。
確認の結果と、見つかった問題は [doc/01_verification.md](doc/01_verification.md)、ソースからビルドする構成の理由は [doc/02_source-build-plan.md](doc/02_source-build-plan.md) にある。

## ライセンス

[Apache License 2.0](LICENSE)

対象は、このリポジトリのファイルである。取得するNav2やTurtleBot3のモデル、イメージに入るソフトウェアには、それぞれのライセンスが適用される。
