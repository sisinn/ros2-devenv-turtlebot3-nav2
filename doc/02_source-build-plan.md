# 02. ソースビルドへの移行方針

Nav2、SLAM、TurtleBot3のモデルを、aptではなくソースコードからビルドする構成への移行方針をまとめる。

- 検討：2026年12月
- 状態：方針の案。`Dockerfile` などは、まだ変更していない
- 根拠：Ubuntu 26.04、x86_64、24スレッド、メモリ60GBのPCで、実際にビルドして走らせた

---

## 1. 結論

**このプロジェクトが直接使う3つのリポジトリだけをソースからビルドし、ROS 2本体、Gazebo、その他の依存はaptのまま使う。**

| 項目 | 方針 |
|---|---|
| ソースからビルドするもの | `navigation2`、`slam_toolbox`、`nav2_minimal_turtlebot_simulation` |
| 版 | 今のaptと同じ版のタグから始める |
| 置き場所 | イメージには入れず、`ws/` に置いて `/ws` に渡す |
| イメージの役割 | ビルドと実行に必要なaptパッケージを入れておく |
| 共通環境 `ros2-devenv` | 変更しない |

試したところ、49パッケージすべてのビルドに成功し、所要時間は約7分だった。地図ありの走行は成功した。SLAMでは止まることがあったが、今のapt版でも同じように止まる（5章）。

---

## 2. ソースからビルドする範囲

今の `Dockerfile` がaptで加えているROS 2のパッケージは、依存を含めて83個、24リポジトリ分である。

| 案 | ソースからビルドするもの | 規模 | 評価 |
|---|---|---|---|
| **A（推奨）** | 直接使う3リポジトリ | 49パッケージ、約7分 | 変更したくなる部分をすべて含む |
| B | Aと、その依存（BehaviorTree.CPP、OMPL、ros2_controlなど） | 24リポジトリ | 管理する版が増える。必要なものだけ、後からAに加えられる |
| C | ROS 2本体とGazeboを含むすべて | 139リポジトリ以上 | 共通環境 `ros-dev:lyrical` を使う利点がなくなる |

案Aから始め、直したい依存が出てきたら、そのリポジトリを一覧に加える。ワークスペースのパッケージはaptのものより優先されるため、構成を変えずに広げられる。

`nav2_system_tests` はNav2自身のテスト用なので、対象から外す。

### 使うソース

| リポジトリ | タグ | コミット |
|---|---|---|
| [ros-navigation/navigation2](https://github.com/ros-navigation/navigation2) | `1.5.4` | `c98a7dba` |
| [SteveMacenski/slam_toolbox](https://github.com/SteveMacenski/slam_toolbox) | `2.10.0` | `6953058b` |
| [ros-navigation/nav2_minimal_turtlebot_simulation](https://github.com/ros-navigation/nav2_minimal_turtlebot_simulation) | `1.3.0` | `1eeeae4f` |

いずれも、今のイメージに入っているaptパッケージと同じ版である。移行で動きが変わったときに、版の違いを疑わずに済む。

`lyrical` ブランチには、タグの後の修正が入っている（検討時点で `navigation2` に6件、`slam_toolbox` に4件）。移行が終わってから、必要に応じて取り込む。

ROBOTISの `turtlebot3` リポジトリは使わない。今のシミュレーションはNav2に付属するモデルで動いており、`turtlebot3` は実機で走らせるときに必要になる。

---

## 3. ソースの置き場所

| 案 | 良い点 | 悪い点 |
|---|---|---|
| **ワークスペースに置く（推奨）** | 変更した部分だけをビルドし直せる。PCのエディタで直接編集できる。「ソースコードをイメージに入れない」という `ros2-devenv` の方針に合う | 最初に取得とビルドの手順が増える |
| イメージの中でビルドする | `docker compose build` だけで完成する。配布しやすい | ソースを1行直しても、イメージの作り直しになる。`ros-env` は `/ws/install` しか読まないため、設定を読み込む仕組みも要る |

`ros-env` は `/ws/install` があれば自動で読み込むので、ワークスペースに置く案なら `ros2-devenv` を変えずに済む。CIや配布で完成品のイメージが必要になったら、同じ `ws.repos` を使ってイメージの中でビルドする `Dockerfile` を別に加える。

---

## 4. 変更する内容

### 4.1 ファイル

| ファイル | 変更 |
|---|---|
| `ws/ws.repos`（新規） | 3つのリポジトリとタグの一覧 |
| `ws/src/.gitkeep`（新規） | 空のフォルダを残す |
| `Dockerfile` | Nav2などの5パッケージをやめ、依存パッケージを入れる |
| `compose.yaml` | `/ws` に渡すフォルダを `.` から `./ws` に変え、書き込めるようにする |
| `.gitignore` | `ws/` の中の、取得したソースとビルドの結果を除く |
| `README.md` | 準備に、取得とビルドの手順を加える |
| `doc/01_verification.md` | ソースビルドでの確認結果を加える |

`navigate.py` は、移行のためには変えなくてよい。5章の問題への対策は、別の変更として行う。

`ws/ws.repos`：

```yaml
repositories:
  navigation2:
    type: git
    url: https://github.com/ros-navigation/navigation2.git
    version: 1.5.4
  slam_toolbox:
    type: git
    url: https://github.com/SteveMacenski/slam_toolbox.git
    version: 2.10.0
  nav2_minimal_turtlebot_simulation:
    type: git
    url: https://github.com/ros-navigation/nav2_minimal_turtlebot_simulation.git
    version: 1.3.0
```

### 4.2 依存パッケージ

`Dockerfile` に、`rosdep` が求めた次の27個を書く。

```
libboost-all-dev libceres-dev libceres4t64 libgraphicsmagick++1-dev libomp-dev
libqt6statemachine6 libsuitesparse-dev nlohmann-json3-dev python3-typeshed
qt6-scxml-dev qtbase5-dev
ros-lyrical-ament-cmake-google-benchmark ros-lyrical-angles
ros-lyrical-backward-ros ros-lyrical-behaviortree-cpp ros-lyrical-bond
ros-lyrical-bondcpp ros-lyrical-diagnostic-updater
ros-lyrical-diff-drive-controller ros-lyrical-geographic-msgs
ros-lyrical-joint-state-broadcaster ros-lyrical-joint-state-publisher
ros-lyrical-nanoflann-vendor ros-lyrical-ompl
ros-lyrical-point-cloud-transport-plugins ros-lyrical-robot-localization
ros-lyrical-test-msgs
```

- `ws-deps` で入れたものは、コンテナを作り直すと消える。毎回使うものなので、イメージに入れる。
- 1回の `apt-get install` にまとめると75秒、`rosdep install` に任せると1つずつ入れるため132秒だった。イメージも約0.6GB小さくなった。
- ソースの版を上げたときは、`rosdep check` で過不足を調べる。
- Nav2とSLAMのaptパッケージは残さない。ビルドに失敗したときに、気付かずapt版で動いてしまうのを防ぐためである。

### 4.3 手順（移行後）

```bash
docker compose build
docker compose up -d
docker compose exec dev vcs import --shallow src < ws/ws.repos
docker compose exec -e MAKEFLAGS="-j5 -l22" dev ros-env colcon build \
    --packages-up-to navigation2 nav2_bringup nav2_simple_commander nav2_minimal_tb3_sim slam_toolbox \
    --parallel-workers 4 \
    --cmake-args -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF
```

`vcs import` は標準入力から一覧を読むため、実装時に `docker compose exec` へ `-T` が必要かを確かめる。シミュレーションの起動と `tb3-navigate` の使い方は、今と同じである。

---

## 5. 試した結果

### ビルド

| 項目 | 結果 |
|---|---|
| ソースの取得（`vcs import --shallow`） | 13秒、318MB |
| 49パッケージのビルド | 成功、6分42秒 |
| ビルド中のメモリ（PC全体の最大） | 約16GB |
| ビルドの結果 | `build` 964MB、`install` 251MB |
| `nav2_amcl` だけを直して再ビルド | 20秒 |
| イメージの大きさ | 7.93GB（今は8.08GB） |

### 走行

画面なしで走らせた。使ったパッケージが `/ws/install` のもので、apt版のNav2とSLAMが入っていないことも確認した。

| 走行 | ソース版 | 今のapt版 |
|---|---|---|
| 地図あり | 1回中1回成功（ずれ0.13〜0.23m） | 今回は試していない |
| SLAM | 5回中3回成功 | 4回中2回成功 |

成功したSLAMのずれは、どちらも0.10〜0.19mだった。回数が少ないため、成功率の差は判断できない。

### 失敗の原因

失敗した4回のうち3回は、ソース版とapt版の両方で起きた。残る1回はapt版だけで見たが、起動ファイルの作りによるもので、ソース版でも起こりうる。**いずれも移行とは別に対策が要る。**

| 起きたこと | 回数 | 原因 | 対策の案 |
|---|---|---|---|
| 最初の目的地を送ったまま止まる | ソース版2回、apt版1回 | Nav2の `goToPose()` は、返事を時間切れなしで待つ。apt版の記録には、返事の送信に失敗した記録（`Failed to send goal response`）があった。ソース版の1回には、目的地を受け取った記録がなかった。もう1回は詳しい記録を残しておらず、症状からの推定である | `navigate.py` で、返事を待つ時間に上限を設け、送り直す |
| Gazeboが起動直後に終了する | apt版1回 | `tb3_simulation_launch.py` は、ワールドのファイルの作成とGazeboの起動を同時に始める。Gazeboが先に読もうとしたとみられる | 起動ファイルを直し、作成が終わってからGazeboを起動する。ソースビルドなら手元で直せる |

[01](01_verification.md) の2章にある「応答が失われる」問題と、同じ種類と考えられる。`navigate.py` は起動の確認には時間切れを設けているが、目的地の送信には設けていない。

---

## 6. 注意点

- **並列数を制限する。** `colcon` と `make` がそれぞれCPUの数まで並列に動くと、メモリが足りなくなるおそれがある。4.3の値は24スレッド、60GBのPC用なので、PCに合わせて減らす。
- **`/ws` で `colcon` をrootで実行しない。** `colcon list` だけでも `/ws/log` がroot所有で作られ、その後のビルドが権限のエラーで止まった。
- **イメージを作り直したら、ワークスペースもビルドし直す。** aptの依存は、イメージを作った日の最新版になる。古い依存に合わせてビルドした結果は、動かないことがある。
- **版が固定されるのは、ソースの3リポジトリだけである。** 依存まで完全に固定したい場合は、日付を指定できるaptのスナップショットなどを別に検討する。
- **更新は自分で行う。** aptのように、不具合や脆弱性の修正が自動で入ることはない。

---

## 7. 進め方

| 段階 | 内容 | 完了の条件 |
|---|---|---|
| 1 | `navigate.py` に、目的地の送信の時間切れと再送を加える | 今のapt版で、SLAMを繰り返しても止まらない |
| 2 | 4章の変更を行う | 手順どおりにビルドでき、apt版のNav2が入っていない |
| 3 | 地図あり、SLAM、画面とGPUありで走らせ、[01](01_verification.md) に結果を加える | すべての走行で `tb3-navigate` の終了コードが0になる |
| 4 | 必要に応じて、起動ファイルの修正や `lyrical` ブランチの修正を取り込む | － |

段階1を先に行うと、段階3で失敗したときに、移行が原因かどうかを見分けやすい。

---

## 8. 決めてほしいこと

| 項目 | 推奨 | 変わる場合 |
|---|---|---|
| ソースビルドの目的 | Nav2などを読み、直しながら使う | aptを一切使わないことが目的なら案C、完成品の配布が目的ならイメージの中でのビルドになる |
| 実機のTurtleBot3 | 対象にしない | 対象にするなら、ROBOTISの `turtlebot3` などを加える |
| 段階1の対策 | 移行の前に行う | 後にする場合は、失敗の原因を記録から見分ける必要がある |

---

## 9. 確認していないこと

- 4章の変更を実際のファイルに加えた状態での動作（試したのは、同じ依存とビルドの設定を使った仮の環境である）
- 画面とGPUを使う走行
- Nav2とSLAM自身のテスト（`colcon test`）
- `ccache` によるビルド時間の短縮
- メモリの少ないPC、arm64
