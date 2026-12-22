# sports-analytics-intro

授業「スポーツデータ分析入門」で使う素材の置き場です．
Colab ノートブック（Sports_L1〜L6）が，ここから動画・写真・追跡データ・モデルの重みを直接ダウンロードします．

Teaching materials for the hands-on course "Introduction to Sports Data Analytics": short video clips, single-rally badminton clips, two longer badminton match excerpts, still frames from rugby matches, tracking results and model weights. The course's Colab notebooks download them from this repository. Sources of all videos and frames are listed [below](#動画の出典--video-sources).

## 中身

| 場所 | 内容 | 使う回 |
|---|---|---|
| [`video-clips/badminton/`](video-clips/badminton)，[`pickleball/`](video-clips/pickleball)，[`tennis/`](video-clips/tennis) | 試合映像の短いクリップ 4 本（5〜14 秒，1280×720） | L1〜L5 |
| [`video-clips/badminton/match_01/`](video-clips/badminton/match_01)，[`match_02/`](video-clips/badminton/match_02) | バドミントンの試合のラリーを 1 本ずつ切り出したクリップ（6 本と 8 本，3.8〜61.6 秒，854×480．リプレイやラリーの間の場面は入れていない）と，ラリーの長さ・打った回数・2 人が走った距離と道すじ（JSON） | L1（前の版） |
| [`video-clips/badminton/`](video-clips/badminton) の `badminton_match_01`，`badminton_match_02` | バドミントンの試合の抜粋 2 本（4 分 40 秒と 4 分 11 秒，854×480）と，ラリーの区間などの情報（JSON） | L1（前の版） |
| [`video-clips/badminton/three_rallies/`](video-clips/badminton/three_rallies) | バドミントンの試合のラリー 3 本（11〜13 秒，854×480）と，2 人の選手の枠とコートの四隅（JSON），3 本のラリーのフレームを 1 枚ずつ並べた画像 | L1 課題 1 |
| [`video-clips/rugby/crowd/`](video-clips/rugby/crowd) | ラグビーの試合のフレーム 10 枚（1280×720．いまの課題で使うのは `D1.jpg` だけ）と，`D1.jpg` の人の枠の正解データ・AI（YOLO11l）が出した枠の候補（JSON），人を見つけるクリックのゲーム（`game.html`），2 つの AI をくらべる体験のページ（`pr.html`） | L1 課題 2，知識 5 |
| [`video-clips/badminton/teleport/`](video-clips/badminton/teleport) | バドミントンのラリーの短い映像 12 本（4 秒，854×480）と，選手 24 人の足元の位置（AI が追いかけた位置と正解データ，JSON） | 旧 L1 課題 3（2026-12-07 まで．いまは使っていない） |
| [`video-clips/feint/`](video-clips/feint) | ボールを持った選手が走る場面（アメリカンフットボールとバスケットボール）の短い映像 7 本（2.0〜4.0 秒，1280×720，25 フレーム/秒．名前の終わりの S はまっすぐ走る場面，D は動きが急に変わる場面．どれも別のプレー）と，映像が止まるフレームの画像，選手の足元の位置（AI が追いかけた位置と正解データ，JSON），予測のページ（`predict.html`），過去の長さを変える道具（`tune.html`），つかみの画像（`hook.jpg`） | L1 課題 3 |
| [`video-clips/badminton/fps/`](video-clips/badminton/fps) | 同じスマッシュの 2 秒を 30・10・5 フレーム/秒にした映像 3 本（854×480）と，シャトルの位置（JSON），打った瞬間の 1 フレーム，体験のページ（`fps.html`） | L1 知識 1 |
| [`video-clips/badminton/represent/`](video-clips/badminton/represent) | 選手の 1 フレーム（640×360）と，AI が出した枠・骨格・領域（JSON），体験のページ（`represent.html`） | L1 知識 2 |
| [`video-clips/badminton/scale/`](video-clips/badminton/scale) | ラリーの 1 フレームと，それをコートの四隅で上から見た形にした画像，1 m のものさしの画面の上の長さと 2 人の 1 秒の道すじ（JSON），体験のページ（`scale.html`） | L1 知識 3 |
| [`video-clips/badminton/iou/`](video-clips/badminton/iou) | 選手の 1 フレーム（640×360）と，正解データの枠と AI の枠（JSON），体験のページ（`iou.html`） | L1 知識 4 |
| [`video-clips/badminton/track/`](video-clips/badminton/track) | 2 人の選手が画面の上で重なる 2.5 秒の映像（854×480）と，AI（YOLO11n + ByteTrack）の枠と ID（フレームごと，JSON），体験のページ（`track.html`） | L1 知識 6 |
| [`video-clips/badminton/report/`](video-clips/badminton/report) | 1 ゲームの全部のラリーの 2 人の選手の枠（JSON） | L1 まとめ |
| [`video-clips/analyst/`](video-clips/analyst) | L3 のノートブックが読みこむ部品（Python と，映像の上で枠・点・関節を直す HTML の部品），バドミントンの 1 ラリー（9.6 秒）とテニスのサーブの 25 フレーム（2 台のカメラ），AI（YOLO11n + ByteTrack，TrackNet，YOLO11m-pose，HMR 2.0）のそのままの出力，検査に使う正解データ，人体 Mesh．一覧は `files.txt`，中身と出典は [`video-clips/analyst/README.md`](video-clips/analyst/README.md) | L3 |
| [`video-clips/annotation/`](video-clips/annotation) | L3「スポーツ AI アノテーション」のノートブックが読みこむコード（Python と，映像の上で枠・軌跡・動作を直して採点する編集画面の HTML），ラグビーの 14 秒，バドミントン，テニス，ピックルボールの 1 つずつのラリー（Mission 2），テニス，サッカー，飛び込みの 1 つずつ（Mission 3）の映像，AI（YOLO11，TrackNet，WASB，Qwen3-VL）のそのままの出力（Mission 3 のサッカーと飛び込みは，説明のために作った AI の印），採点に使う正解データ（多くは Claude が作成）．一覧は `files.txt`，中身と出典は [`video-clips/annotation/README.md`](video-clips/annotation/README.md) | L3 |
| [`video-clips/language/`](video-clips/language) | L4「スポーツ映像と言語 AI」のノートブックが読みこむコード（Python と，チャット・クイズ・映像の編集・フレームえらび・実況の字幕の画面），短い映像 15 本（2.7〜13.4 秒，1280×720，音なし），クイズの問題と正解（Claude が作成），先生が前もって AI（Qwen3-VL-4B-Instruct）を動かしたときの答え．一覧は `files.txt`，中身と出典は [`video-clips/language/README.md`](video-clips/language/README.md) | L4 |
| [`video-clips/simulation/`](video-clips/simulation) | L5「もしも，あなたが選手だったら？」のノートブックが読みこむコード（Python と，サッカーの攻めのシミュレーションの画面），場面のデータ，オープニングの映像 1 本（10.5 秒）．一覧は `files.txt`，中身と出典は [`video-clips/simulation/README.md`](video-clips/simulation/README.md) | L5 |
| [`video-clips/tracks/`](video-clips/tracks) | 各クリップの選手・ボールの追跡結果（JSON） | L4 |
| [`video-clips/agent/`](video-clips/agent) | L6「自分より強い AI を作れるか？」のノートブックが読みこむコード（Python と，1 人称のバドミントンの画面の HTML・JavaScript），ラリーのモデルの数，はじめから入っている AI，説明の画像．映像は入っていない．一覧は `files.txt`，中身は [`video-clips/agent/README.md`](video-clips/agent/README.md) | L6 |
| [`video-clips/library/`](video-clips/library) | 期末発表などで学生が選んで使う短い映像（いまは 11 本）と，題名・出典・コートの四隅（`clip.json`），サムネイル，AI（YOLO11n + ByteTrack）の追跡結果．ノートブックが読みこむ道具 `sports_clips.py`，先生用の `update_library.py`（点検して一覧 `catalog.json` を作る）と `court_picker.html`（コートの四隅を取る）．映像の足し方は [`video-clips/library/README.md`](video-clips/library/README.md) | L1 宿題（L2〜L6 も同じやり方で使う） |
| [`video-clips/subtitle/`](video-clips/subtitle) | 台詞のある映画の 1 シーン（29 秒）と日本語字幕（`.srt` / `.vtt`） | L5 |
| [`demo/`](demo) | バドミントンのデモ動画 2 本（元の映像と，注釈を重ねた映像） | L1〜L3 |
| [Releases › weights-v1](https://github.com/Ning-D/sports-analytics-intro/releases/tag/weights-v1) | シャトル追跡モデル TrackNet の重み（zip，125 MB） | L2 |

クリップごとの検証結果としきい値は [`video-clips/README.md`](video-clips/README.md) にあります．

## ダウンロードのしかた

ログインは不要です．Colab や手元の Python から，次のように取得できます．

```python
import urllib.request

BASE = "https://github.com/Ning-D/sports-analytics-intro/raw/main"
urllib.request.urlretrieve(f"{BASE}/video-clips/tennis/tennis_01.mp4", "tennis_01.mp4")
```

TrackNet の重みは Release に置いてあります．

```python
urllib.request.urlretrieve(
    "https://github.com/Ning-D/sports-analytics-intro/releases/download/weights-v1/tracknet_shuttle.zip",
    "tracknet_shuttle.zip")
```

## 動画の出典 / Video sources

どのクリップと写真も，公開されている映像から授業用に切り出した抜粋です（試合の抜粋 2 本は 4〜5 分，ラリーごとのクリップは 62 秒以内，そのほかは 30 秒以内．写真は映像の 1 フレーム）．

| ファイル | 内容 | 出典 |
|---|---|---|
| `video-clips/badminton/badminton_01.mp4`<br>`demo/demo_petronas.mp4`（同じ映像）<br>`video-clips/library/badminton/badminton_01/`（同じ映像） | PETRONAS Malaysia Open 2025（HSBC BWF World Tour Super 1000）男子シングルス準決勝，奈良岡功大 vs Anders Antonsen．5.3 秒 | [BWF TV](https://www.youtube.com/c/bwftv)（YouTube）の試合映像．[BFMD データセット](https://github.com/Ning-D/BFMD)の収録試合から切り出し |
| `demo/demo_all_petronas.mp4` | 上と同じ映像に，BFMD の注釈（選手の枠，姿勢，シャトルの軌跡，ショットの説明文）を重ねたもの | 同上 |
| `video-clips/badminton/badminton_match_01.mp4`<br>`video-clips/badminton/badminton_match_01.json` | 上と同じ試合（奈良岡功大 vs Anders Antonsen）の第 1 ゲームの一部．ラリー 6 本とリプレイを含む 4 分 40 秒（854×480）．JSON はラリーとリプレイの区間，コートの四隅，選手が走った距離（BFMD の注釈から計算） | BWF TV（YouTube）の試合映像「[PETRONAS Malaysia Open 2025 \| Kodai Naraoka (JPN) [8] vs Anders Antonsen (DEN) [2] \| SF](https://www.youtube.com/watch?v=Bxhh21Rsk0E)」の 14 分 35 秒目から 4 分 40 秒間．BFMD データセットの収録試合から切り出し |
| `video-clips/badminton/badminton_match_02.mp4`<br>`video-clips/badminton/badminton_match_02.json` | YONEX All England Open 2025（HSBC BWF World Tour Super 1000）男子シングルス決勝，石宇奇 vs 李佳豪（Lee Chia Hao）の第 1 ゲームの一部．ラリー 8 本とリプレイを含む 4 分 11 秒（854×480）．JSON は上と同じ形式 | BWF TV（YouTube）の試合映像「[YONEX All England Open 2025 \| Shi Yu Qi (CHN) [1] vs. Lee Chia Hao (TPE) \| F](https://www.youtube.com/watch?v=rie6e0WhOB8)」の 8 分 14 秒目から 4 分 11 秒間．BFMD データセットの収録試合から切り出し |
| `video-clips/badminton/match_01/rally_1.mp4`〜`rally_6.mp4`<br>`video-clips/badminton/match_01/rallies.json` | 奈良岡功大 vs Anders Antonsen の第 1 ゲームのラリー 6 本を，1 本ずつ切り出したもの（3.8〜61.6 秒，854×480）．リプレイやラリーの間の場面は含まない．JSON はラリーの長さ，打った回数，2 人が走った距離と道すじ（BFMD の注釈から計算） | 上の `badminton_match_01` と同じ試合映像（[YouTube](https://www.youtube.com/watch?v=Bxhh21Rsk0E)）の 14 分 38 秒目から 18 分 51 秒目までの間．各ラリーの始まりの時刻（秒）は JSON の `source_time` |
| `video-clips/badminton/match_02/rally_1.mp4`〜`rally_8.mp4`<br>`video-clips/badminton/match_02/rallies.json` | 石宇奇 vs 李佳豪（Lee Chia Hao）の第 1 ゲームのラリー 8 本を，1 本ずつ切り出したもの（4.5〜27.5 秒，854×480）．リプレイやラリーの間の場面は含まない．JSON は上と同じ形式（ラリー 8 は別のカメラで撮られているので，距離と道すじはなし） | 上の `badminton_match_02` と同じ試合映像（[YouTube](https://www.youtube.com/watch?v=rie6e0WhOB8)）の 8 分 17 秒目から 12 分 6 秒目までの間．各ラリーの始まりの時刻（秒）は JSON の `source_time` |
| `video-clips/badminton/three_rallies/rally_A.mp4`〜`rally_C.mp4`<br>`video-clips/badminton/three_rallies/rallies.json`<br>`video-clips/badminton/three_rallies/hook.jpg` | 石宇奇 vs 李佳豪（Lee Chia Hao）のラリー 3 本を，1 本ずつ切り出したもの（12.4 秒，12.0 秒，11.3 秒，854×480）．JSON は 2 人の選手の枠（BFMD の注釈）とコートの四隅．`hook.jpg` は 3 本のラリーのフレームを 1 枚ずつ並べた画像 | 上の `badminton_match_02` と同じ試合映像（[YouTube](https://www.youtube.com/watch?v=rie6e0WhOB8)）．ラリー A は 54 分 17 秒目（第 2 ゲーム），B は 23 分 3 秒目（第 1 ゲーム），C は 31 分 6 秒目（第 2 ゲーム）から |
| `video-clips/badminton/teleport/clip_1.mp4`〜`clip_12.mp4`<br>`video-clips/badminton/teleport/players.json`<br>`video-clips/badminton/teleport/hook.jpg` | 2025 年の BWF World Tour の男子シングルス 9 試合から選んだ，選手 24 人分のデータ．JSON は，AI（YOLO11n + ByteTrack）が追いかけた選手の足元の位置と，正解データ（BFMD の選手の枠の足元）．練習用の 12 人には，AI が一番速いと言った瞬間の前後 4 秒の映像（`clip_1.mp4`〜`clip_12.mp4`，854×480）がある．`hook.jpg` は `clip_1.mp4` の 1 フレーム | BWF TV（YouTube）の試合映像 9 本（表の下の一覧）．BFMD データセットの収録試合から切り出し．各選手の試合の動画と，ラリーの始まりの時刻（秒）は JSON の `video` と `source_time` |
| `video-clips/feint/` の `AF1072S.mp4`，`AF356D.mp4`，`AF62S.mp4`，`AF1200S.mp4`，`AF815D.mp4`<br>（同じ名前の `.jpg` も）<br>`video-clips/feint/hook.jpg` | アメリカンフットボール NFL 2025 シーズンの 5 つのプレー（AF1072：セインツ vs タイタンズ，AF356：ラムズ vs シーホークス，AF62：カーディナルス vs セインツ，AF1200：ファルコンズ vs セインツ，AF815：ライオンズ vs イーグルス）．`.jpg` は課題 3 で映像が止まるフレーム．`hook.jpg` は `AF815D.jpg` に ▼ をかいたもの | NFL（YouTube）の動画「[Top 100 Moves of the 2025 Season](https://www.youtube.com/watch?v=uioAcUziNjU)」の 17 分 51.6 秒〜17 分 54.1 秒（AF1072S），5 分 54.3 秒〜5 分 57.4 秒（AF356D），1 分 2.2 秒〜1 分 4.3 秒（AF62S），19 分 58.5 秒〜20 分 0.9 秒（AF1200S），13 分 32.5 秒〜13 分 36.5 秒（AF815D）（1920×1080 から 1280×720，25 フレーム/秒に） |
| `video-clips/feint/` の `AFB814D.mp4`<br>（同じ名前の `.jpg` も） | 1 つのプレー（AFB814：アメリカンフットボール NFL ファルコンズ vs ジャイアンツ）．`.jpg` は課題 3 で映像が止まるフレーム | Atlanta Falcons（YouTube）の動画「[Bijan Robinson: The Art of the Juke](https://www.youtube.com/watch?v=ilRRcUF8-7I)」の 13 分 32.8 秒〜13 分 35.8 秒（AFB814D）（1920×1080 から 1280×720，25 フレーム/秒に） |
| `video-clips/feint/` の `BB4D.mp4`<br>（同じ名前の `.jpg` も） | 1 つのプレー（BB4：バスケットボール NBA 2025–26 シーズン バックス vs 76ers）．`.jpg` は課題 3 で映像が止まるフレーム | NBA（YouTube）の動画「[Top 50 Handles of the 2025-26 NBA Season!](https://www.youtube.com/watch?v=fE1wiyrxWB8)」の 1.5 秒〜4.5 秒（BB4D）（1920×1080 から 1280×720，25 フレーム/秒に） |
| `video-clips/feint/feint.json`，`predict.html`，`tune.html` | 上の 7 つの場面の，ボールを持った選手の足元の位置（1 秒に 25 個）．AI（YOLO11x + ByteTrack）が追いかけた位置（ID のつなぎと，見失ったところのうめは，あとから直したもの）と，それを前後のフレームでならした正解データ．どれも映像が止まるフレームの画面の上の位置（カメラの動きを消した位置）を，選手の枠の高さで割ったもの．持球者，ボールを持っているフレーム，映像が止まるフレーム，場面の種類は，あとから映像を見て決めたもの．`predict.html` と `tune.html` は課題 3 のページのひな形（位置と映像はノートブックが入れる） | 上の映像から作ったもの |
| `video-clips/badminton/fps/smash_30.mp4`，`smash_10.mp4`，`smash_5.mp4`<br>`video-clips/badminton/fps/fps.json`，`hit.jpg`，`fps.html` | 石宇奇 vs 李佳豪（Lee Chia Hao）の第 1 ゲーム ラリー 22 の，李佳豪のスマッシュの前後 2 秒（854×480）．30 フレーム/秒の映像から 3 フレームに 1 フレーム，6 フレームに 1 フレームを残したものが 10 フレーム/秒と 5 フレーム/秒．JSON はシャトルの位置（BFMD の注釈）．`hit.jpg` は打った瞬間の 1 フレーム | 上の `badminton_match_02` と同じ試合映像（[YouTube](https://www.youtube.com/watch?v=rie6e0WhOB8)）の 18 分 29.9 秒目から 2 秒間 |
| `video-clips/badminton/represent/frame.jpg`<br>`video-clips/badminton/represent/represent.json`，`represent.html` | 同じラリーで，スマッシュを打ち返す石宇奇の 1 フレームの一部（640×360）．JSON は YOLO11x（枠），YOLO11x-pose（骨格），YOLO11x-seg（領域）の結果 | 同じ試合映像（[YouTube](https://www.youtube.com/watch?v=rie6e0WhOB8)）の 18 分 31.5 秒目の 1 フレーム |
| `video-clips/badminton/iou/frame.jpg`<br>`video-clips/badminton/iou/iou.json`，`iou.html` | 上の `represent/frame.jpg` と同じ 1 フレーム（640×360）．JSON は正解データの枠（BFMD の選手の枠の注釈）と YOLO11x の枠 | 同じ試合映像（[YouTube](https://www.youtube.com/watch?v=rie6e0WhOB8)）の 18 分 31.5 秒目の 1 フレーム |
| `video-clips/badminton/scale/frame.jpg`，`topdown.jpg`<br>`video-clips/badminton/scale/scale.json`，`scale.html` | 上の `three_rallies` のラリー B の 1 フレームと，それをコートの四隅で上から見た形にゆがめた画像．JSON は 1 m のものさしの画面の上の長さと，2 人の選手の 1 秒の道すじ（BFMD の注釈） | 同じ試合映像（[YouTube](https://www.youtube.com/watch?v=rie6e0WhOB8)）の 23 分 8.2 秒目の 1 フレーム |
| `video-clips/badminton/track/clip.mp4`<br>`video-clips/badminton/track/track.json`，`track.html` | PETRONAS Malaysia Open 2025（HSBC BWF World Tour Super 1000）男子シングルス決勝，石宇奇 vs Anders Antonsen の第 2 ゲーム ラリー 29 の 2.5 秒（854×480）．JSON は AI（YOLO11n + ByteTrack）の枠と ID と，正解データ（BFMD の選手の枠）と対応させた各選手の ID | BWF TV（YouTube）の試合映像「[PETRONAS Malaysia Open 2025 \| Shi Yu Qi (CHN) [1] vs Anders Antonsen (DEN) [2] \| F](https://www.youtube.com/watch?v=eKPtHLGFxLE)」の 41 分 18.8 秒目から 2.5 秒間．BFMD データセットの収録試合から切り出し |
| `video-clips/badminton/report/report.json` | 石宇奇 vs 李佳豪（Lee Chia Hao）の第 1 ゲームの全部のラリー（選手の枠がない 2 本をのぞく 36 本）の，2 人の選手の枠（BFMD の注釈．映像は入っていない） | 上の `badminton_match_02` と同じ試合（[YouTube](https://www.youtube.com/watch?v=rie6e0WhOB8)） |
| `video-clips/library/badminton/badminton_02/`〜`badminton_04/` | PETRONAS Malaysia Open 2025（HSBC BWF World Tour Super 1000）男子シングルス準決勝，奈良岡功大 vs Anders Antonsen のラリー 3 本（宿題のラリー A，B，C．15.1 秒，16.3 秒，14.2 秒，1280×720）．コートの四隅は BFMD のコートの注釈 | BWF TV（YouTube）の試合映像「[PETRONAS Malaysia Open 2025 \| Kodai Naraoka (JPN) [8] vs Anders Antonsen (DEN) [2] \| SF](https://www.youtube.com/watch?v=Bxhh21Rsk0E)」の 27 分 44.0 秒目，28 分 34.7 秒目，56 分 8.4 秒目から．BFMD データセットの収録試合から切り出し |
| `video-clips/rugby/crowd/D1.jpg`〜`D5.jpg`，`T1.jpg`〜`T5.jpg`<br>`video-clips/rugby/crowd/crowd.json`<br>`video-clips/rugby/crowd/game.html`，`pr.html`<br>`video-clips/rugby/crowd/hook.jpg` | ラグビーの試合のフレーム 10 枚（スクラム，ゴール前の人の山，ラック，遠くから写した画面．1280×720，D5 だけ 1280×640）．いまの課題で使うのは `D1.jpg` だけ（ほかの 9 枚は前の版で使ったもの）．JSON は `D1.jpg` の 21 人の枠の正解データと，AI（YOLO11l）が出した枠の候補．`game.html` は人を見つけるクリックのゲームのひな形（写真と枠はノートブックが入れる）．`pr.html` は 2 つの AI（同じ AI の設定ちがい）をくらべる体験のページのひな形．`hook.jpg` は `D1.jpg` を縮小したもの | World Rugby の YouTube の映像 4 本．D1〜D3，T1，T2：「[［フルマッチ］RWC 2015: 日本 対 南アフリカ](https://www.youtube.com/watch?v=LFy1r3nu-mU)」（ワールドラグビー 日本チャンネル）．T3：「[［フルマッチ］RWC 2019: ウルグアイ 対 フィジー](https://www.youtube.com/watch?v=DA-rXVgUFTg)」（同）．D4，T4，T5：「[Defenders Being Fooled by Sensational Dummies!](https://www.youtube.com/watch?v=O0_FuTQRyWE)」（World Rugby）．D5：「[Outstanding Dummy Passes - Rugby World Cup 2015](https://www.youtube.com/watch?v=Q6BZlfSoR5E)」（World Rugby）．各写真の時刻は JSON の `sources`（`&t=` の秒） |
| `video-clips/tennis/tennis_01.mp4`<br>`video-clips/library/tennis/tennis_01/`（同じ映像） | US Open 2013 男子シングルス決勝，Novak Djokovic vs Rafael Nadal の 54 本ラリーの一部．14 秒 | YouTube「[Novak Djokovic vs Rafael Nadal 54-shot rally \| US Open 2013 Final](https://www.youtube.com/watch?v=-jtV7IJP8NU)」（US Open Tennis Championships 公式チャンネル）の 25 秒目から 14 秒間 |
| `video-clips/library/tennis/tennis_02/`〜`tennis_04/` | Australian Open 2026 男子シングルス決勝，Carlos Alcaraz vs Novak Djokovic のラリー 3 本（宿題のラリー A，B，C．16 秒，9.6 秒，7 秒，1280×720，25 フレーム/秒）．A と B は手前が Djokovic，C は手前が Alcaraz | YouTube「[Carlos Alcaraz v Novak Djokovic Condensed Match \| Australian Open 2026 Final](https://www.youtube.com/watch?v=0Ya7tAgqqKM)」（Australian Open 公式チャンネル）の 464.6 秒目，483.4 秒目，905.9 秒目から |
| `video-clips/pickleball/pickleball_01.mp4`<br>`video-clips/library/pickleball/pickleball_01/`（最後の 0.4 秒の場面の切りかわりを除いたもの） | 2021 US Open Pickleball Championships 男子シングルス金メダル戦，Ben Johns vs Tyson McGuffin．14 秒 | YouTube「[Ben Johns vs Tyson McGuffin - 2021 US Open Men's Singles GOLD Highlights](https://www.youtube.com/watch?v=fJJxoKbU4ic)」（Pickleball Highlights チャンネル）の 185 秒目から 14 秒間 |
| `video-clips/pickleball/pickleball_02.mp4`<br>`video-clips/library/pickleball/pickleball_02/`（同じ映像） | 同じ試合の別のラリー．14 秒 | 同じ動画の 230 秒目から 14 秒間 |
| `video-clips/library/pickleball/pickleball_03/` | 同じ試合の別のラリー（宿題のラリー C．A と B は上の 2 本）．12.5 秒 | 同じ動画の 290 秒目から 12.5 秒間 |
| `video-clips/analyst/badminton/rally.mp4`，`hook.jpg`<br>`video-clips/analyst/badminton/rally.json`，`ai_tracks.json`，`ai_shuttle.json`，`ai_form.json`，`truth.json` | YONEX All England Open 2025 男子シングルス準決勝 石宇奇 vs 李詩灃 第 2 ゲームのラリー．9.6 秒（1280×720）．JSON はコートの四隅，AI の出力，検査に使う正解データ | BWF TV（YouTube）の試合映像「YONEX All England Open 2025 ｜ Shi Yu Qi (CHN) [1] vs. Li Shi Feng (CHN) [6] ｜ SF」の 31 分 47.1 秒目から 9.6 秒間（第 2 ゲーム．[BFMD データセット](https://github.com/Ning-D/BFMD)の収録試合から切り出し）（[YouTube](https://www.youtube.com/watch?v=wNAPckJigDo)） |
| `video-clips/analyst/form/`（`frames/f00.jpg`〜`f24.jpg`，`side.jpg`，`form.json`，`rig.json`，`rig.bin`，`gt_verts.bin`，`LICENSE_MHR.txt`） | テニスのサーブの素振り（ボールなし）の 25 フレームと，同じ瞬間を別のカメラで撮った 1 フレーム（640×640）．関節の 3D の正解データ，AI の出力，人体 Mesh | 映像と 3D の正解データ：[ASPset-510](https://archive.org/details/aspset510)（Aiden Nibali，Joshua Millward，Zhen He，Stuart Morgan．La Trobe University・Australian Institute of Sport，2021 年．論文：[doi.org/10.1016/j.imavis.2021.104196](https://doi.org/10.1016/j.imavis.2021.104196)）のクリップ 11ac-0061．ライセンスは [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/)<br>人体 Mesh：[MHR（Momentum Human Rig，Meta）](https://github.com/facebookresearch/MHR)．Apache License 2.0（文は `LICENSE_MHR.txt`）（作りかえあり） |
| `video-clips/annotation/rugby/rugby.mp4`（と `gt_m1.json`，`ai_m1.json`，`hook.jpg`，`m1_example.jpg`） | ラグビーワールドカップ 2015 日本 対 南アフリカの 14 秒（960×540）．JSON は AI の出力と，採点に使う正解データ（Claude が作成） | 「［フルマッチ］RWC 2015: 日本 対 南アフリカ」（ワールドラグビー 日本チャンネル（World Rugby の公式チャンネル））の 7259〜7273 秒（[YouTube](https://www.youtube.com/watch?v=LFy1r3nu-mU)） |
| `video-clips/annotation/badminton/rally.mp4`（と `gt_m2.json`，`ai_m2.json`，`hook.jpg`，`m2_example.jpg`） | バドミントンの 1 つのラリー，13 秒（1280×720）．JSON は AI の出力と，採点に使う正解データ（Claude が作成） | 「PETRONAS Malaysia Open 2025 / Kodai Naraoka (JPN) [8] vs Anders Antonsen (DEN) [2] / SF」（BWF TV）の 27:44〜27:58（[YouTube](https://www.youtube.com/watch?v=Bxhh21Rsk0E)） |
| `video-clips/annotation/tennis/m2.mp4`（と `gt_m2.json`，`ai_m2.json`） | テニスの 1 つのラリー，7 秒（1280×720，`video-clips/library/tennis/tennis_04` と同じ映像）．JSON は AI の出力と，採点に使う正解データ（Claude が作成） | 「Carlos Alcaraz v Novak Djokovic Condensed Match / Australian Open 2026 Final」（Australian Open 公式チャンネル）の 15:05〜15:12（[YouTube](https://www.youtube.com/watch?v=0Ya7tAgqqKM)） |
| `video-clips/annotation/pickleball/rally.mp4`（と `gt_m2.json`，`ai_m2.json`） | ピックルボールの 1 つのラリー，2.5 秒（1280×720，`video-clips/library/pickleball/pickleball_03` の一部）．JSON は AI の出力と，採点に使う正解データ（Claude が作成） | 「Ben Johns vs Tyson McGuffin - 2021 US Open Men's Singles GOLD Highlights」（Pickleball Highlights チャンネル）の 5:00〜5:02（[YouTube](https://www.youtube.com/watch?v=fJJxoKbU4ic)） |
| `video-clips/annotation/tennis/`（`r2.mp4`，`gt_m3.json`，`ai_m3.json`，`fx_m3.json`）と `hook.jpg`，`m3_example.jpg` | テニスの 1 つのラリー，約 9 秒（1280×720）．JSON は AI の出力と，採点に使う正解データ（Hit と Bounce は [E2E-Spot](https://github.com/jhong93/spot/tree/main/data/tennis) のテニスの注釈（もとは [Vid2Player](https://cs.stanford.edu/~haotianz/vid2player/)，MIT License）をもとに確かめたもの，ほかは Claude が作成） | 「US Open 2015 Men's Final: Roger Federer vs Novak Djokovic」の 2:07〜2:16（[YouTube](https://www.youtube.com/watch?v=634UMLDrVzc)） |
| `video-clips/annotation/soccer/`（`rally.mp4`，`gt_m3.json`，`ai_m3.json`，`fx_m3.json`） | サッカーの 1 つの攻め，3.8 秒（1280×720）．JSON は説明のために作った AI の区間と，採点に使う正解データ（Claude が作成） | 「【ハイライト】日本代表vsイングランド代表｜2026 3.31 ウェンブリー・スタジアム（イングランド）｜SAMURAI BLUE｜KIRIN WORLD CHALLENGE 2026」（JFATV）の 0:34.9〜0:38.7（[YouTube](https://www.youtube.com/watch?v=CfRznZf6RU8)）．1080p の画面から 1280×720 を，ボールに合わせて切りぬいた（縮小していない） |
| `video-clips/annotation/diving/`（`dive.mp4`，`gt_m3.json`，`ai_m3.json`，`fx_m3.json`） | 飛び込みの 1 本，3.5 秒（1280×720）．JSON は説明のために作った AI の印と区間，採点に使う正解データ（Claude が作成） | 「All points are over 100: the best dives of the season / Men's 10m Platform / Diving World Cup 2026」（World Aquatics）の 約 0:37.4〜0:40.9（[YouTube](https://www.youtube.com/watch?v=QS8aCaPDG4A)）．1080p を 1280×720 に縮小 |
| `video-clips/language/manga/` | L3 のマンガ動画（L4 Opening），9.8 秒（1280×720，音なし） | 「US Open 2015 Men's Final: Roger Federer vs Novak Djokovic」（[YouTube](https://www.youtube.com/watch?v=634UMLDrVzc)） の 2:07.2〜2:17.0．L3 の Mission 3（Round 1 テニス）の画面で，正解データの印から作ったマンガ動画（もとの映像は tennis と同じ） |
| `video-clips/language/tennis/` | テニス（L4 Mission 1 Level 1，Final），9.1 秒（1280×720，音なし） | 「US Open 2015 Men's Final: Roger Federer vs Novak Djokovic」（[YouTube](https://www.youtube.com/watch?v=634UMLDrVzc)） の 2:07.2〜2:16.3．L3 の Mission 3（Round 1 のラリー 2）と同じ映像 |
| `video-clips/language/dino/` | 恐竜のレース（L4 Mission 1 Level 2，Final），12.0 秒（1280×720，音なし） | 「鳥取・大山でティラノサウルスレース　日本海新聞」（Nihonkai Shimbun channel）（[YouTube](https://www.youtube.com/watch?v=Z8LXpfY7pVc)） の 1:25.5〜1:37.5．1080p を 1280×720 に縮小 |
| `video-clips/language/kids/` | プロ 1 人 対 小学生 100 人（L4 Mission 1 Level 3，Final），13.4 秒（1280×720，音なし） | 「サッカー日本代表の若きリーダー板倉滉vs100人の小学生　「スペインより圧を感じた」(2023年6月25日)」（ANNnewsCH）（[YouTube](https://www.youtube.com/watch?v=9RWnEJHFbc4)） の 0:25.0〜0:38.4．1080p を 1280×720 に縮小 |
| `video-clips/language/gk/` | PK とキーパー（L4 Mission 2 問 1，Mission 4），11.1 秒（1280×720，音なし） | 「Goalkeeper celebrates prematurely before penalty spins back into goal」（Guardian Football）（[YouTube](https://www.youtube.com/watch?v=lMQ-lwTi7WU)） の 0:05.0〜0:16.1．1080p の画面から，1440×810 を切りぬいて，1280×720 に縮小 |
| `video-clips/language/race/` | ゴール前のガッツポーズ（L4 Mission 2 問 2），8.6 秒（1280×720，音なし） | 「Oregon runner prematurely celebrates win, gets passed at finish line」（FOX Sports）（[YouTube](https://www.youtube.com/watch?v=vWa9iYYPYF4)） の 0:07.7〜0:16.3．720p の画面から，下のニュースの字幕が入らない範囲（1200×675）を切りぬいた．リプレイ 2 つ（正面，横）がつながっている |
| `video-clips/language/balls/` | 塔から落ちるボール（L4 Mission 2 問 3，Final），10.0 秒（1280×720，音なし） | 「CATCHING 100 TENNIS BALLS from 45m TOWER!」（How Ridiculous）（[YouTube](https://www.youtube.com/watch?v=SI4GieI_pSk)） の 約 5:58.8〜6:08.8．1080p を 1280×720 に縮小 |
| `video-clips/language/pingpong/` | ボールがたくさんの卓球（L4 Mission 2 問 4，Final），6.0 秒（1280×720，音なし） | 「Playing Table Tennis With 5 Balls simultaneously」（MJ Tafeltennis - Events）（[YouTube](https://www.youtube.com/watch?v=p1wdzcamfF0)） の 0:03.0〜0:09.0．720p のまま |
| `video-clips/language/dino2/` | 恐竜の卓球（L4 Mission 2 問 5），6.0 秒（1280×720，音なし） | 「恐竜が桶で？スリッパで？卓球できるの〜？？？」（REX JAPAN レックス君の日常）（[YouTube](https://www.youtube.com/watch?v=CW_zJh5t5pw)） の 1:53.3〜1:59.3．1080p を 1280×720 に縮小 |
| `video-clips/language/referee/` | シュートと審判（L4 Mission 2 問 6），6.6 秒（1280×720，音なし） | 「Referee accidentally blocks goal-bound shot in Mexican football match」（Guardian Football）（[YouTube](https://www.youtube.com/watch?v=qruhGfyKENc)） の 0:31.6〜0:38.2．動画の中のスロー再生の部分．1080p を 1280×720 に縮小 |
| `video-clips/language/air/` | バドミントンの練習（L4 Mission 2 問 7），8.2 秒（1280×720，音なし） | 「CE2M8V15 Court Shadows - Partner Directed」（BWF Development）（[YouTube](https://www.youtube.com/watch?v=Z11huGAjaVg)） の 0:07.0〜0:15.2．720p のまま |
| `video-clips/language/replay/` | ゴールとリプレイ（L4 Mission 2 問 8），12.4 秒（1280×720，音なし） | 「【ハイライト】日本代表vsイングランド代表｜2026 3.31 ウェンブリー・スタジアム（イングランド）｜SAMURAI BLUE｜KIRIN WORLD CHALLENGE 2026」（JFATV）（[YouTube](https://www.youtube.com/watch?v=CfRznZf6RU8)） の 約 0:34.5〜0:39.8，0:57.5〜1:00.4，1:03.6〜1:07.8．ゴールの場面と，そのあとに流れたリプレイ 2 つをつないだ（あいだの場面は切った）．1080p を 1280×720 に縮小 |
| `video-clips/language/dive/` | 飛び込み（L4 Mission 3 Round 1），3.5 秒（1280×720，音なし） | 「All points are over 100: the best dives of the season / Men's 10m Platform / Diving World Cup 2026」（World Aquatics）（[YouTube](https://www.youtube.com/watch?v=QS8aCaPDG4A)） の 約 0:37.4〜0:40.9．L3 の Mission 3（Round 3）と同じ映像 |
| `video-clips/language/dunk/` | ダンクシュート（L4 Mission 3 Round 2，Final），2.7 秒（1280×720，音なし） | 「【最高峰】渡邊雄太が"超ド級"のワンハンドダンクをブチ込み，観客を煽る！！ #バスケ #Bリーグ」（B.LEAGUE - Japan Professional Basketball League）（[YouTube](https://www.youtube.com/watch?v=BbGmaafld6A)） の 0:09.9〜0:12.6．1080p の画面から，1280×720 を切りぬいた（得点と時計の表示が入らない範囲） |
| `video-clips/language/goal/` | サッカーのシュート（L4 Mission 3 Round 3），3.8 秒（1280×720，音なし） | 「【ハイライト】日本代表vsイングランド代表｜2026 3.31 ウェンブリー・スタジアム（イングランド）｜SAMURAI BLUE｜KIRIN WORLD CHALLENGE 2026」（JFATV）（[YouTube](https://www.youtube.com/watch?v=CfRznZf6RU8)） の 約 0:34.6〜0:38.4．1080p の画面から，得点の表示が入らない範囲（1653×930）を切りぬいて，1280×720 に縮小 |
| `video-clips/simulation/opening/chance.mp4` | サッカーの 1 つの攻め（シュートをキーパーが止める），10.5 秒（1280×720，音なし） | 「【ハイライト】日本代表vsイングランド代表 / 2026 3.31 ウェンブリー・スタジアム（イングランド） / SAMURAI BLUE / KIRIN WORLD CHALLENGE 2026」（JFATV）の 2:16〜2:26（[YouTube](https://www.youtube.com/watch?v=CfRznZf6RU8)）．1080p を 1280×720 に縮小 |
| `video-clips/subtitle/ed_dialog_30s.mp4` | オープン映画『Elephants Dream』の，ドアの前の会話シーン．29 秒 | © 2006 Blender Foundation / Netherlands Media Art Institute / [www.elephantsdream.org](https://www.elephantsdream.org)．[CC BY 2.5](https://creativecommons.org/licenses/by/2.5/) |

`video-clips/badminton/teleport/` で使った試合（どれも BWF TV の YouTube の試合映像）：

- [PETRONAS Malaysia Open 2025 \| Shi Yu Qi (CHN) [1] vs Anders Antonsen (DEN) [2] \| F](https://www.youtube.com/watch?v=eKPtHLGFxLE)
- [PETRONAS Malaysia Open 2025 \| Shi Yu Qi (CHN) [1] vs Li Shi Feng (CHN) [7] \| SF](https://www.youtube.com/watch?v=TDn26B6iAjg)
- [PETRONAS Malaysia Open 2025 \| Kodai Naraoka (JPN) [8] vs Anders Antonsen (DEN) [2] \| SF](https://www.youtube.com/watch?v=Bxhh21Rsk0E)
- [KAPAL API Indonesia Open 2025 \| Chou Tien Chen (TPE) [6] vs. Kunlavut Vitidsarn (THA) [2] \| SF](https://www.youtube.com/watch?v=ISFs9Gku1LA)
- [KAPAL API Indonesia Open 2025 \| Shi Yu Qi (CHN) [1] vs. Anders Antonsen (DEN) [3] \| SF](https://www.youtube.com/watch?v=67HGajaYmUM)
- [YONEX All England Open 2025 \| Lee Chia Hao (TPE) vs. Alex Lanier (FRA) \| SF](https://www.youtube.com/watch?v=L7fSFiWnwRk)
- [VICTOR China Open 2025 \| Chou Tien Chen (TPE) [6] vs. Shi Yu Qi (CHN) [3] \| SF](https://www.youtube.com/watch?v=_lcVkJifJnA)
- [VICTOR China Open 2025 \| Wang Zheng Xing (CHN) vs. Anders Antonsen (DEN) [2] \| SF](https://www.youtube.com/watch?v=y-YPKEW5VUs)
- [VICTOR China Open 2025 \| Shi Yu Qi (CHN) [3] vs. Wang Zheng Xing (CHN) \| F](https://www.youtube.com/watch?v=voPcKnC2KgY)

BFMD データセットの論文："[BFMD: A Full-Match Badminton Dense Dataset for Dense Shot Captioning](https://openaccess.thecvf.com/content/CVPR2026W/CVsports/papers/Ding_BFMD_A_Full-Match_Badminton_Dense_Dataset_for_Dense_Shot_Captioning_CVPRW_2026_paper.pdf)"（CVSports @ CVPR 2026）．

## 利用について

- 試合映像の著作権は，各大会の主催者と映像の権利者にあります．ここにあるクリップと写真は，授業での説明と演習のために切り出した抜粋です（いちばん長いものは 4 分 40 秒）．授業・学習以外の目的での利用や再配布はしないでください．
- 『Elephants Dream』は CC BY 2.5 で公開されている作品です．利用するときは上の表のクレジットを表示してください．
- 権利者の方で掲載に問題がある場合は，このリポジトリの Issue でお知らせください．すぐに取り下げます．

The match footage belongs to the respective tournament organisers and rights holders. The clips and still frames here are excerpts (the longest is 4 min 40 s) cut for classroom explanation and exercises only; please do not reuse or redistribute them for other purposes. If you are a rights holder and would like a clip or frame removed, please open an issue and it will be taken down promptly.

## 追跡データと重み

- `video-clips/tracks/` の JSON は，授業の L2 の手順（選手は YOLO による検出と追跡，ボールは TrackNet）で各クリップを処理した結果です．L4 では，これをマウスで手直しします．
- `video-clips/library/<競技>/<名前>/ai_tracks.json` は，YOLO11n（人を見つける）と ByteTrack（追いかける）を，同じフォルダの映像の全部のフレームに走らせた結果です（`update_library.py` が作る．L1 知識 6 と同じ AI．正解データではありません）．`thumb.jpg` は同じ映像の 1 フレームです．
- `tracknet_shuttle.zip` の中身は，TrackNet のチェックポイント `best-epoch=25-val_loss=0.0173.ckpt`（136 MB）です．L2 のシャトル追跡で読み込みます．
