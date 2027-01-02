# 03. 手動で操作する構成

JoypadとキーボードでTurtleBot3を操作する構成と、その理由をまとめる。使い方は [README](../README.md) にある。

- 時期：2026年12月
- 状態：シミュレーションで確認した。Joypadの実物では確認していない

---

## 1. 構成

```mermaid
flowchart TD
    pad["Joypad"] --> joy_linux["joy_linux"]
    key["キーボード"] --> joy_py["joy.py"]
    joy_linux -->|"/joy"| teleop
    joy_py -->|"/joy"| teleop
    subgraph joy_launch["joy_launch.py（Nav2は不要）"]
        teleop["teleop_twist_joy"] -->|"cmd_vel_joy（優先）"| mux["twist_mux"]
        stop["stop.py"] -->|"cmd_vel_stop（速度0、最も低い優先度）"| mux
    end
    nav2["Nav2（使う場合だけ）"] -.->|"cmd_vel_auto"| mux
    mux -->|"/cmd_vel"| robot["Gazeboのロボット"]
```

- キーボードは、速度ではなくJoypadの状態（`/joy`）を送る。その先の処理は、Joypadと同じになる。
- `twist_mux` は、Joypadの指令をNav2より優先する。Nav2がなければ、Joypadの指令だけを通す。どちらも0.5秒途切れたら、`stop.py` の速度0を通して止める。
- `nav2_teleop_launch.py` は、Nav2のシミュレーションと `joy_launch.py` をまとめて起動する。Nav2の最後の出力を、`/cmd_vel` から `cmd_vel_auto` に変える。
- `manual_launch.py` は、Nav2なしのシミュレーションと `joy_launch.py` をまとめて起動する。Gazeboとロボットの起動は、`tb3_gazebo` の `simulation_launch.py` を共通で使う（[04](04_environment-model.md)）。

---

## 2. この構成にした理由

| 決めたこと | 理由 |
|---|---|
| Joypadの部分を `joy_launch.py` に分け、Nav2のノードを使わない | Nav2を入れない構成でも、同じものを使うため |
| 型は `TwistStamped` | Gazebo側は `Twist` を受け取らない |
| Nav2は、パラメータの `cmd_vel_out_topic` だけを変える | 試した方法のうち、`SetRemap` で1つのノードだけを変えると、`global_costmap` に地図が届かず、自律走行が失敗した |
| 速度0を、最も優先度の低い入力として送り続ける | Gazeboは最後の速度を保ち、`twist_mux` は入力が途切れると何も送らない。この入力がないと、途切れたときに走り続けた |
| Joypadは `joy_linux` で読む | `/dev/input/js0` だけをコンテナに渡せばよい |

**受け入れた制限**

- **`twist_mux` か `stop.py` が落ちたときや、ロボットとの通信が切れたときは、走り続けることがある。** `stop.py` は、落ちても1秒後に起動し直される。
- **手動では、障害物の手前で止まらない。** Nav2の `collision_monitor` は、Nav2の指令だけを確かめる。

**キーを離したことの検出**：端末からは、キーを離したことが分からない。文字が来なくなったら、離したとみなす。キーの繰り返しが始まるまでに時間がかかるため、1回目は0.6秒、その後は0.2秒待つ。軽く1回押すと、0.6秒ほど動く。同時に押した2つのキーは区別できないので、斜めには専用のキーを使う。

---

## 3. 確認した結果

画面なしで、キーボードの入力は擬似端末から送った。上の4つは、Nav2がある場合とない場合の両方で確かめた。

| 項目 | 結果 |
|---|---|
| 前後、旋回、斜め、Shift | 設定した速度になった |
| キーを離す | 0.5秒後には止まっていた |
| `Ctrl+C`（キーボード） | 止まった |
| 操作の途中で `joy.py` を強制終了する | 止まった。それまでに進んだのは0.06m（0.15m/sのとき）。`stop.py` を加える前は、走り続けた |
| ボタンを押したままの状態で、`/joy` が途切れる | 止まった。それまでに進んだのは0.03m。`stop.py` を加える前は、5秒で0.85m進んだ |
| 自律走行に割り込んだまま、`/joy` が途切れる | 自律走行に戻って到着した |
| `stop.py` を強制終了する | 起動し直された |
| 自律走行の途中で割り込む | 手動が優先され、離すと自律走行に戻って到着した |
| `navigate.py --slam`、`navigate.py` | それぞれ3か所すべてに到着。ずれ0.08〜0.19m |
| `manual_launch.py`（画面なし3回、仮想の画面あり1回） | 画面なしでは、Nav2のノードがない状態で前進し、キーを離すと止まった。画面ありでは、GazeboとRVizにロボットとセンサーの値が表示された |

---

## 4. 残っていること

- Joypadの実物での確認。スティックとボタンの番号が違えば、`src/tb3_operation/config/teleop.yaml` を直す
- IncusからのJoypadの受け渡し
- 実機での確認。指令が途切れたときに、ロボット側で止まるかも確かめる
- Nav2の `docking_server` と `following_server` は、`/cmd_vel` に直接送る。使うときは、この切り替えの対象にならず、`stop.py` の速度0ともぶつかる。その指令も `twist_mux` に通す必要がある
