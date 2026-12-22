# annotation：L3「スポーツ AI アノテーション」のコードとデータ

ノートブック `Sports_L3_Annotation.ipynb` が，準備のセルで `files.txt` にあるファイルを全部ダウンロードします（30 ファイル，26.4 MB）．

| 場所 | 中身 |
|---|---|
| `code/l3.py` | ノートブックが読みこむ Python のコード（準備，Google ドライブへの保存，3 つの Mission の編集画面，レポート） |
| `code/l3score.py` | 採点の計算（編集画面の JavaScript と同じ計算） |
| `code/widgets/annotate.html` | 映像の上で直す編集画面：選手の枠とチームの色，ボール（シャトル）の位置と軌跡，テニスの Hit・Bounce・落下地点・得点者とマンガの効果．採点もこの中で行う |
| `code/widgets/_bridge.js` | 編集画面で直した結果を Python に送るコード |
| `hook.jpg` | はじめに見せる画像（3 つの Mission の，AI の本当のまちがい） |
| `m1_example.jpg`，`m2_example.jpg`，`m3_example.jpg` | Mission 1〜3 の説明の画像 |
| `rugby/rugby.mp4`，`meta.json` | ラグビーの 14 秒（960×540，30 フレーム/秒．座標は 1280×720） |
| `rugby/ai_m1.json` | AI（YOLO11n（人を見つける，640 px，確からしさ 0.4 以上）＋ ByteTrack（同じ人に同じ番号）＋ 胴の色の 2 グループ分け（チーム））の，そのままの出力 |
| `rugby/gt_m1.json` | 採点に使う正解データ：選手の枠とチーム（10 フレーム，132 人） |
| `badminton/rally.mp4`，`meta.json` | バドミントンの 1 つのラリー，13 秒（1280×720，25 フレーム/秒，337 フレーム） |
| `badminton/ai_m2.json` | Mission 2 Round 1．AI（TrackNet，L2 のノートブックと同じモデル）の，そのままの出力（見えないフレームは -1） |
| `badminton/gt_m2.json` | 採点に使う正解データ：全部のフレームの，ボールの位置（ぼけた像の両はし）．見えないフレームは -1，人やラケットと重なって位置を決められないフレームは "ign"（採点しない）（このラリーで見えないのは，シャトルが画面の上に出たときだけ）と，13 本の打球の区間 |
| `tennis/m2.mp4`，`meta.json` の `m2` | Mission 2 Round 2．テニスの 1 つのラリー，7 秒（1280×720，25 フレーム/秒，175 フレーム） |
| `tennis/ai_m2.json` | AI（WASB）の，そのままの出力（見えないフレームは -1） |
| `tennis/gt_m2.json` | 採点に使う正解データ：全部のフレームの，ボールの位置（ぼけた像の両はし）．見えないフレームは -1，人やラケットと重なって位置を決められないフレームは "ign"（採点しない）と，6 本の打球の区間（最初の区間はサーブのトス） |
| `pickleball/rally.mp4`，`meta.json` | Mission 2 Round 3．ピックルボールの 1 つのラリー，2.5 秒（1280×720，30 フレーム/秒，75 フレーム） |
| `pickleball/ai_m2.json` | AI（TrackNet．バドミントンで学習したモデルを，そのまま使った）の，そのままの出力（見えないフレームは -1） |
| `pickleball/gt_m2.json` | 採点に使う正解データ：全部のフレームの，ボールの位置（ぼけた像の両はし）．見えないフレームは -1，人やラケットと重なって位置を決められないフレームは "ign"（採点しない）と，3 本の打球の区間 |
| `tennis/r1.mp4`，`r2.mp4`，`r3.mp4`，`meta.json` | テニスの 3 つのラリー，それぞれ約 10 秒（1280×720，30 フレーム/秒） |
| `tennis/ai_m3.json` | AI の，そのままの出力：Hit と Bounce（WASB と，かんたんなルール），得点者（Qwen3-VL-8B-Instruct．たのんだ文と答えもある） |
| `tennis/gt_m3.json` | 採点に使う正解データ：Hit と Bounce のフレーム，最後の落下地点，得点者 |
| `tennis/fx_m3.json` | マンガの効果に使うデータ：ボールの位置，2 人の選手の位置，カメラの動き |

## 正解データ

- **`gt_m1.json`，`gt_m2.json`，`gt_m3.json` の落下地点と得点者**は，AI アシスタント（Claude）が映像を 1 フレームずつ見て作ったものです．人の専門家の注釈ではありません．得点者は，そのあとの得点の表示でも確かめました．
- **`gt_m3.json` の Hit と Bounce**は，[E2E-Spot](https://github.com/jhong93/spot/tree/main/data/tennis) のテニスの注釈（もとは [Vid2Player](https://cs.stanford.edu/~haotianz/vid2player/)，MIT License）をもとに，映像を 1 フレームずつ見て確かめ，時間を直したものです．
- 別の Claude が，答えを見ないで同じ作業をした結果とくらべて，ちがったところは映像で確かめ直しました．

## 出典

| ファイル | もとの動画 | 動画の中の時間 |
|---|---|---|
| `rugby/rugby.mp4` | ラグビーワールドカップ 2015 日本 対 南アフリカ：「［フルマッチ］RWC 2015: 日本 対 南アフリカ」（ワールドラグビー 日本チャンネル（World Rugby の公式チャンネル））の 7259〜7273 秒（[YouTube](https://www.youtube.com/watch?v=LFy1r3nu-mU)） | 120:59〜121:13 |
| `badminton/rally.mp4` | 「PETRONAS Malaysia Open 2025 / Kodai Naraoka (JPN) [8] vs Anders Antonsen (DEN) [2] / SF」（BWF TV）の 27:44〜27:58（[YouTube](https://www.youtube.com/watch?v=Bxhh21Rsk0E)） | 27:44〜27:58 |
| `tennis/m2.mp4` | 「Carlos Alcaraz v Novak Djokovic Condensed Match / Australian Open 2026 Final」（Australian Open 公式チャンネル）の 15:05〜15:12（[YouTube](https://www.youtube.com/watch?v=0Ya7tAgqqKM)）．課程のリポジトリの `video-clips/library/tennis/tennis_04` と同じ映像 | 15:05〜15:12 |
| `pickleball/rally.mp4` | 「Ben Johns vs Tyson McGuffin - 2021 US Open Men's Singles GOLD Highlights」（Pickleball Highlights チャンネル）の 5:00〜5:02（[YouTube](https://www.youtube.com/watch?v=fJJxoKbU4ic)）．課程のリポジトリの `video-clips/library/pickleball/pickleball_03` の一部 | 5:00〜5:02 |
| `tennis/r1.mp4` | テニス Round 1：「US Open 2015 Men's Final: Roger Federer vs Novak Djokovic」（[YouTube](https://www.youtube.com/watch?v=634UMLDrVzc)） | 113:50〜113:59 |
| `tennis/r2.mp4` | テニス Round 2：「US Open 2015 Men's Final: Roger Federer vs Novak Djokovic」（[YouTube](https://www.youtube.com/watch?v=634UMLDrVzc)） | 2:07〜2:16 |
| `tennis/r3.mp4` | テニス Round 3：「US Open 2015 Men's Final: Roger Federer vs Novak Djokovic」（[YouTube](https://www.youtube.com/watch?v=634UMLDrVzc)） | 85:46〜85:56 |

- ラグビーの映像は，60 フレーム/秒を 30 フレーム/秒にし，960×540 にしました．
- どの映像も音は入っていません．Mission 3 の効果音は，編集画面が計算で作った音です．
- `hook.jpg`，`m1_example.jpg`，`m2_example.jpg`，`m3_example.jpg` は，上の映像と，同じテニスの試合の別のラリーのフレームに，枠・線・文字・マンガの効果を重ねたものです．
- 描き文字（バシッ！，ポンッ！，POINT！）の形は，フォント [Dela Gothic One](https://fonts.google.com/specimen/Dela+Gothic+One) と [Potta One](https://fonts.google.com/specimen/Potta+One)（SIL Open Font License 1.1）から取り出したものです．
