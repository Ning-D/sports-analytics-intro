# language：L4「スポーツ映像と言語 AI」のコードとデータ

ノートブック `Sports_L4_VideoLanguage.ipynb` が，準備のセルで `files.txt` にあるファイルを全部ダウンロードします（69 ファイル，49.8 MB）．
AI のモデル（Qwen/Qwen3-VL-4B-Instruct）は，ここには置いていません．ノートブックが Hugging Face からダウンロードします．

| 場所 | 中身 |
|---|---|
| `code/l4.py` | ノートブックが読みこむ Python のコード（準備，Google ドライブへの保存，Opening・Mission 1〜4・Final の画面，まとめ） |
| `code/l4vlm.py` | AI（Qwen/Qwen3-VL-4B-Instruct）を読みこんで，画像と質問をわたすコード |
| `code/widgets/language.html`，`common.js`，`mode_*.js` | 画面（チャット，クイズ，映像の編集，フレームえらび，実況の字幕） |
| `code/widgets/_bridge.js` | 画面の注文を Python に送り，答えを受け取るコード |
| `data/m2.json` | Mission 2 のクイズ 8 問（質問，選ぶ答え，正解，正解の理由） |
| `data/final.json` | Final で選べる映像の一覧 |
| `data/prerun.json` | 先生が前もって同じ AI を動かしたときの答え（64 個．CPU，float32，2026-12-23）．GPU がないときに，画面がこれを使う |
| `hook.jpg`，`m1_example.jpg`〜`m4_example.jpg`，`final_example.jpg` | ノートブックの説明の画像（本物の画面の写し） |
| `manga/`（`clip.mp4`，`thumb.jpg`，`meta.json`） | L3 のマンガ動画．9.8 秒（1280×720，30 フレーム/秒）．使う場所：Opening |
| `tennis/`（`clip.mp4`，`thumb.jpg`，`meta.json`） | テニス．9.1 秒（1280×720，30 フレーム/秒）．使う場所：Mission 1 Level 1，Final |
| `dino/`（`clip.mp4`，`thumb.jpg`，`meta.json`） | 恐竜のレース．12.0 秒（1280×720，29.97 フレーム/秒）．使う場所：Mission 1 Level 2，Final |
| `kids/`（`clip.mp4`，`thumb.jpg`，`meta.json`） | プロ 1 人 対 小学生 100 人．13.4 秒（1280×720，29.97 フレーム/秒）．使う場所：Mission 1 Level 3，Final |
| `gk/`（`clip.mp4`，`thumb.jpg`，`meta.json`，`grid.jpg`） | PK とキーパー．11.1 秒（1280×720，25 フレーム/秒）．使う場所：Mission 2 問 1，Mission 4 |
| `race/`（`clip.mp4`，`thumb.jpg`，`meta.json`） | ゴール前のガッツポーズ．8.6 秒（1280×720，29.97 フレーム/秒）．使う場所：Mission 2 問 2 |
| `balls/`（`clip.mp4`，`thumb.jpg`，`meta.json`） | 塔から落ちるボール．10.0 秒（1280×720，25 フレーム/秒）．使う場所：Mission 2 問 3，Final |
| `pingpong/`（`clip.mp4`，`thumb.jpg`，`meta.json`） | ボールがたくさんの卓球．6.0 秒（1280×720，30 フレーム/秒）．使う場所：Mission 2 問 4，Final |
| `dino2/`（`clip.mp4`，`thumb.jpg`，`meta.json`） | 恐竜の卓球．6.0 秒（1280×720，30 フレーム/秒）．使う場所：Mission 2 問 5 |
| `referee/`（`clip.mp4`，`thumb.jpg`，`meta.json`） | シュートと審判．6.6 秒（1280×720，25 フレーム/秒）．使う場所：Mission 2 問 6 |
| `air/`（`clip.mp4`，`thumb.jpg`，`meta.json`） | バドミントンの練習．8.2 秒（1280×720，25 フレーム/秒）．使う場所：Mission 2 問 7 |
| `replay/`（`clip.mp4`，`thumb.jpg`，`meta.json`） | ゴールとリプレイ．12.4 秒（1280×720，29.97 フレーム/秒）．使う場所：Mission 2 問 8 |
| `dive/`（`clip.mp4`，`thumb.jpg`，`meta.json`，`sprite.jpg`） | 飛び込み．3.5 秒（1280×720，29.97 フレーム/秒）．使う場所：Mission 3 Round 1 |
| `dunk/`（`clip.mp4`，`thumb.jpg`，`meta.json`，`sprite.jpg`） | ダンクシュート．2.7 秒（1280×720，30 フレーム/秒）．使う場所：Mission 3 Round 2，Final |
| `goal/`（`clip.mp4`，`thumb.jpg`，`meta.json`，`sprite.jpg`） | サッカーのシュート．3.8 秒（1280×720，29.97 フレーム/秒）．使う場所：Mission 3 Round 3 |

- `clip.mp4` は，どれも 1280×720，音なしです．`thumb.jpg` は同じ映像の 1 フレーム，`meta.json` は出典・長さ・できごとの時間です．
- `sprite.jpg` は，Mission 3 の編集画面で使う，映像のフレームを 2 枚に 1 枚ならべた画像です．`grid.jpg` は，Mission 4 の 32 枚の候補です．
- `manga/clip.mp4` は，L3 の Mission 3（テニス）の編集画面で，正解データの印からマンガの効果をつけた映像を録画したものです．

## 正解データ

- **`data/m2.json` の正解**，**`meta.json` の `event`**（Mission 3 の「ダンクの瞬間」「ボールがゴールに入る瞬間」），**`gk/meta.json` の `grid.event`**（Mission 4 の証拠のフレーム：ボールがゴールの中に映っているフレーム）は，AI アシスタント（Claude）が映像を 1 フレームずつ見て決めたものです．人の専門家の注釈ではありません．
- 別の Claude が，答えを見ないで映像だけを見て同じ質問に答え，クイズ 8 問は全部同じ答えになりました．できごとの時間は，その結果に合わせて直しました．
- 問 6（シュートと審判）は，ボールが審判の足に軽く当たる場面で，いちばん見分けにくい問題です．
- Mission 3 の正しい答えは，編集のしかたから計算します（`code/l4.py` の `_truth3`）．

## AI の答え

- 画面に出る AI の答えは，ノートブックの中の GPU で，その場で作ったものです．
- `data/prerun.json` は，同じモデルを先生の手元（CPU，float32）で動かした答えで，GPU がないときだけ使います．Colab の T4 GPU（float16）の答えとは，言葉が少しちがうことがあります．

## 出典

| ファイル | もとの動画 | 動画の中の時間 | 加工 |
|---|---|---|---|
| `manga/clip.mp4` | 「US Open 2015 Men's Final: Roger Federer vs Novak Djokovic」（[YouTube](https://www.youtube.com/watch?v=634UMLDrVzc)） | 2:07.2〜2:17.0 | L3 の Mission 3（Round 1 テニス）の画面で，正解データの印から作ったマンガ動画（もとの映像は tennis と同じ） |
| `tennis/clip.mp4` | 「US Open 2015 Men's Final: Roger Federer vs Novak Djokovic」（[YouTube](https://www.youtube.com/watch?v=634UMLDrVzc)） | 2:07.2〜2:16.3 | L3 の Mission 3（Round 1 のラリー 2）と同じ映像 |
| `dino/clip.mp4` | 「鳥取・大山でティラノサウルスレース　日本海新聞」（Nihonkai Shimbun channel）（[YouTube](https://www.youtube.com/watch?v=Z8LXpfY7pVc)） | 1:25.5〜1:37.5 | 1080p を 1280×720 に縮小 |
| `kids/clip.mp4` | 「サッカー日本代表の若きリーダー板倉滉vs100人の小学生　「スペインより圧を感じた」(2023年6月25日)」（ANNnewsCH）（[YouTube](https://www.youtube.com/watch?v=9RWnEJHFbc4)） | 0:25.0〜0:38.4 | 1080p を 1280×720 に縮小 |
| `gk/clip.mp4` | 「Goalkeeper celebrates prematurely before penalty spins back into goal」（Guardian Football）（[YouTube](https://www.youtube.com/watch?v=lMQ-lwTi7WU)） | 0:05.0〜0:16.1 | 1080p の画面から，1440×810 を切りぬいて，1280×720 に縮小 |
| `race/clip.mp4` | 「Oregon runner prematurely celebrates win, gets passed at finish line」（FOX Sports）（[YouTube](https://www.youtube.com/watch?v=vWa9iYYPYF4)） | 0:07.7〜0:16.3 | 720p の画面から，下のニュースの字幕が入らない範囲（1200×675）を切りぬいた．リプレイ 2 つ（正面，横）がつながっている |
| `balls/clip.mp4` | 「CATCHING 100 TENNIS BALLS from 45m TOWER!」（How Ridiculous）（[YouTube](https://www.youtube.com/watch?v=SI4GieI_pSk)） | 約 5:58.8〜6:08.8 | 1080p を 1280×720 に縮小 |
| `pingpong/clip.mp4` | 「Playing Table Tennis With 5 Balls simultaneously」（MJ Tafeltennis - Events）（[YouTube](https://www.youtube.com/watch?v=p1wdzcamfF0)） | 0:03.0〜0:09.0 | 720p のまま |
| `dino2/clip.mp4` | 「恐竜が桶で？スリッパで？卓球できるの〜？？？」（REX JAPAN レックス君の日常）（[YouTube](https://www.youtube.com/watch?v=CW_zJh5t5pw)） | 1:53.3〜1:59.3 | 1080p を 1280×720 に縮小 |
| `referee/clip.mp4` | 「Referee accidentally blocks goal-bound shot in Mexican football match」（Guardian Football）（[YouTube](https://www.youtube.com/watch?v=qruhGfyKENc)） | 0:31.6〜0:38.2 | 動画の中のスロー再生の部分．1080p を 1280×720 に縮小 |
| `air/clip.mp4` | 「CE2M8V15 Court Shadows - Partner Directed」（BWF Development）（[YouTube](https://www.youtube.com/watch?v=Z11huGAjaVg)） | 0:07.0〜0:15.2 | 720p のまま |
| `replay/clip.mp4` | 「【ハイライト】日本代表vsイングランド代表｜2026 3.31 ウェンブリー・スタジアム（イングランド）｜SAMURAI BLUE｜KIRIN WORLD CHALLENGE 2026」（JFATV）（[YouTube](https://www.youtube.com/watch?v=CfRznZf6RU8)） | 約 0:34.5〜0:39.8，0:57.5〜1:00.4，1:03.6〜1:07.8 | ゴールの場面と，そのあとに流れたリプレイ 2 つをつないだ（あいだの場面は切った）．1080p を 1280×720 に縮小 |
| `dive/clip.mp4` | 「All points are over 100: the best dives of the season / Men's 10m Platform / Diving World Cup 2026」（World Aquatics）（[YouTube](https://www.youtube.com/watch?v=QS8aCaPDG4A)） | 約 0:37.4〜0:40.9 | L3 の Mission 3（Round 3）と同じ映像 |
| `dunk/clip.mp4` | 「【最高峰】渡邊雄太が"超ド級"のワンハンドダンクをブチ込み，観客を煽る！！ #バスケ #Bリーグ」（B.LEAGUE - Japan Professional Basketball League）（[YouTube](https://www.youtube.com/watch?v=BbGmaafld6A)） | 0:09.9〜0:12.6 | 1080p の画面から，1280×720 を切りぬいた（得点と時計の表示が入らない範囲） |
| `goal/clip.mp4` | 「【ハイライト】日本代表vsイングランド代表｜2026 3.31 ウェンブリー・スタジアム（イングランド）｜SAMURAI BLUE｜KIRIN WORLD CHALLENGE 2026」（JFATV）（[YouTube](https://www.youtube.com/watch?v=CfRznZf6RU8)） | 約 0:34.6〜0:38.4 | 1080p の画面から，得点の表示が入らない範囲（1653×930）を切りぬいて，1280×720 に縮小 |

- どの映像も，YouTube で公開されている動画の一部を，授業の説明のために短く切り出したものです．音は入っていません．
- 動画の題の句読点は，この授業の書き方（，．）に直して書いています．`meta.json` の `title` は，もとのままです．
- 説明の画像（`hook.jpg` など）は，上の映像のフレームが入った画面の写しです．
