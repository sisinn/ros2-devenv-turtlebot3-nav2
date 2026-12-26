# ros2-devenv-turtlebot3-nav2

TurtleBot3のシミュレーションで、自律移動（Nav2）を動かす

ROS 2 Lyrical、Gazebo Jetty、Nav2を、すべてDocker上で動かす。
ロボットは3つの目的地を順に回る。到着したかは、Nav2の報告に加えて、Gazebo上の実際の位置とも照合して判定する。

- 地図がある場合と、地図を作りながら走る場合（SLAM）の両方を試せる
- 画面もGPUもない環境でも動く
- 共通環境 `ros2-devenv` に、プロジェクトごとの環境を重ねる例にもなっている

## 準備

共通環境の `ros2-devenv` を、このリポジトリの隣に置く。

```
<作業フォルダ>/
├ ros2-devenv/
└ ros2-devenv-turtlebot3-nav2/
```

`ros2-devenv` のREADMEに従って `.env` を用意し、`docker compose build` でイメージ `ros-dev:lyrical` を作る。その後、このリポジトリで次を実行する。

```bash
cp ../ros2-devenv/.env .env
docker compose build
docker compose up -d
```

`ros2-devenv` を別の場所に置いた場合は、`.env` に `ROS2_DEVENV=<パス>` を加える。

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

## 内部ネットワークへの接続を止める

`.env` の `COMPOSE_FILE` に `compose.restricted.yaml` を加えると、コンテナからPCと内部ネットワークに接続できなくなる。
コンテナを起動する前に、`ros2-devenv` の `doc/02_network-restriction.md` に従ってファイアウォールを有効にする。

## ファイル

| ファイル | 役割 |
|---|---|
| `Dockerfile` | 共通イメージに、Nav2、SLAM、TurtleBot3のモデルを加える |
| `navigate.py` | 目的地を回り、結果を判定する。コンテナの中では `tb3-navigate` |
| `compose*.yaml` | 画面やGPUの設定を `ros2-devenv` から読み込む |

目的地を変えるときは、`navigate.py` の `GOALS` を直し、`docker compose build` と `docker compose up -d` をやり直す。

シミュレーションの起動には、Nav2に付属する `tb3_simulation_launch.py` を使っている。
確認の結果と、見つかった問題は [doc/01_verification.md](doc/01_verification.md) にある。

## ライセンス

[Apache License 2.0](LICENSE)

対象は、このリポジトリのファイルである。イメージに入るNav2やTurtleBot3のモデルなどには、それぞれのライセンスが適用される。
