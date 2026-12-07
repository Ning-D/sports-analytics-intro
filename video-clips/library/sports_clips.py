# -*- coding: utf-8 -*-
"""スポーツデータ分析入門（Colab ノートブック L1〜L6）で共通に使う，映像の選択・読みこみ・結果の保存の道具．

先生が用意した短い映像（このフォルダの <競技>/<映像の名前>/）から 1 本を選んで使う．
    import sports_clips as sc
    chooser = sc.choose(needs=["court"])   # ドロップダウンで選ぶ（needs：その回に必要なデータ．court，ai_tracks，singles）
    clip = sc.load(chooser)                # 選んだ映像を読みこむ．FPS，解像度，長さは映像のファイルから読む
    clip.video                             # 映像のファイル（clips/<名前>/ の中）
    clip.to_court(points)                  # 画面の上の床の点（ピクセル）→ コートの上の位置（m）．コートの四隅があるときだけ
    clip.ai_tracks()                       # AI（YOLO11n + ByteTrack）が出した，フレームごとの人の枠と ID（あるときだけ）
    sc.save_figure(clip, fig, "paths")     # results/<名前>/paths.png に保存
    sc.download_results()                  # results/ を zip にしてダウンロード（期末発表用）
同じ試合のラリーをくらべるとき（clip.json に match と rally を書いた映像）：
    chooser = sc.choose_match(needs=["court"])   # 競技と試合を選ぶ（同じ試合のラリーが 2 本以上あるものだけ）
    match = sc.load_match(chooser)               # その試合のラリーを全部読みこむ．match.clips は Clip のリスト（clip.rally が A，B，C …）
    sc.save_figure(match, fig, "distance")       # results/<試合の名前>/distance.png に保存
映像ごとに別のフォルダ（clips/<名前>/，results/<名前>/）を使い，映像のデータはすべて Clip に入れて渡す．
映像を切りかえても，前の映像のデータ（追跡の結果，コートの四隅など）が使われることはない．
手元のファイルの大きさが一覧とちがうとき（先生が映像を入れかえたときなど）は，自動でダウンロードしなおす．
映像の一覧（catalog.json）は先生のスクリプト update_library.py が作る．
"""
import html
import json
import os
import shutil
import subprocess
import sys
import urllib.request
import zipfile

import cv2
import numpy as np

LIBRARY = "https://github.com/Ning-D/sports-analytics-intro/raw/main/video-clips/library"   # ノートブックから変えられる
CLIPS_DIR = "clips"          # ダウンロードした映像とデータ（映像ごとのフォルダ）
RESULTS_DIR = "results"      # 分析の結果（映像ごとのフォルダ）

# 競技ごとのコートの大きさ（外側の線，横 × 縦，m）と，選手がいる範囲（コートの外へ何 m まで．横，後ろ）
SPORTS = {
    "badminton": dict(name="バドミントン", size=(6.10, 13.40), margin=(1.5, 2.0)),
    "tennis": dict(name="テニス", size=(10.97, 23.77), margin=(3.5, 6.0)),
    "pickleball": dict(name="ピックルボール", size=(6.10, 13.41), margin=(3.0, 4.0)),
}
NEEDS = {"court": "コートの四隅", "ai_tracks": "AI の追跡結果", "singles": "シングルス（片側 1 人）"}
FONT_URL = "https://github.com/google/fonts/raw/main/ofl/bizudpgothic/BIZUDPGothic-Regular.ttf"


# ───────────────────────── ダウンロード ─────────────────────────
def _fetch(rel, local, size=None, refresh=False):
    """LIBRARY/rel を local に置く．手元にあって大きさが合えば，そのまま使う（途中で切れたファイルは使わない）"""
    if refresh or not os.path.exists(local) or (size is not None and os.path.getsize(local) != size):
        os.makedirs(os.path.dirname(local) or ".", exist_ok=True)
        part = local + ".part"
        urllib.request.urlretrieve(f"{LIBRARY}/{rel}", part)
        os.replace(part, local)
    return local


def catalog(refresh=True):
    """映像の一覧（先生が update_library.py で作ったもの）．refresh=True なら毎回新しく読む"""
    local = os.path.join(CLIPS_DIR, "catalog.json")
    try:
        _fetch("catalog.json", local, refresh=refresh)
    except OSError as e:
        raise RuntimeError(f"映像の一覧を読めませんでした（インターネットにつながっているか確かめよう）：{e}") from None
    return json.load(open(local, encoding="utf-8"))


def _entries(needs=(), sports=None, lesson=None, refresh=True):
    bad = [n for n in needs if n not in NEEDS]
    if bad:
        raise ValueError(f"needs に使えるのは {list(NEEDS)} です：{bad}")
    out = []
    for c in catalog(refresh)["clips"]:
        if not all(c["has"].get(n) for n in needs):
            continue
        if sports and c["sport"] not in sports:
            continue
        if lesson and c.get("lessons") and lesson not in c["lessons"]:
            continue
        out.append(c)
    return out


def use_japanese_font():
    """グラフに日本語を書く字（BIZ UDPGothic）を用意する（もうあれば何もしない）"""
    import matplotlib.pyplot as plt
    from matplotlib import font_manager
    if "BIZ UDPGothic" not in {f.name for f in font_manager.fontManager.ttflist}:
        if not os.path.exists("font.ttf"):
            urllib.request.urlretrieve(FONT_URL, "font.ttf")
        font_manager.fontManager.addfont("font.ttf")
    plt.rcParams["font.family"] = "BIZ UDPGothic"


# ───────────────────────── 選ぶ ─────────────────────────
def label(c):
    return f"{SPORTS.get(c['sport'], {}).get('name', c['sport'])}｜{c['title']}（{c['seconds']:.1f} 秒）"


def _info_html(c):
    has = "，".join(f"{v} {'あり' if c['has'].get(k) else 'なし'}" for k, v in NEEDS.items() if k != "singles")
    src = html.escape(c.get("source", ""))
    if c.get("source_url"):
        src += f'（<a href="{html.escape(c["source_url"])}" target="_blank">リンク</a>）'
    return (f'<div style="font-size:16px; line-height:1.6; padding-left:12px">'
            f'<b style="font-size:17px">{html.escape(c["title"])}</b><br>'
            f'長さ {c["seconds"]:.1f} 秒，{c["fps"]:g} フレーム/秒，{c["size"][0]}×{c["size"][1]}<br>{has}<br>'
            f'<span style="color:#555">出典：{src}</span></div>')


class _Plain:
    """ipywidgets がないときの代わり（value に映像の名前を入れて使う）"""
    def __init__(self, value):
        self.value = value


def choose(needs=(), sports=None, lesson=None):
    """ドロップダウンを出す．選んだ映像の名前は .value に入る（次のセルの load() で読みこむ）"""
    items = _entries(needs, sports, lesson)
    if not items:
        print("この回で使える映像がまだありません（先生に知らせよう）")
        return None
    from IPython.display import HTML, display
    try:
        import ipywidgets as w
    except ImportError:
        print("映像の一覧（load(\"名前\") で読みこめます）：")
        for c in items:
            print(f"  {c['id']:20s} {label(c)}")
        return _Plain(items[0]["id"])
    by_id = {c["id"]: c for c in items}
    dd = w.Dropdown(options=[(label(c), c["id"]) for c in items], value=items[0]["id"], description="映像：",
                    layout=w.Layout(width="760px"), style={"description_width": "initial"})
    dd.add_class("sc-pick")
    thumb = w.Image(format="jpeg", layout=w.Layout(width="400px"))
    info = w.HTML()

    def show(change=None):
        c = by_id[dd.value]
        try:
            local = os.path.join(CLIPS_DIR, c["id"], c["thumb"])
            thumb.value = open(_fetch(f"{c['folder']}/{c['thumb']}", local, c["bytes"].get("thumb")), "rb").read()
        except OSError:
            pass
        info.value = _info_html(c)

    dd.observe(show, names="value")
    show()
    display(HTML("<style>.sc-pick select, .sc-pick label, .sc-pick option {font-size: 16px !important}</style>"
                 f'<div style="font-size:16px">先生が用意した映像が {len(items)} 本あります．選んだら，次のセルを実行しよう．</div>'))
    display(w.VBox([dd, w.HBox([thumb, info])]))
    return dd


def load(choice, refresh=False, preview=True):
    """choose() のドロップダウン（または映像の名前）の映像を読みこんで Clip を返す"""
    cid = getattr(choice, "value", choice)
    found = [c for c in catalog(refresh=not os.path.exists(os.path.join(CLIPS_DIR, "catalog.json")))["clips"] if c["id"] == cid]
    if not found:
        found = [c for c in catalog(refresh=True)["clips"] if c["id"] == cid]
    if not found:
        raise ValueError(f"映像 {cid!r} は一覧にありません")
    clip = Clip(found[0], refresh=refresh)
    clip.info()
    if preview:
        clip.preview()
    return clip


# ───────────────────────── 映像 1 本 ─────────────────────────
class Clip:
    """先生が用意した映像 1 本．FPS・解像度・フレームの数は映像のファイルから読む（一覧の値は使わない）"""

    def __init__(self, entry, refresh=False):
        self.entry = entry
        self.id, self.sport, self.title = entry["id"], entry["sport"], entry["title"]
        self.sport_name = SPORTS.get(self.sport, {}).get("name", self.sport)
        self.source, self.source_url = entry.get("source", ""), entry.get("source_url", "")
        self.folder = os.path.join(CLIPS_DIR, self.id)
        self.results = os.path.join(RESULTS_DIR, self.id)
        self.video = _fetch(f"{entry['folder']}/{entry['video']}", os.path.join(self.folder, entry["video"]),
                            entry["bytes"].get("video"), refresh)
        cap = cv2.VideoCapture(self.video)
        self.fps = float(cap.get(cv2.CAP_PROP_FPS) or 0)
        self.frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        self.width, self.height = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        cap.release()
        if not self.fps or not self.frames:
            raise RuntimeError(f"映像 {self.video} を読めませんでした")
        self.seconds = self.frames / self.fps
        if abs(self.frames - entry["frames"]) > 1 or [self.width, self.height] != list(entry["size"]):
            print(f"注意：映像のファイル（{self.frames} フレーム，{self.width}×{self.height}）が一覧"
                  f"（{entry['frames']} フレーム，{entry['size'][0]}×{entry['size'][1]}）とちがいます．load(..., refresh=True) で読みなおそう")
        self.court_size = tuple(entry.get("court_size") or SPORTS.get(self.sport, {}).get("size", (0, 0)))
        self.margin = tuple(SPORTS.get(self.sport, {}).get("margin", (1.0, 1.0)))
        self.corners = entry.get("court") if entry["has"].get("court") else None
        self.players_per_side = entry.get("players_per_side", 1)
        self.match, self.rally = entry.get("match"), entry.get("rally")      # 同じ試合のラリーのまとまりと，その中の名前（A，B，C …）
        self.settings = entry.get("settings") or {}
        self.H = self.H_inv = None
        if self.corners:
            W, L = self.court_size
            rect = np.float32([[0, 0], [W, 0], [W, L], [0, L]])
            self.H = cv2.getPerspectiveTransform(np.float32(self.corners), rect)
            self.H_inv = cv2.getPerspectiveTransform(rect, np.float32(self.corners))
        self._tracks = None

    def __repr__(self):
        return f"<Clip {self.id}: {self.sport_name}，{self.seconds:.1f} 秒，{self.fps:g} フレーム/秒，{self.width}×{self.height}>"

    def info(self):
        """映像の情報を出す（ファイルから読んだ値）"""
        print(f"{self.sport_name}｜{self.title}")
        print(f"  FPS（1 秒のフレームの数）：{self.fps:.2f} フレーム/秒")
        print(f"  解像度：{self.width}×{self.height} ピクセル")
        print(f"  長さ：{self.seconds:.1f} 秒（{self.frames} フレーム）")
        print(f"  コートの四隅：{'あり（先生が用意）' if self.corners else 'なし'}，"
              f"AI の追跡結果：{'あり（YOLO11n + ByteTrack）' if self.entry.get('ai_tracks') else 'なし'}")
        print(f"  出典：{self.source}" + (f"　{self.source_url}" if self.source_url else ""))

    def frame(self, index):
        """index フレーム目の画像（RGB）"""
        cap = cv2.VideoCapture(self.video)
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(index))
        ok, img = cap.read()
        cap.release()
        if not ok:
            raise IndexError(f"{index} フレーム目を読めませんでした（全部で {self.frames} フレーム）")
        return cv2.cvtColor(img, cv2.COLOR_BGR2RGB)

    def times(self, per_second=10):
        """1 秒に per_second 回の時刻（秒）と，そのときのフレームの番号のリスト [(秒, フレーム), ...]"""
        out, i = [], 0
        while True:
            k = int(round(i * self.fps / per_second))
            if k >= self.frames:
                return out
            out.append((round(i / per_second, 3), k))
            i += 1

    def _need_court(self):
        if self.H is None:
            raise RuntimeError(f"映像 {self.id} にはコートの四隅のデータがありません")

    def to_court(self, points):
        """画面の上の床の点（ピクセル）のリスト → コートの上の位置（m）のリスト（奥の線が y = 0，左の線が x = 0）"""
        self._need_court()
        if len(points) == 0:
            return []
        pts = cv2.perspectiveTransform(np.float32(points).reshape(-1, 1, 2), self.H).reshape(-1, 2)
        return [(float(x), float(y)) for x, y in pts]

    def to_image(self, points):
        """コートの上の位置（m）のリスト → 画面の上の点（ピクセル）のリスト"""
        self._need_court()
        if len(points) == 0:
            return []
        pts = cv2.perspectiveTransform(np.float32(points).reshape(-1, 1, 2), self.H_inv).reshape(-1, 2)
        return [(float(x), float(y)) for x, y in pts]

    def side(self, xy, margin=True):
        """コートの上の位置が，奥（"far"）と手前（"near"）のどちらの選手の範囲か．どちらでもなければ None"""
        W, L = self.court_size
        ms, mb = self.margin if margin else (0.0, 0.0)
        x, y = xy
        if not (-ms <= x <= W + ms):
            return None
        if -mb <= y < L / 2:
            return "far"
        if L / 2 < y <= L + mb:
            return "near"
        return None

    def ai_tracks(self):
        """AI（YOLO11n で人を見つけ，ByteTrack で追いかける）の結果．boxes[フレーム] = [[ID, x1, y1, x2, y2, 点数], ...]"""
        if not self.entry.get("ai_tracks"):
            raise RuntimeError(f"映像 {self.id} には AI の追跡結果がありません")
        if self._tracks is None:
            local = _fetch(f"{self.entry['folder']}/{self.entry['ai_tracks']}", os.path.join(self.folder, self.entry["ai_tracks"]),
                           self.entry["bytes"].get("ai_tracks"))
            self._tracks = json.load(open(local, encoding="utf-8"))
            if len(self._tracks["boxes"]) != self.frames:
                print(f"注意：AI の追跡結果のフレームの数（{len(self._tracks['boxes'])}）が映像（{self.frames}）とちがいます")
        return self._tracks

    def court_lines_image(self):
        """コートの線（画面の上のピクセル）．[(点1, 点2, ネットなら True), ...]"""
        return [(*self.to_image([a, b]), net) for a, b, net in court_lines(self.sport, self.court_size)]

    def preview(self, index=None):
        """1 フレームに，先生が用意したコートの四隅から引いた線（黄色）を重ねて見せる"""
        import matplotlib.pyplot as plt
        use_japanese_font()
        index = self.frames // 3 if index is None else index
        fig, ax = plt.subplots(figsize=(10, 10 * self.height / self.width))
        ax.imshow(self.frame(index))
        note = f"{index / self.fps:.1f} 秒目のフレーム"
        if self.corners:
            for p, q, net in self.court_lines_image():
                ax.plot([p[0], q[0]], [p[1], q[1]], color="#ffd400", lw=2.5 if net else 1.5, alpha=0.9)
            note += "．黄色の線：先生が用意したコートの四隅から引いたコートの線"
        ax.set_title(f"{self.title}\n{note}", loc="left", fontsize=13)
        ax.axis("off")
        plt.show()

    def out(self, name):
        """結果のファイルの置き場所 results/<名前>/name（フォルダはなければ作る）"""
        os.makedirs(self.results, exist_ok=True)
        return os.path.join(self.results, name)


# ───────────────────────── 同じ試合のラリー ─────────────────────────
def matches(needs=(), lesson=None, refresh=True, min_clips=2):
    """clip.json の match が同じ映像（同じ試合のラリー）のまとまり．min_clips 本以上あるものだけ，競技の順に．
    [{"match": 名前, "sport": 競技, "title": 試合の名前, "clips": [一覧の項目, ...（rally の順）]}, ...]"""
    groups = {}
    for c in _entries(needs, None, lesson, refresh):
        if c.get("match") and c.get("rally"):
            groups.setdefault(c["match"], []).append(c)
    order = list(SPORTS)
    out = [dict(match=m, sport=cs[0]["sport"], title=cs[0].get("match_title") or m, clips=sorted(cs, key=lambda c: c["rally"]))
           for m, cs in groups.items() if len(cs) >= min_clips]
    return sorted(out, key=lambda g: (order.index(g["sport"]) if g["sport"] in order else len(order), g["title"]))


def match_label(g):
    return f"{SPORTS.get(g['sport'], {}).get('name', g['sport'])}｜{g['title']}（ラリー {len(g['clips'])} 本）"


def choose_match(needs=(), lesson=None, min_clips=2):
    """競技と試合を選ぶドロップダウン（同じ試合のラリーが min_clips 本以上あるものだけ）．選んだ試合の名前は .value に入る"""
    groups = matches(needs, lesson, min_clips=min_clips)
    if not groups:
        print("この回で使える試合がまだありません（先生に知らせよう）")
        return None
    from IPython.display import HTML, display
    try:
        import ipywidgets as w
    except ImportError:
        print("試合の一覧（load_match(\"名前\") で読みこめます）：")
        for g in groups:
            print(f"  {g['match']:20s} {match_label(g)}")
        return _Plain(groups[0]["match"])
    by_id = {g["match"]: g for g in groups}
    dd = w.Dropdown(options=[(match_label(g), g["match"]) for g in groups], value=groups[0]["match"], description="競技と試合：",
                    layout=w.Layout(width="760px"), style={"description_width": "initial"})
    dd.add_class("sc-pick")
    row, info = w.HBox(layout=w.Layout(gap="12px")), w.HTML()

    def show(change=None):
        g, cards = by_id[dd.value], []
        for c in g["clips"]:
            img = w.Image(format="jpeg", layout=w.Layout(width="250px"))
            try:
                local = os.path.join(CLIPS_DIR, c["id"], c["thumb"])
                img.value = open(_fetch(f"{c['folder']}/{c['thumb']}", local, c["bytes"].get("thumb")), "rb").read()
            except OSError:
                pass
            cards.append(w.VBox([img, w.HTML(f'<div style="font-size:16px"><b>ラリー {html.escape(str(c["rally"]))}</b>　'
                                             f'{c["seconds"]:.1f} 秒</div>')]))
        row.children = cards
        src = html.escape(g["clips"][0].get("source", ""))
        if g["clips"][0].get("source_url"):
            src += f'（<a href="{html.escape(g["clips"][0]["source_url"])}" target="_blank">リンク</a>）'
        info.value = (f'<div style="font-size:16px; line-height:1.6"><b style="font-size:17px">{html.escape(g["title"])}</b><br>'
                      f'<span style="color:#555">出典：{src}</span></div>')

    dd.observe(show, names="value")
    show()
    display(HTML("<style>.sc-pick select, .sc-pick label, .sc-pick option {font-size: 16px !important}</style>"
                 f'<div style="font-size:16px">先生が用意した試合が {len(groups)} つあります．選んだら，次のセルを実行しよう．</div>'))
    display(w.VBox([dd, info, row]))
    return dd


class Match:
    """同じ試合のラリー（Clip）のまとまり．結果は results/<試合の名前>/ に保存する（save_figure などに Clip の代わりに渡せる）"""

    def __init__(self, group, clips):
        self.id, self.sport, self.title = group["match"], group["sport"], group["title"]
        self.sport_name = SPORTS.get(self.sport, {}).get("name", self.sport)
        self.clips = clips
        self.results = os.path.join(RESULTS_DIR, self.id)
        self.source, self.source_url = clips[0].source, clips[0].source_url

    def __repr__(self):
        return f"<Match {self.id}: {self.sport_name}，ラリー {len(self.clips)} 本>"

    def out(self, name):
        os.makedirs(self.results, exist_ok=True)
        return os.path.join(self.results, name)


def load_match(choice, refresh=False):
    """choose_match() のドロップダウン（または試合の名前）の試合のラリーを全部読みこんで，Match を返す"""
    mid = getattr(choice, "value", choice)
    found = [g for g in matches(refresh=not os.path.exists(os.path.join(CLIPS_DIR, "catalog.json"))) if g["match"] == mid]
    if not found:
        found = [g for g in matches(refresh=True) if g["match"] == mid]
    if not found:
        raise ValueError(f"試合 {mid!r} は一覧にありません")
    g = found[0]
    match = Match(g, [Clip(e, refresh=refresh) for e in g["clips"]])
    print(f"{match.sport_name}｜{match.title}")
    for c in match.clips:
        print(f"  ラリー {c.rally}：{c.seconds:.1f} 秒（{c.frames} フレーム，{c.fps:g} フレーム/秒，{c.width}×{c.height}），"
              f"コートの四隅 {'あり' if c.corners else 'なし'}，AI の追跡結果 {'あり' if c.entry.get('ai_tracks') else 'なし'}")
    print(f"  出典：{match.source}" + (f"　{match.source_url}" if match.source_url else ""))
    return match


# ───────────────────────── コートの図 ─────────────────────────
def court_lines(sport, size=None):
    """コートの線（m．奥の線が y = 0，左の線が x = 0）．[(点1, 点2, ネットなら True), ...]"""
    W, L = size or SPORTS[sport]["size"]
    n = L / 2
    seg = [((0, 0), (W, 0)), ((W, 0), (W, L)), ((W, L), (0, L)), ((0, L), (0, 0))]
    if sport == "badminton":
        s = 1.98                                                    # ネットからショートサービスラインまで
        seg += [((0.46, 0), (0.46, L)), ((W - 0.46, 0), (W - 0.46, L)), ((0, 0.76), (W, 0.76)), ((0, L - 0.76), (W, L - 0.76)),
                ((0, n - s), (W, n - s)), ((0, n + s), (W, n + s)), ((W / 2, 0), (W / 2, n - s)), ((W / 2, n + s), (W / 2, L))]
    elif sport == "tennis":
        s, a = 6.40, 1.37                                           # ネットからサービスライン，ダブルスの横の帯
        seg += [((a, 0), (a, L)), ((W - a, 0), (W - a, L)), ((a, n - s), (W - a, n - s)), ((a, n + s), (W - a, n + s)),
                ((W / 2, n - s), (W / 2, n + s))]
    elif sport == "pickleball":
        s = 2.13                                                    # ネットからノンボレーゾーンの線
        seg += [((0, n - s), (W, n - s)), ((0, n + s), (W, n + s)), ((W / 2, 0), (W / 2, n - s)), ((W / 2, n + s), (W / 2, L))]
    return [(a, b, False) for a, b in seg] + [((-0.4, n), (W + 0.4, n), True)]


def draw_court(ax, sport, size=None, pad=None):
    """コートを上から見た図（単位は m．テレビと同じく，上が奥）．
    pad：コートのまわりに見せる幅（m．1 つか，横と縦の 2 つ）．書かなければ，選手がいる範囲（SPORTS の margin．
    テニスの選手はベースラインのうしろ数 m にいるので，コートの線だけを見せると選手の位置が図の外に出る）"""
    W, L = size or SPORTS[sport]["size"]
    if pad is None:
        pad = SPORTS.get(sport, {}).get("margin", (1.0, 1.0))
    px, py = (pad, pad) if isinstance(pad, (int, float)) else pad
    for (x1, y1), (x2, y2), net in court_lines(sport, (W, L)):
        ax.plot([x1, x2], [y1, y2], color="#555555" if net else "#b4b4b4", lw=3 if net else 1)
    ax.set_xlim(-px, W + px)
    ax.set_ylim(L + py, -py)
    ax.set_aspect("equal")
    ax.axis("off")


# ───────────────────────── 保存 ─────────────────────────
def save_figure(clip, fig, name, dpi=150):
    path = clip.out(name + ".png")
    fig.savefig(path, dpi=dpi, bbox_inches="tight")
    return path


def save_table(clip, table, name):
    """表（pandas の DataFrame）を CSV で保存（Excel で開いても日本語が化けないように utf-8-sig）"""
    path = clip.out(name + ".csv")
    table.to_csv(path, encoding="utf-8-sig")
    return path


def save_json(clip, obj, name):
    path = clip.out(name + ".json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
    return path


def write_video(path, frames, fps, size):
    """frames（BGR の画像を順に出すもの）を MP4（H.264．ブラウザや PowerPoint で再生できる）に書く"""
    w, h = size
    if shutil.which("ffmpeg"):
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w}x{h}", "-r", f"{fps:.5f}",
               "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", "-movflags", "+faststart", path]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        for img in frames:
            proc.stdin.write(np.ascontiguousarray(img).tobytes())
        proc.stdin.close()
        if proc.wait() != 0:
            raise RuntimeError("ffmpeg で映像を書けませんでした")
    else:                                                           # ffmpeg がないとき（再生できないアプリもある）
        out = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
        for img in frames:
            out.write(img)
        out.release()
    return path


def show_video(path, width=720):
    from IPython.display import Video, display
    display(Video(path, embed=True, width=width, html_attributes="controls loop muted"))


def download_results(clip=None):
    """結果のフォルダ（results/．clip を渡すとその映像の分だけ）を zip にまとめる．Colab ならダウンロードが始まる"""
    root = clip.results if clip is not None else RESULTS_DIR
    files = [os.path.join(d, f) for d, _, fs in os.walk(root) for f in sorted(fs)] if os.path.isdir(root) else []
    if not files:
        print("まだ保存した結果がありません（分析のセルを実行すると，ここに入ります）")
        return None
    name = f"results_{clip.id}.zip" if clip is not None else "results.zip"
    with zipfile.ZipFile(name, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(files):
            z.write(f, os.path.relpath(f, os.path.dirname(RESULTS_DIR.rstrip("/")) or "."))
    print(f"{name} に {len(files)} 個のファイルをまとめました：")
    for f in sorted(files):
        print(f"  {f}（{os.path.getsize(f) / 1024:.0f} KB）")
    if "google.colab" in sys.modules:
        from google.colab import files as colab_files
        colab_files.download(name)
    else:
        print(f"（Colab ではないので，ダウンロードは始まりません．{os.path.abspath(name)} を使おう）")
    return name
