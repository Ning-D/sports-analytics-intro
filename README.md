# sports-analytics-intro

授業「スポーツデータ分析入門」で使う素材の置き場です．
Colab ノートブック（Sports_L1〜L5）が，ここから動画・追跡データ・モデルの重みを直接ダウンロードします．

Teaching materials for the hands-on course "Introduction to Sports Data Analytics": short video clips, single-rally badminton clips, two longer badminton match excerpts, tracking results and model weights. The course's Colab notebooks download them from this repository. Sources of all videos are listed [below](#動画の出典--video-sources).

## 中身

| 場所 | 内容 | 使う回 |
|---|---|---|
| [`video-clips/badminton/`](video-clips/badminton)，[`pickleball/`](video-clips/pickleball)，[`tennis/`](video-clips/tennis) | 試合映像の短いクリップ 4 本（5〜14 秒，1280×720） | L1〜L5 |
| [`video-clips/badminton/match_01/`](video-clips/badminton/match_01)，[`match_02/`](video-clips/badminton/match_02) | バドミントンの試合のラリーを 1 本ずつ切り出したクリップ（6 本と 8 本，3.8〜61.6 秒，854×480．リプレイやラリーの間の場面は入れていない）と，ラリーの長さ・打った回数・2 人が走った距離と道すじ（JSON） | L1 |
| [`video-clips/badminton/`](video-clips/badminton) の `badminton_match_01`，`badminton_match_02` | バドミントンの試合の抜粋 2 本（4 分 40 秒と 4 分 11 秒，854×480）と，ラリーの区間などの情報（JSON） | L1（前の版） |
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

どのクリップも，公開されている映像から授業用に切り出した抜粋です（試合の抜粋 2 本は 4〜5 分，ラリーごとのクリップは 62 秒以内，そのほかは 30 秒以内）．

| ファイル | 内容 | 出典 |
|---|---|---|
| `video-clips/badminton/badminton_01.mp4`<br>`demo/demo_petronas.mp4`（同じ映像） | PETRONAS Malaysia Open 2025（HSBC BWF World Tour Super 1000）男子シングルス準決勝，奈良岡功大 vs Anders Antonsen．5.3 秒 | [BWF TV](https://www.youtube.com/c/bwftv)（YouTube）の試合映像．[BFMD データセット](https://github.com/Ning-D/BFMD)の収録試合から切り出し |
| `demo/demo_all_petronas.mp4` | 上と同じ映像に，BFMD の注釈（選手の枠，姿勢，シャトルの軌跡，ショットの説明文）を重ねたもの | 同上 |
| `video-clips/badminton/badminton_match_01.mp4`<br>`video-clips/badminton/badminton_match_01.json` | 上と同じ試合（奈良岡功大 vs Anders Antonsen）の第 1 ゲームの一部．ラリー 6 本とリプレイを含む 4 分 40 秒（854×480）．JSON はラリーとリプレイの区間，コートの四隅，選手が走った距離（BFMD の注釈から計算） | BWF TV（YouTube）の試合映像「[PETRONAS Malaysia Open 2025 \| Kodai Naraoka (JPN) [8] vs Anders Antonsen (DEN) [2] \| SF](https://www.youtube.com/watch?v=Bxhh21Rsk0E)」の 14 分 35 秒目から 4 分 40 秒間．BFMD データセットの収録試合から切り出し |
| `video-clips/badminton/badminton_match_02.mp4`<br>`video-clips/badminton/badminton_match_02.json` | YONEX All England Open 2025（HSBC BWF World Tour Super 1000）男子シングルス決勝，石宇奇 vs 李佳豪（Lee Chia Hao）の第 1 ゲームの一部．ラリー 8 本とリプレイを含む 4 分 11 秒（854×480）．JSON は上と同じ形式 | BWF TV（YouTube）の試合映像「[YONEX All England Open 2025 \| Shi Yu Qi (CHN) [1] vs. Lee Chia Hao (TPE) \| F](https://www.youtube.com/watch?v=rie6e0WhOB8)」の 8 分 14 秒目から 4 分 11 秒間．BFMD データセットの収録試合から切り出し |
| `video-clips/badminton/match_01/rally_1.mp4`〜`rally_6.mp4`<br>`video-clips/badminton/match_01/rallies.json` | 奈良岡功大 vs Anders Antonsen の第 1 ゲームのラリー 6 本を，1 本ずつ切り出したもの（3.8〜61.6 秒，854×480）．リプレイやラリーの間の場面は含まない．JSON はラリーの長さ，打った回数，2 人が走った距離と道すじ（BFMD の注釈から計算） | 上の `badminton_match_01` と同じ試合映像（[YouTube](https://www.youtube.com/watch?v=Bxhh21Rsk0E)）の 14 分 38 秒目から 18 分 51 秒目までの間．各ラリーの始まりの時刻（秒）は JSON の `source_time` |
| `video-clips/badminton/match_02/rally_1.mp4`〜`rally_8.mp4`<br>`video-clips/badminton/match_02/rallies.json` | 石宇奇 vs 李佳豪（Lee Chia Hao）の第 1 ゲームのラリー 8 本を，1 本ずつ切り出したもの（4.5〜27.5 秒，854×480）．リプレイやラリーの間の場面は含まない．JSON は上と同じ形式（ラリー 8 は別のカメラで撮られているので，距離と道すじはなし） | 上の `badminton_match_02` と同じ試合映像（[YouTube](https://www.youtube.com/watch?v=rie6e0WhOB8)）の 8 分 17 秒目から 12 分 6 秒目までの間．各ラリーの始まりの時刻（秒）は JSON の `source_time` |
| `video-clips/tennis/tennis_01.mp4` | US Open 2013 男子シングルス決勝，Novak Djokovic vs Rafael Nadal の 54 本ラリーの一部．14 秒 | YouTube「[Novak Djokovic vs Rafael Nadal 54-shot rally \| US Open 2013 Final](https://www.youtube.com/watch?v=-jtV7IJP8NU)」（US Open Tennis Championships 公式チャンネル）の 25 秒目から 14 秒間 |
| `video-clips/pickleball/pickleball_01.mp4` | 2021 US Open Pickleball Championships 男子シングルス金メダル戦，Ben Johns vs Tyson McGuffin．14 秒 | YouTube「[Ben Johns vs Tyson McGuffin - 2021 US Open Men's Singles GOLD Highlights](https://www.youtube.com/watch?v=fJJxoKbU4ic)」（Pickleball Highlights チャンネル）の 185 秒目から 14 秒間 |
| `video-clips/pickleball/pickleball_02.mp4` | 同じ試合の別のラリー．14 秒 | 同じ動画の 230 秒目から 14 秒間 |
| `video-clips/subtitle/ed_dialog_30s.mp4` | オープン映画『Elephants Dream』の，ドアの前の会話シーン．29 秒 | © 2006 Blender Foundation / Netherlands Media Art Institute / [www.elephantsdream.org](https://www.elephantsdream.org)．[CC BY 2.5](https://creativecommons.org/licenses/by/2.5/) |

BFMD データセットの論文："[BFMD: A Full-Match Badminton Dense Dataset for Dense Shot Captioning](https://openaccess.thecvf.com/content/CVPR2026W/CVsports/papers/Ding_BFMD_A_Full-Match_Badminton_Dense_Dataset_for_Dense_Shot_Captioning_CVPRW_2026_paper.pdf)"（CVSports @ CVPR 2026）．

## 利用について

- 試合映像の著作権は，各大会の主催者と映像の権利者にあります．ここにあるクリップは，授業での説明と演習のために切り出した抜粋です（いちばん長いものは 4 分 40 秒）．授業・学習以外の目的での利用や再配布はしないでください．
- 『Elephants Dream』は CC BY 2.5 で公開されている作品です．利用するときは上の表のクレジットを表示してください．
- 権利者の方で掲載に問題がある場合は，このリポジトリの Issue でお知らせください．すぐに取り下げます．

The match footage belongs to the respective tournament organisers and rights holders. The clips here are excerpts (the longest is 4 min 40 s) cut for classroom explanation and exercises only; please do not reuse or redistribute them for other purposes. If you are a rights holder and would like a clip removed, please open an issue and it will be taken down promptly.

## 追跡データと重み

- `video-clips/tracks/` の JSON は，授業の L2 の手順（選手は YOLO による検出と追跡，ボールは TrackNet）で各クリップを処理した結果です．L4 では，これをマウスで手直しします．
- `tracknet_shuttle.zip` の中身は，TrackNet のチェックポイント `best-epoch=25-val_loss=0.0173.ckpt`（136 MB）です．L2 のシャトル追跡で読み込みます．
