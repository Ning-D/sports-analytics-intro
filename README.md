# sports-analytics-intro

授業「スポーツデータ分析入門」で使う素材の置き場です．
Colab ノートブック（Sports_L1〜L5）が，ここから動画・写真・追跡データ・モデルの重みを直接ダウンロードします．

Teaching materials for the hands-on course "Introduction to Sports Data Analytics": short video clips, single-rally badminton clips, two longer badminton match excerpts, still frames from rugby matches, tracking results and model weights. The course's Colab notebooks download them from this repository. Sources of all videos and frames are listed [below](#動画の出典--video-sources).

## 中身

| 場所 | 内容 | 使う回 |
|---|---|---|
| [`video-clips/badminton/`](video-clips/badminton)，[`pickleball/`](video-clips/pickleball)，[`tennis/`](video-clips/tennis) | 試合映像の短いクリップ 4 本（5〜14 秒，1280×720） | L1〜L5 |
| [`video-clips/badminton/match_01/`](video-clips/badminton/match_01)，[`match_02/`](video-clips/badminton/match_02) | バドミントンの試合のラリーを 1 本ずつ切り出したクリップ（6 本と 8 本，3.8〜61.6 秒，854×480．リプレイやラリーの間の場面は入れていない）と，ラリーの長さ・打った回数・2 人が走った距離と道すじ（JSON） | L1（前の版） |
| [`video-clips/badminton/`](video-clips/badminton) の `badminton_match_01`，`badminton_match_02` | バドミントンの試合の抜粋 2 本（4 分 40 秒と 4 分 11 秒，854×480）と，ラリーの区間などの情報（JSON） | L1（前の版） |
| [`video-clips/badminton/three_rallies/`](video-clips/badminton/three_rallies) | バドミントンの試合のラリー 3 本（11〜13 秒，854×480）と，2 人の選手の枠とコートの四隅（JSON），3 本の 1 コマを並べた画像 | L1 課題 1 |
| [`video-clips/rugby/crowd/`](video-clips/rugby/crowd) | ラグビーの試合の 1 コマ 10 枚（1280×720．いまの課題で使うのは `D1.jpg` だけ）と，`D1.jpg` の人の枠の正解データ・AI（YOLO11l）が出した枠の候補（JSON），人を見つけるクリックのゲーム（`game.html`） | L1 課題 2 |
| [`video-clips/badminton/teleport/`](video-clips/badminton/teleport) | バドミントンのラリーの短い映像 12 本（4 秒，854×480）と，選手 24 人の足元の位置（AI が追いかけた位置と正解データ，JSON） | L1 課題 3 |
| [`video-clips/tracks/`](video-clips/tracks) | 各クリップの選手・ボールの追跡結果（JSON） | L4 |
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

どのクリップと写真も，公開されている映像から授業用に切り出した抜粋です（試合の抜粋 2 本は 4〜5 分，ラリーごとのクリップは 62 秒以内，そのほかは 30 秒以内．写真は映像の 1 コマ）．

| ファイル | 内容 | 出典 |
|---|---|---|
| `video-clips/badminton/badminton_01.mp4`<br>`demo/demo_petronas.mp4`（同じ映像） | PETRONAS Malaysia Open 2025（HSBC BWF World Tour Super 1000）男子シングルス準決勝，奈良岡功大 vs Anders Antonsen．5.3 秒 | [BWF TV](https://www.youtube.com/c/bwftv)（YouTube）の試合映像．[BFMD データセット](https://github.com/Ning-D/BFMD)の収録試合から切り出し |
| `demo/demo_all_petronas.mp4` | 上と同じ映像に，BFMD の注釈（選手の枠，姿勢，シャトルの軌跡，ショットの説明文）を重ねたもの | 同上 |
| `video-clips/badminton/badminton_match_01.mp4`<br>`video-clips/badminton/badminton_match_01.json` | 上と同じ試合（奈良岡功大 vs Anders Antonsen）の第 1 ゲームの一部．ラリー 6 本とリプレイを含む 4 分 40 秒（854×480）．JSON はラリーとリプレイの区間，コートの四隅，選手が走った距離（BFMD の注釈から計算） | BWF TV（YouTube）の試合映像「[PETRONAS Malaysia Open 2025 \| Kodai Naraoka (JPN) [8] vs Anders Antonsen (DEN) [2] \| SF](https://www.youtube.com/watch?v=Bxhh21Rsk0E)」の 14 分 35 秒目から 4 分 40 秒間．BFMD データセットの収録試合から切り出し |
| `video-clips/badminton/badminton_match_02.mp4`<br>`video-clips/badminton/badminton_match_02.json` | YONEX All England Open 2025（HSBC BWF World Tour Super 1000）男子シングルス決勝，石宇奇 vs 李佳豪（Lee Chia Hao）の第 1 ゲームの一部．ラリー 8 本とリプレイを含む 4 分 11 秒（854×480）．JSON は上と同じ形式 | BWF TV（YouTube）の試合映像「[YONEX All England Open 2025 \| Shi Yu Qi (CHN) [1] vs. Lee Chia Hao (TPE) \| F](https://www.youtube.com/watch?v=rie6e0WhOB8)」の 8 分 14 秒目から 4 分 11 秒間．BFMD データセットの収録試合から切り出し |
| `video-clips/badminton/match_01/rally_1.mp4`〜`rally_6.mp4`<br>`video-clips/badminton/match_01/rallies.json` | 奈良岡功大 vs Anders Antonsen の第 1 ゲームのラリー 6 本を，1 本ずつ切り出したもの（3.8〜61.6 秒，854×480）．リプレイやラリーの間の場面は含まない．JSON はラリーの長さ，打った回数，2 人が走った距離と道すじ（BFMD の注釈から計算） | 上の `badminton_match_01` と同じ試合映像（[YouTube](https://www.youtube.com/watch?v=Bxhh21Rsk0E)）の 14 分 38 秒目から 18 分 51 秒目までの間．各ラリーの始まりの時刻（秒）は JSON の `source_time` |
| `video-clips/badminton/match_02/rally_1.mp4`〜`rally_8.mp4`<br>`video-clips/badminton/match_02/rallies.json` | 石宇奇 vs 李佳豪（Lee Chia Hao）の第 1 ゲームのラリー 8 本を，1 本ずつ切り出したもの（4.5〜27.5 秒，854×480）．リプレイやラリーの間の場面は含まない．JSON は上と同じ形式（ラリー 8 は別のカメラで撮られているので，距離と道すじはなし） | 上の `badminton_match_02` と同じ試合映像（[YouTube](https://www.youtube.com/watch?v=rie6e0WhOB8)）の 8 分 17 秒目から 12 分 6 秒目までの間．各ラリーの始まりの時刻（秒）は JSON の `source_time` |
| `video-clips/badminton/three_rallies/rally_A.mp4`〜`rally_C.mp4`<br>`video-clips/badminton/three_rallies/rallies.json`<br>`video-clips/badminton/three_rallies/hook.jpg` | 石宇奇 vs 李佳豪（Lee Chia Hao）のラリー 3 本を，1 本ずつ切り出したもの（12.4 秒，12.0 秒，11.3 秒，854×480）．JSON は 2 人の選手の枠（BFMD の注釈）とコートの四隅．`hook.jpg` は 3 本の 1 コマを並べた画像 | 上の `badminton_match_02` と同じ試合映像（[YouTube](https://www.youtube.com/watch?v=rie6e0WhOB8)）．ラリー A は 54 分 17 秒目（第 2 ゲーム），B は 23 分 3 秒目（第 1 ゲーム），C は 31 分 6 秒目（第 2 ゲーム）から |
| `video-clips/badminton/teleport/clip_1.mp4`〜`clip_12.mp4`<br>`video-clips/badminton/teleport/players.json`<br>`video-clips/badminton/teleport/hook.jpg` | 2025 年の BWF World Tour の男子シングルス 9 試合から選んだ，選手 24 人分のデータ．JSON は，AI（YOLO11n + ByteTrack）が追いかけた選手の足元の位置と，正解データ（BFMD の選手の枠の足元）．練習用の 12 人には，AI が一番速いと言った瞬間の前後 4 秒の映像（`clip_1.mp4`〜`clip_12.mp4`，854×480）がある．`hook.jpg` は `clip_1.mp4` の 1 コマ | BWF TV（YouTube）の試合映像 9 本（表の下の一覧）．BFMD データセットの収録試合から切り出し．各選手の試合の動画と，ラリーの始まりの時刻（秒）は JSON の `video` と `source_time` |
| `video-clips/rugby/crowd/D1.jpg`〜`D5.jpg`，`T1.jpg`〜`T5.jpg`<br>`video-clips/rugby/crowd/crowd.json`<br>`video-clips/rugby/crowd/game.html`<br>`video-clips/rugby/crowd/hook.jpg` | ラグビーの試合の 1 コマ 10 枚（スクラム，ゴール前の人の山，ラック，遠くから写した画面．1280×720，D5 だけ 1280×640）．いまの課題で使うのは `D1.jpg` だけ（ほかの 9 枚は前の版で使ったもの）．JSON は `D1.jpg` の 21 人の枠の正解データと，AI（YOLO11l）が出した枠の候補．`game.html` は人を見つけるクリックのゲームのひな形（写真と枠はノートブックが入れる）．`hook.jpg` は `D1.jpg` を縮小したもの | World Rugby の YouTube の映像 4 本．D1〜D3，T1，T2：「[［フルマッチ］RWC 2015: 日本 対 南アフリカ](https://www.youtube.com/watch?v=LFy1r3nu-mU)」（ワールドラグビー 日本チャンネル）．T3：「[［フルマッチ］RWC 2019: ウルグアイ 対 フィジー](https://www.youtube.com/watch?v=DA-rXVgUFTg)」（同）．D4，T4，T5：「[Defenders Being Fooled by Sensational Dummies!](https://www.youtube.com/watch?v=O0_FuTQRyWE)」（World Rugby）．D5：「[Outstanding Dummy Passes - Rugby World Cup 2015](https://www.youtube.com/watch?v=Q6BZlfSoR5E)」（World Rugby）．各写真の時刻は JSON の `sources`（`&t=` の秒） |
| `video-clips/tennis/tennis_01.mp4` | US Open 2013 男子シングルス決勝，Novak Djokovic vs Rafael Nadal の 54 本ラリーの一部．14 秒 | YouTube「[Novak Djokovic vs Rafael Nadal 54-shot rally \| US Open 2013 Final](https://www.youtube.com/watch?v=-jtV7IJP8NU)」（US Open Tennis Championships 公式チャンネル）の 25 秒目から 14 秒間 |
| `video-clips/pickleball/pickleball_01.mp4` | 2021 US Open Pickleball Championships 男子シングルス金メダル戦，Ben Johns vs Tyson McGuffin．14 秒 | YouTube「[Ben Johns vs Tyson McGuffin - 2021 US Open Men's Singles GOLD Highlights](https://www.youtube.com/watch?v=fJJxoKbU4ic)」（Pickleball Highlights チャンネル）の 185 秒目から 14 秒間 |
| `video-clips/pickleball/pickleball_02.mp4` | 同じ試合の別のラリー．14 秒 | 同じ動画の 230 秒目から 14 秒間 |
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
- `tracknet_shuttle.zip` の中身は，TrackNet のチェックポイント `best-epoch=25-val_loss=0.0173.ckpt`（136 MB）です．L2 のシャトル追跡で読み込みます．
