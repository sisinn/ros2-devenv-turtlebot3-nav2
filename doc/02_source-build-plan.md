# 02. ソースビルドの方針と構成

Nav2、SLAM、TurtleBot3のモデルを、aptではなくソースコードからビルドする理由と構成をまとめる。使い方は [README](../README.md) にある。

- 時期：2026年12月
- 状態：シミュレーションの構成は実装し、画面とGPUの有無の両方で確認した。実機は将来の対象（6章）
- 根拠：Ubuntu 26.04、x86_64、24スレッド、メモリ60GBのPCで、実際にビルドして走らせた

---

## 1. 目的と結論

目的は、Nav2やSLAMを直すこと、機能を加えること、デバッグのための情報を埋め込むことである。

**このプロジェクトが直接使う3つのリポジトリだけをソースからビルドし、ROS 2本体、Gazebo、その他の依存はaptのまま使う。**

| 項目 | 方針 |
|---|---|
| ソースからビルドするもの | `navigation2`、`slam_toolbox`、`nav2_minimal_turtlebot_simulation` |
| 版 | 置き換えるaptパッケージと同じ版のタグから始める |
| 置き場所 | このリポジトリの隣の `ros_ws/`。Gitで管理せず、`ws.repos` から作り直せるものとして扱う |
| イメージの役割 | ビルドと実行に必要なaptパッケージと、`gdb` を入れておく |
| 共通環境 `ros2-devenv` | 変更しない |

---

## 2. ソースからビルドする範囲

移行前の `Dockerfile` がaptで加えていたROS 2のパッケージは、依存を含めて83個、24リポジトリ分である。

| 案 | ソースからビルドするもの | 規模 | 評価 |
|---|---|---|---|
| **A（採用）** | 直接使う3リポジトリ | 49パッケージ | 変更したくなる部分をすべて含む |
| B | Aと、その依存（BehaviorTree.CPP、OMPL、ros2_controlなど） | 24リポジトリ | 管理する版が増える。必要なものだけ、後からAに加えられる |
| C | ROS 2本体とGazeboを含むすべて | 139リポジトリ以上 | 共通環境 `ros-dev:lyrical` を使う利点がなくなる |

直したい依存が出てきたら、そのリポジトリを `ws.repos` に加える。ワークスペースのパッケージはaptのものより優先される。

`nav2_system_tests` はNav2全体のテスト用で、追加のパッケージも要るため、ビルドしない。

| リポジトリ | タグ | コミット |
|---|---|---|
| [ros-navigation/navigation2](https://github.com/ros-navigation/navigation2) | `1.5.4` | `c98a7dba` |
| [SteveMacenski/slam_toolbox](https://github.com/SteveMacenski/slam_toolbox) | `2.10.0` | `6953058b` |
| [ros-navigation/nav2_minimal_turtlebot_simulation](https://github.com/ros-navigation/nav2_minimal_turtlebot_simulation) | `1.3.0` | `1eeeae4f` |

`lyrical` ブランチには、タグの後の修正が入っている（検討時点で `navigation2` に6件、`slam_toolbox` に4件）。必要に応じて取り込む。

---

## 3. フォルダの構成

`ros-sandbox-system` の `doc/development.md` に書かれた構成に従う。このリポジトリを、使うリポジトリの一覧と設計を持つ「システムリポジトリ」とし、ROSのパッケージは原則として入れない。例外は `tb3_operation`（この章の最後）である。ワールドや車体の定義は、独立したリポジトリ `model-definition-turtlebot3-nav2` に置く（[04](04_environment-model.md)）。

```
<作業フォルダ>/
├ ros2-devenv/                        共通のDocker環境
├ ros2-devenv-turtlebot3-nav2/        システムリポジトリ（ここ）
│  └ src/tb3_operation/               走行と操作のためのパッケージ
└ ros_ws/
   ├ src/
   │  ├ bringup/tb3_operation/        上のパッケージを、コンテナの中でマウントする
   │  ├ environment/                  model-definition-turtlebot3-nav2
   │  ├ localization/slam_toolbox/
   │  ├ planning/navigation2/
   │  └ simulation/nav2_minimal_turtlebot_simulation/
   └ build/、install/、log/
```

- `navigation2` は、経路の計画のほかに制御や位置の推定も含む。1つのリポジトリは分けられないため、目的地までの動きを決めるという中心の仕事から `planning` に置く。
- 元の構成には「ほかのリポジトリはシミュレーションに依存しない」という決まりがある。`nav2_bringup` は `nav2_minimal_tb3_sim` に依存するため、これに合わない。Nav2の元の作りなので、そのまま使う。
- イメージの中でビルドする方法は採らなかった。ソースを1行直すたびに、イメージの作り直しになるためである。

**変更を残す方法**：他者のリポジトリには直接pushできない。手元で試すだけなら `ros_ws` を編集すればよい。残すときはフォークを作り、`ws.repos` の `url` と `version` を変える。まだフォークは作っていない。

**新しく作るパッケージ**：ノードやメッセージの定義は、役割ごとに独立したリポジトリを作り、`ws.repos` に加える。

**例外の `tb3_operation`**：走行の判定と手動操作のためのパッケージで、このリポジトリの `src/` に置く。小さなパッケージで、この環境と一緒に変わるため、1つのコミットで管理できるほうがよい。`ros_ws` に直接置くと、Gitで管理されない。イメージに入れると、1行直すたびにイメージの作り直しになる。そこで `compose.yaml` で `/ws/src/bringup/` の下にマウントし、ほかのパッケージと同じようにビルドする。実機など、ほかのシステムでも使うようになったら、独立したリポジトリに移す。

---

## 4. ビルドの設定

`colcon/<プロファイル>.yaml`（[07](07_build-profiles.md)）に標準の設定を書き、`colcon build` だけで同じ結果になるようにした。

| 設定 | 理由 |
|---|---|
| `RelWithDebInfo` | シミュレーションが実時間で動く速さを保ち、`gdb` でソースの行も見られる |
| `CMAKE_CXX_FLAGS_RELEASE` に `-g` | `slam_toolbox` は、ビルドの種類を `CMakeLists.txt` で `Release` に固定している。上の設定だけでは、デバッグ情報が入らない |
| `symlink-install` | Pythonと起動ファイルの変更が、ビルドし直さなくても反映される |
| テストは作らない | ビルドの時間を減らす。直したパッケージだけ、READMEの方法でテストする |
| 同時に4パッケージ、それぞれ4ジョブ | 制限しないと、CPUの数だけ重なってメモリが足りなくなるおそれがある |

依存パッケージは、`rosdep` が求めた27個を `Dockerfile` に書いた。`ws-deps` で入れたものは、コンテナを作り直すと消えるためである。1回の `apt-get install` にまとめると75秒、`rosdep install` に任せると132秒だった。

Nav2とSLAMのaptパッケージは入れない。ビルドに失敗したときに、気付かずapt版で動いてしまうのを防ぐためである。

---

## 5. 確認した結果

| 項目 | 結果 |
|---|---|
| `setup.sh`（履歴を含む取得） | 32秒、379MB |
| イメージのビルド | 114秒 |
| 49パッケージのビルド | 成功、9分3秒 |
| ビルド中のメモリ（PC全体の最大） | 約16GB（ビルドの結果をメモリ上に置いた分の約8GBを除く） |
| ビルドの結果 | `build` 6.4GB、`install` 1.8GB。デバッグ情報がない場合は、合わせて1.2GB、6分42秒だった |
| `rosdep check` | 足りないものは、`nav2_system_tests` 用の2つだけ |
| `nav2_util` のテスト | 238件中、失敗0件、省略44件 |
| `gdb` での行の表示 | `nav2_amcl` と `slam_toolbox` の両方でできた |
| `Debug` でのビルドと、元の設定への復帰 | `nav2_amcl` で成功（1回30〜40秒） |

**走行**（通信の問題への対策は [01](01_verification.md) の2章）

| 走行 | 画面とGPU | 結果 |
|---|---|---|
| 地図あり | 使わない | 11回中10回成功。ずれ0.05〜0.21m |
| SLAM | 使わない | 4回中4回成功。ずれ0.07〜0.19m |
| 地図あり | 使う | 3回中3回成功。ずれ0.06〜0.21m |
| SLAM | 使う | 3回中3回成功。ずれ0.07〜0.20m |

失敗した1回は、Gazeboが起動直後に終了する問題（[01](01_verification.md) の2章）による。移行の前から、apt版でも起きている。

画面とGPUを使う走行は、READMEの手順で作った環境で行った。

- 画面は、Sway（画面なしのモード）のXwaylandに表示し、画像で確かめた。RVizには地図とロボット、Gazeboには環境とロボットが正しく表示された。
- 描画には、AMDの内蔵GPUが使われた。シミュレーションの速さは、実時間の約100%だった。
- 負荷は、1つあたりCPU 1.7〜2.1コア分、メモリ約0.8GBだった。
- RVizは起動時に `active samplers with a different type refer to the same texture image unit` というエラーを出すが、表示に問題はなかった。

---

## 6. 実機への備え

将来は、実機のTurtleBot3も対象にする。そのときに加えるものの候補を示す。今は入れていない。

| 置き場所 | リポジトリ | 内容 |
|---|---|---|
| `common/` | [turtlebot3_msgs](https://github.com/ROBOTIS-GIT/turtlebot3_msgs) | メッセージの定義 |
| `bringup/` | [turtlebot3](https://github.com/ROBOTIS-GIT/turtlebot3)（`lyrical` ブランチがある） | 実機の起動ファイル、ドライバー、機体のモデル、Nav2の設定 |
| 未定 | DynamixelSDK、距離センサーのドライバー | 直す必要がなければ、aptで入れる |

そのときに決めることは、次のとおりである。

- **ロボット側のコンピュータでのビルド**：性能の低いarm64のコンピュータで、全体をビルドするのは難しい。Nav2をPCで動かし、ロボットではドライバーだけを動かす方法と、別のPCでarm64用にビルドする方法がある。
- **通信**：今のコンテナのネットワークは、外のROS 2とつながらない。`ros2-devenv` は `network_mode: host` を使わない方針なので、接続の方法を決める必要がある。
- **USB機器**：コンテナへの渡し方を決める。
- **依存の向き**：実機側のパッケージを、`simulation/` のものに依存させない。

---

## 7. 注意点

- **`/ws` で `colcon` をrootで実行しない。** `colcon list` だけでも `/ws/log` がroot所有で作られ、その後のビルドが権限のエラーで止まった。
- **イメージを作り直したら、ワークスペースもビルドし直す。** aptの依存は、イメージを作った日の最新版になる。古い依存に合わせてビルドした結果は、動かないことがある。
- **版が固定されるのは、ソースの3リポジトリだけである。**
- **更新は自分で行う。** aptのように、不具合や脆弱性の修正が自動で入ることはない。
- **ソースの版を上げたとき**は、`rosdep check --from-paths src --ignore-src` で依存の過不足を調べる。

---

## 8. 残っていること

- 一般的なデスクトップ（GNOMEなど）への表示
- Gazeboが起動直後に終了する問題の修正。`nav2_bringup` の起動ファイルを直すので、フォークを使う最初の例になる
- `nav2_util` 以外のパッケージのテスト
- CI。`ros-sandbox-system` にはCIの処理もあるが、このリポジトリには入れていない
- メモリの少ないPC、arm64
