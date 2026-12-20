# analyst：L3「スポーツアナリストの仕事」の部品とデータ

ノートブック `Sports_L3_Analyst.ipynb` が，最初のセルで `files.txt` にあるファイルを全部ダウンロードします（42 ファイル，6.5 MB）．

| 場所 | 中身 |
|---|---|
| `code/l3.py` | ノートブックが読みこむ Python の部品（AI のレポート，検査，図，レポート作り） |
| `code/widgets/annotator.html` | 映像の上で直す部品：選手の枠と ID，シャトルの位置，打った瞬間，フレームを選ぶ，結果を重ねて見る |
| `code/widgets/pose3d.html` | 関節（2D）を直す，人体 Mesh を合わせる，3D で回して見る，2 台のカメラの写真で直す部品 |
| `code/widgets/_bridge.js` | 部品で直した結果を Python に送る部分 |
| `badminton/rally.mp4`，`rally.json` | バドミントンの 1 ラリー（9.6 秒，1280×720，30 フレーム/秒）と，コートの四隅など |
| `badminton/ai_tracks.json` | AI（YOLO11n + ByteTrack（imgsz 640，classes=[0]））が見つけた人の枠と ID（全部のフレーム．そのままの出力） |
| `badminton/ai_shuttle.json` | AI（TrackNet（リポジトリの weights-v1 の重み））が見つけたシャトルの位置（そのままの出力）と，そこから決めた「打った瞬間」 |
| `badminton/ai_form.json` | AI（HMR 2.0，YOLO11m-pose）が出した，スマッシュの瞬間の選手の関節（2D と 3D）と角度（そのままの出力） |
| `badminton/truth.json` | 検査に使う正解データ：選手の枠と打った瞬間は BFMD の人の注釈．シャトルは確かめたフレームだけ（下の注意） |
| `badminton/hook.jpg` | はじめに見せる画像（ラリーの 1 フレームに AI の結果を重ねたもの） |
| `form/frames/f00.jpg`〜`f24.jpg` | テニスのサーブの素振り（ボールなし）を，カメラ 1 で撮った 25 フレーム（640×640，50 フレーム/秒） |
| `form/side.jpg` | ラケットがいちばん高く上がった瞬間を，もう 1 台のカメラ（カメラ 2）で撮ったフレーム |
| `form/form.json` | 2 台のカメラの情報，関節の正解データ（3D），AI（YOLO11m-pose，HMR 2.0）の出力 |
| `form/rig.json`，`rig.bin`，`gt_verts.bin` | 人体 Mesh（4,899 頂点）と，正解の関節に合わせた Mesh |

## 出典

| ファイル | 出典 |
|---|---|
| `badminton/rally.mp4`，`hook.jpg` | BWF TV（YouTube）の試合映像「YONEX All England Open 2025 ｜ Shi Yu Qi (CHN) [1] vs. Li Shi Feng (CHN) [6] ｜ SF」の 31 分 47.1 秒目から 9.6 秒間（第 2 ゲーム．[BFMD データセット](https://github.com/Ning-D/BFMD)の収録試合から切り出し）（[YouTube](https://www.youtube.com/watch?v=wNAPckJigDo)） |
| `badminton/truth.json` | boxes：BFMD の人手の枠（Label Studio，1 フレームごと）．hits：BFMD の人手の注釈（hit_inferred）．hits の seen：Claude が拡大した画像で，ラケットに当たるのを見たフレーム（人手の注釈ではない．frame との差は -2〜0 フレーム，平均 -1.0）．shuttle：Claude が拡大した画像を 1 フレームずつ見て決めた位置（人手の注釈ではない）．書いてあるフレームだけ確かめてある．null = 画面の中に見えない． |
| `badminton/ai_tracks.json`，`ai_shuttle.json`，`ai_form.json` | 上の映像に AI を走らせた，そのままの出力（正解データではありません） |
| `form/frames/`，`form/side.jpg`，`form/form.json` のカメラの情報と `gt` | [ASPset-510](https://archive.org/details/aspset510)（Aiden Nibali，Joshua Millward，Zhen He，Stuart Morgan．La Trobe University・Australian Institute of Sport，2021 年．論文：[doi.org/10.1016/j.imavis.2021.104196](https://doi.org/10.1016/j.imavis.2021.104196)）のクリップ 11ac-0061．ライセンスは [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/)．4K の映像から，選手のまわりの 640×640 を切り出しました |
| `form/form.json` の `contact` | ラケットがいちばん高く上がったフレーム．AI アシスタント（Claude）が映像を見て決めたもので，人の注釈ではありません |
| `form/form.json` の `ai2d`，`ai3d` | 上の映像に AI（YOLO11m-pose，HMR 2.0）を走らせた，そのままの出力．3D は関節の回転と位置だけで，人体モデルのデータは入っていません |
| `form/rig.json`，`rig.bin`，`gt_verts.bin` | [MHR（Momentum Human Rig，Meta）](https://github.com/facebookresearch/MHR)．Apache License 2.0（文は `LICENSE_MHR.txt`）．**変更あり（Modified）**：LOD 3 の Mesh を 24 関節・T 姿勢に作りかえ，骨の長さを変えました．`gt_verts.bin` は，それを正解の関節に合わせたもの（体の表面を測ったものではありません．つま先の向きは Claude が映像を見て決めました） |
| `code/` | この授業のために作ったもの |
