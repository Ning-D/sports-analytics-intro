# simulation：L5「もしも，あなたが選手だったら？」のコードとデータ

ノートブック `Sports_L5_Simulation.ipynb` が，準備のセルで `files.txt` にあるファイルを全部ダウンロードします（14 ファイル，2.9 MB）．

| 場所 | 中身 |
|---|---|
| `code/l5.py` | ノートブックが読みこむ Python のコード（準備，Google ドライブへの保存，オープニングと 3 つの Mission の画面，まとめ） |
| `code/l5model.py` | シミュレーションのモデルの Python 版（保存した結果の点数を計算し直すのに使う．画面の JavaScript と同じ計算） |
| `code/widgets/sim_core.js` | シミュレーションのモデル（パスが通る確率，シュートが入る確率，チャンスの地図（Mission 3 の画面の黄色い地図），Mission 3 の選手の動き） |
| `code/widgets/sim_draw.js` | 絵をかくコード（上から，テレビのカメラ，選手の視点，360°．外のライブラリは使わない） |
| `code/widgets/sim_ui.js`，`sim.html` | 画面（ボタン，キーボード，マウス，結果の表） |
| `code/widgets/_bridge.js` | 画面の結果を Python に送るコード |
| `data/scenes.json` | Mission 1 の場面 18 こ（パスがよい場面 12，シュート 3，ドリブル 3）と，Mission 2 の場面 2 こ．位置はメートル（ピッチ 105 × 68，原点はまん中，+x が攻めるゴール） |
| `opening/chance.mp4`，`meta.json` | オープニングの映像，10.5 秒（1280×720，29.97 フレーム/秒，音なし）と，その出典 |
| `hook.jpg`，`m1_example.jpg`，`m2_example.jpg`，`m3_example.jpg` | ノートブックの説明の画像（どれも，この授業のシミュレーションの画面） |

## シミュレーションについて

- 授業用に，かんたんにしたモデルです．本物の試合のデータから作った数字ではありません．
- 画面に出る確率と点数は，どれも，このモデルがその場で計算したものです．
- パスが通る確率は「どちらが先にボールに着くか」（W. Spearman ほか，MIT Sloan Sports Analytics Conference 2017），チャンスの地図は，ピッチコントロールと OBSO（W. Spearman, "Beyond Expected Goals", 2018）の考え方を，かんたんにしたものです．
- Mission 1 の場面は，乱数で作ったたくさんの場面から，「判断できる時間の間，いちばんよい手が変わらない」ものだけを残しました．Mission 2 の Round 1 の 1 回目の結果（シュートは入る，パスは失敗する）は，そうなる乱数をえらんであります．

## 学生の結果のファイル

結果は，学生の Google ドライブの `マイドライブ/sports-analytics-intro/L5_simulation.json` に入ります．Mission 1 の判断は，1 つずつ，このファイルの `"log"` に入ります（全員の位置，えらんだ手，かかった時間，結果）．次の回（L6）のノートブックが，このファイルを読みます．

## 出典

| ファイル | もとの動画 | 動画の中の時間 |
|---|---|---|
| `opening/chance.mp4` | 「【ハイライト】日本代表vsイングランド代表 / 2026 3.31 ウェンブリー・スタジアム（イングランド） / SAMURAI BLUE / KIRIN WORLD CHALLENGE 2026」（JFATV）の 2:16〜2:26（[YouTube](https://www.youtube.com/watch?v=CfRznZf6RU8)）．ハイライト映像から，日本の 13 番がドリブルで入ってシュートし，キーパーに止められる場面を切り出した（音はない） | 2:16〜2:26 |
