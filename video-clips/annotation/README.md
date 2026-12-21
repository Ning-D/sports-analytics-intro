# annotation：L3「スポーツ AI アノテーション」のコードとデータ

ノートブック `Sports_L3_Annotation.ipynb` が，準備のセルで `files.txt` にあるファイルを全部ダウンロードします（21 ファイル，8.0 MB）．

| 場所 | 中身 |
|---|---|
| `code/l3.py` | ノートブックが読みこむ Python のコード（準備，Google ドライブへの保存，3 つの Mission の編集画面，レポート） |
| `code/l3score.py` | 採点の計算（編集画面の JavaScript と同じ計算） |
| `code/widgets/annotate.html` | 映像の上で直す編集画面：選手の枠とチームの色，球の位置・見える/見えない・持っている人，動作の時間軸．採点もこの中で行う |
| `code/widgets/_bridge.js` | 編集画面で直した結果を Python に送るコード |
| `hook.jpg` | はじめに見せる画像（3 つの Mission の，AI の本当のまちがい） |
| `m1_example.jpg`，`m2_example.jpg` | Mission 1，2 の説明の画像（枠をたす・消す・色を直す，球と持っている人のつけ方） |
| `m3_example.jpg`，`m3_stills.jpg` | Mission 3 の説明の画像（A・B・R の例，シュートのふりと本当のシュートの 1 枚ずつ） |
| `rugby/rugby.mp4`，`meta.json` | ラグビーの 14 秒（960×540，30 フレーム/秒．座標は 1280×720） |
| `rugby/ai_m1.json` | AI（YOLO11n（人を見つける，640 px，確からしさ 0.4 以上）＋ ByteTrack（同じ人に同じ番号）＋ 胴の色の 2 グループ分け（チーム））の，そのままの出力 |
| `rugby/ai_m2.json` | AI（YOLO11x（sports ball，1920 px，確からしさ 0.25 以上）＋「球にいちばん近い人が持っている」（見えないときは 1 秒まで前の人））の，そのままの出力 |
| `rugby/gt_m1.json`，`gt_m2.json` | 採点に使う正解データ：選手の枠とチーム（10 フレーム，132 人），球（29 フレーム） |
| `feint/soccer.mp4`，`basket1.mp4`，`basket2.mp4`，`badminton.mp4` | フェイントの 4 つの映像（1280×800） |
| `feint/ai_m3.json` | AI（Qwen/Qwen3-VL-8B-Instruct）が答えた動作の，そのままの出力と，たのんだ文 |
| `feint/gt_m3.json` | 採点に使う正解データ：A（見せた動作）・B（実際に行った動作）・R（相手の反応）の，始まりと終わり（許す幅つき）と，だれか |

**正解データ（`gt_m1.json`，`gt_m2.json`，`gt_m3.json`）は，AI アシスタント（Claude）が映像を 1 フレームずつ見て作ったものです．人の専門家の注釈ではありません．** 別の Claude が，答えを見ないで同じ作業をした結果とくらべて，ちがったところは映像で確かめ直しました．

## 出典

| ファイル | もとの動画 | 動画の中の時間 |
|---|---|---|
| `rugby/rugby.mp4` | ラグビーワールドカップ 2015 日本 対 南アフリカ：「［フルマッチ］RWC 2015: 日本 対 南アフリカ」（ワールドラグビー 日本チャンネル（World Rugby の公式チャンネル））の 7259〜7273 秒（[YouTube](https://www.youtube.com/watch?v=LFy1r3nu-mU)） | 7259〜7273 秒 |
| `feint/soccer.mp4` | ① サッカー：「Legendary No Touch Skills in Football」（SportsHD，[YouTube](https://www.youtube.com/watch?v=KnayYn1nNHA)） | 8.60〜12.76 秒 |
| `feint/basket1.mp4` | ② バスケットボール 1：「NBA fakes but they get increasingly more bamboozling」（CoshReport，[YouTube](https://www.youtube.com/watch?v=N9gDCuZyjZc)） | 67.13〜69.97 秒 |
| `feint/basket2.mp4` | ③ バスケットボール 2：「NBA fakes but they get increasingly more bamboozling」（CoshReport，[YouTube](https://www.youtube.com/watch?v=N9gDCuZyjZc)） | 338.55〜341.99 秒 |
| `feint/badminton.mp4` | ④ バドミントン：「QF / WS / Ratchanok INTANON (THA) [5] vs. Nozomi OKUHARA (JPN) [4] / BWF 2019」（BWF TV，[YouTube](https://www.youtube.com/watch?v=kNDlL8wg-88)） | 2198.24〜2201.16 秒 |

- フェイントの映像は，見やすいように，画面の一部を切りぬいて 1280×800 に大きくしました．
- ラグビーの映像は，60 フレーム/秒を 30 フレーム/秒にし，960×540 にしました．
- どの映像も音は入っていません．
- `hook.jpg`，`m1_example.jpg`，`m2_example.jpg`，`m3_example.jpg`，`m3_stills.jpg` は，上の映像のフレームに，枠や文字を重ねたものです．
