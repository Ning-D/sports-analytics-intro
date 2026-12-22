# -*- coding: utf-8 -*-
"""L4 で使う「映像を見て，文章で答える AI」（VLM：Vision-Language Model）を動かすコード（先生が用意したもの）．

- モデル：MODEL_ID（Hugging Face で公開されているもの．Apache-2.0）．Colab の GPU（T4）に 1 回だけ載せて，そのあとは載せたまま使う．
- わたすもの：映像から選んだフレーム（何枚でも．時間の順）と，質問の文．返るもの：答えの文と，かかった秒数．
- 答えは毎回同じ（いちばん確からしい言葉を順に選ぶ：do_sample=False）．
- ask(frames, question, fps=…)：フレームを「映像」としてわたす（AI は，フレームごとの時間も受け取る）．
  ask(frames, question, as_images=True)：フレームを「何枚かの画像」としてわたす（Mission 4：選んだ 4 枚）．"""
import threading
import time

MODEL_ID = "Qwen/Qwen3-VL-4B-Instruct"
LONG_SIDE = 640                    # AI にわたす前に，フレームの長い辺をこの大きさにする（px）
LOCK = threading.Lock()
STATE = {"model": None, "proc": None, "id": None, "device": None, "dtype": None, "load_seconds": None, "thinks": False, "fast": 0}


def _fast_patch_embed(model):
    """映像を小さい四角（パッチ）に分ける最初の層は Conv3d（kernel = stride）で，1 行に 1 パッチを入れるので，中身は線形層と同じ．
    GPU と PyTorch の組み合わせによっては，この Conv3d がとても遅い（1 本の映像に 2 分以上）ことがあるので，同じ計算の線形層に置きかえる．
    置きかえる前に，乱数のパッチで同じ答えになることを確かめる（ちがえば，置きかえない）．→ 置きかえた層の数"""
    import types
    import torch
    import torch.nn.functional as F

    def forward(self, hidden_states):
        w = self.proj.weight
        return F.linear(hidden_states.reshape(-1, w[0].numel()).to(w.dtype), w.reshape(w.shape[0], -1), self.proj.bias)

    n = 0
    for m in model.modules():
        pj = getattr(m, "proj", None)
        if isinstance(pj, torch.nn.Conv3d) and tuple(pj.kernel_size) == tuple(pj.stride):
            try:
                x = torch.randn(8, pj.weight[0].numel(), device=pj.weight.device, dtype=pj.weight.dtype)
                with torch.inference_mode():
                    a, b = m(x).float(), forward(m, x).float()
                if a.shape == b.shape and float((a - b).abs().max()) <= 0.03 * float(a.abs().max()):
                    m.forward = types.MethodType(forward, m)
                    n += 1
            except Exception:
                pass
    return n


def gpu_info():
    """(GPU があるか，名前，メモリ GB)"""
    try:
        import torch
        if torch.cuda.is_available():
            p = torch.cuda.get_device_properties(0)
            return True, p.name, p.total_memory / 2 ** 30
    except Exception:
        pass
    return False, None, 0.0


def load(model_id=None, device=None, dtype=None, local=None, threads=None):
    """モデルを読みこむ（2 回目からは何もしない）．local：モデルのファイルが入ったフォルダ（先生の手元）"""
    import torch
    import transformers
    from transformers import AutoModelForImageTextToText, AutoProcessor
    transformers.logging.set_verbosity_error()        # ライブラリの「お知らせ」は出さない（エラーだけ出す）
    model_id = model_id or MODEL_ID
    with LOCK:
        if STATE["model"] is not None and STATE["id"] == model_id:
            return STATE
        t0 = time.time()
        if device is None:
            device = "cuda" if torch.cuda.is_available() else "cpu"
        if dtype is None:
            # T4 のような古い GPU には bf16 の回路がないので fp16．新しい GPU は bf16．CPU は fp32
            dtype = (torch.bfloat16 if torch.cuda.get_device_capability(0)[0] >= 8 else torch.float16) if device == "cuda" else torch.float32
        if threads:
            torch.set_num_threads(int(threads))
        src = local or model_id
        proc = AutoProcessor.from_pretrained(src)
        model = AutoModelForImageTextToText.from_pretrained(src, dtype=dtype, device_map={"": 0} if device == "cuda" else None, low_cpu_mem_usage=True)
        if device != "cuda":
            model = model.to(device)
        model.eval()
        fast = _fast_patch_embed(model)
        probe = proc.apply_chat_template([{"role": "user", "content": [{"type": "text", "text": "hi"}]}], tokenize=False, add_generation_prompt=True)
        STATE.update(model=model, proc=proc, id=model_id, device=device, dtype=str(dtype).replace("torch.", ""), load_seconds=round(time.time() - t0, 1),
                     thinks="<think>" in probe, fast=fast)
        return STATE


def ready():
    return STATE["model"] is not None


def _resize(frames, long_side):
    """フレーム（numpy の RGB か PIL）を，長い辺 long_side の PIL にそろえる（32 の倍数）"""
    from PIL import Image
    out = []
    for f in frames:
        im = f if isinstance(f, Image.Image) else Image.fromarray(f)
        w, h = im.size
        s = long_side / max(w, h)
        nw, nh = max(32, round(w * s / 32) * 32), max(32, round(h * s / 32) * 32)
        out.append(im.convert("RGB").resize((nw, nh), Image.LANCZOS) if (nw, nh) != (w, h) else im.convert("RGB"))
    return out


def ask(frames, question, fps=2.0, as_images=False, max_new_tokens=160, long_side=None, system=None, times=None):
    """frames：時間の順にならんだフレーム．fps：そのフレームが 1 秒に何枚か（AI にわたす時間のめやす）．times：フレームごとの秒（あれば fps より優先）．
    → {"answer": 答え, "seconds": かかった秒, "n_frames": 枚数, "tokens_in": AI が読んだ長さ}"""
    import numpy as np
    import torch
    if STATE["model"] is None:
        load()
    model, proc = STATE["model"], STATE["proc"]
    ims = _resize(frames, long_side or LONG_SIDE)
    content = []
    kw = dict(tokenize=True, add_generation_prompt=True, return_dict=True, return_tensors="pt")
    if as_images or len(ims) == 1:
        for k, im in enumerate(ims):
            if len(ims) > 1:
                content.append({"type": "text", "text": f"画像 {k + 1}："})
            content.append({"type": "image", "image": im})
    else:
        from transformers.video_utils import VideoMetadata
        n = len(ims)
        if n % 2:                                    # このモデルは 2 フレームを 1 組にして読む．奇数なら最後をくり返す
            ims = ims + [ims[-1]]
            times = list(times) + [times[-1]] if times is not None else None
        video = np.stack([np.asarray(im) for im in ims])
        if times is not None:                        # フレームごとの時間 → 平均の fps と，フレームの番号（時間 × fps）
            dur = max(float(times[-1]), 1e-3)
            f = max((len(times) - 1) / dur, 0.1) if len(times) > 1 else 1.0
            idx = [int(round(float(t) * f)) for t in times]
            meta = VideoMetadata(total_num_frames=idx[-1] + 1, fps=f, duration=(idx[-1] + 1) / f, frames_indices=idx)
        else:
            meta = VideoMetadata(total_num_frames=len(ims), fps=float(fps), duration=len(ims) / float(fps), frames_indices=list(range(len(ims))))
        content.append({"type": "video", "video": video})
        kw["processor_kwargs"] = dict(do_sample_frames=False, video_metadata=meta)
    content.append({"type": "text", "text": question})
    msgs = ([{"role": "system", "content": [{"type": "text", "text": system}]}] if system else []) + [{"role": "user", "content": content}]
    if STATE["thinks"]:
        kw["enable_thinking"] = False                # 考える過程は書かせない（すぐ答える）
    with LOCK:
        t0 = time.time()
        inp = proc.apply_chat_template(msgs, **kw).to(model.device)
        with torch.inference_mode():
            out = model.generate(**inp, max_new_tokens=int(max_new_tokens), do_sample=False, repetition_penalty=1.05)
        text = proc.decode(out[0, inp["input_ids"].shape[1]:], skip_special_tokens=True).strip()
        if "</think>" in text:
            text = text.rsplit("</think>", 1)[1].strip()
        return {"answer": text, "seconds": round(time.time() - t0, 1), "n_frames": len(frames), "tokens_in": int(inp["input_ids"].shape[1])}
