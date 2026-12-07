# 映像の置き場（L1〜L6 共通）

期末発表などで学生が選んで使う，切り出し済みの短い映像の置き場です．
どのノートブックも，このフォルダの `sports_clips.py` を読みこんで，同じやり方で映像を選び，読みこみ，結果を保存します．
映像の出典は，それぞれの `clip.json` と，リポジトリ直下の [README](../../README.md#動画の出典--video-sources) にあります．

## 中身

```
video-clips/library/
  catalog.json        映像の一覧（update_library.py が作る．手で書きかえない）
  sports_clips.py     ノートブックが読みこむ道具（選ぶ・読みこむ・保存する）
  update_library.py   先生用：映像を点検して，サムネイル・AI の追跡結果・catalog.json を作る
  court_picker.html   先生用：ブラウザで映像の上をクリックして，コートの四隅を取る
  <競技>/<名前>/
    clip.mp4          映像（.mp4 を 1 本．ファイルの名前は何でもよい）
    clip.json         題名・出典・コートの四隅など（先生が書く）
    thumb.jpg         サムネイル（update_library.py が作る）
    ai_tracks.json    AI（YOLO11n + ByteTrack）が出した，フレームごとの人の枠と ID（update_library.py が作る）
```

## 映像を足すとき

1. `<競技>/<名前>/` のフォルダを作って，映像を 1 本入れる．名前は半角の英数字と `_` `-` だけ（URL に使うため．例：`badminton/aeo2025_g2r05/`）．
2. `python update_library.py` を実行する．`clip.json` がなければひな形ができるので，`title` と `source` を書く．
   コートを使う回（L1 の発展，L3 など）で使う映像なら，`court_picker.html` で四隅を取って `court` に書く．
3. もう一度 `python update_library.py` を実行する．映像に問題があれば知らせる（下の「点検すること」）．
4. `_check/<名前>.jpg`（コミットされない）で，黄色の線が本物のコートの線に重なっているか確かめる．
5. リポジトリ直下の README の出典の表に 1 行足して，`git add` / `commit` / `push`．
   これだけで，その映像を使える回のノートブックのドロップダウンに出ます（ノートブックは書きかえなくてよい）．

AI の追跡には `ultralytics` が要ります（GPU があると速い．14 秒の映像で数秒）．映像を入れかえたときは，サムネイルと AI の追跡結果を自動で作りなおします．

### clip.json

| 項目 | | 内容 |
|---|---|---|
| `title` | 必須 | ドロップダウンに出す名前（例：「全英オープン 2025 決勝 第 2 ゲーム ラリー 5」） |
| `source` | 必須 | 出典（大会，映像の出どころ，何分何秒から何秒間）．学生が発表に書く |
| `source_url` | | 出典の URL |
| `court` | | コートの外側の線の四隅（ピクセル）`[[x, y], [x, y], [x, y], [x, y]]`．奥の左，奥の右，手前の右，手前の左（順がちがっても並べなおす） |
| `court_size` | | コートの大きさ `[横, 縦]`（m）．書かなければ競技の大きさ（`sports_clips.SPORTS`：バドミントン 6.10 × 13.40，テニス 10.97 × 23.77，ピックルボール 6.10 × 13.41） |
| `players_per_side` | | 片側の選手の数（シングルス 1，ダブルス 2．書かなければ 1） |
| `lessons` | | この映像を使う回（例：`["L1", "L3"]`．書かなければ全部の回） |
| `settings` | | 回ごとの設定（例：`{"L2": {"imgsz": 1280}}`．ノートブックは `clip.settings` で読む） |
| `note` | | 先生用のメモ（ノートブックには出ない） |

### 点検すること（update_library.py）

- 映像の形式：H.264（yuv420p）でないと，ブラウザや PowerPoint で再生できないことがある
- 長さ：60 秒まで
- 場面の切りかわり：1 つのカメラの場面だけにする（切りかわると，コートの上の位置がまちがう）
- カメラの動き：コートの四隅が 10 ピクセルより大きく動くと注意，25 ピクセルより大きいとコートの四隅を使わない（テニスの中継のように，カメラが選手を追う映像）
- コートの四隅の位置，`clip.json` の書きまちがい，同じ名前のフォルダ

## ノートブックでの使い方

```python
import urllib.request
urllib.request.urlretrieve("https://github.com/Ning-D/sports-analytics-intro/raw/main/video-clips/library/sports_clips.py", "sports_clips.py")
import sports_clips as sc

chooser = sc.choose(needs=["court"], lesson="L3")   # ドロップダウン（その回に要るデータがある映像だけ出る）
```

```python
clip = sc.load(chooser)     # 選んだ映像を読みこむ．FPS・解像度・長さは映像のファイルから読む
clip.video                  # 映像のファイル（clips/<名前>/ の中）
clip.fps, clip.width, clip.height, clip.frames, clip.seconds
clip.to_court(points)       # 画面の上の床の点（ピクセル）→ コートの上の位置（m）（court があるとき）
clip.ai_tracks()["boxes"]   # フレームごとの [[ID, x1, y1, x2, y2, 点数], ...]（ai_tracks があるとき）
clip.settings.get("L2", {}) # 回ごとの設定
clip.out("result.mp4")      # 結果の置き場所 results/<名前>/result.mp4
sc.save_figure(clip, fig, "paths")   # results/<名前>/paths.png
sc.download_results()                # results/ を zip にしてダウンロード
```

- `needs` に使えるもの：`court`（コートの四隅があって，カメラが動かない），`ai_tracks`（AI の追跡結果がある），`singles`（片側 1 人）
- 映像ごとに `clips/<名前>/` と `results/<名前>/` を使うので，映像を切りかえても前の映像のデータは使われません．
  手元のファイルの大きさが一覧とちがうとき（先生が映像を入れかえたとき，ダウンロードが途中で切れたとき）は，自動でダウンロードしなおします．
- 授業の課題の映像（正解データと自動テストがあるもの）は，ここには入れません．ここの映像には正解データも採点もありません．

## いまある映像

| 名前 | 内容 | コートの四隅 |
|---|---|---|
| `badminton/badminton_01` | PETRONAS Malaysia Open 2025 男子シングルス準決勝（5.3 秒） | あり（BFMD のコートの注釈） |
| `tennis/tennis_01` | US Open 2013 男子シングルス決勝（14 秒） | なし（カメラが動く） |
| `pickleball/pickleball_01` | 2021 US Open Pickleball 男子シングルス金メダル戦 ラリー 1（13.6 秒） | あり |
| `pickleball/pickleball_02` | 同じ試合のラリー 2（14 秒） | あり |

4 本とも，`video-clips/badminton/`，`tennis/`，`pickleball/` にある映像と同じものです（`pickleball_01` は最後の 0.4 秒の場面の切りかわりを除いたもの）．
