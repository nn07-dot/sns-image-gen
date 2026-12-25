"""顔の描き直し（アニメ絵の目の崩れ対策）。

小さく写った顔は目が崩れやすい。顔を検出して大きく切り出し、同じモデルで
低い強さの img2img をかけて描き直し、境目をぼかして元の画像に戻す。
検出器: lbpcascade_animeface（OpenCV 4 系が必要）
"""
import urllib.request
from pathlib import Path

CASCADE_URL = "https://raw.githubusercontent.com/nagadomi/lbpcascade_animeface/master/lbpcascade_animeface.xml"
CASCADE_PATH = Path.home() / ".cache" / "upscale" / "lbpcascade_animeface.xml"

EYE_PROMPT = "beautiful detailed eyes, symmetrical eyes, clear pupils, detailed face"
EYE_NEGATIVE = "bad eyes, asymmetrical eyes, deformed pupils, cross-eyed, blurry face"


def _cascade():
    import cv2
    if not CASCADE_PATH.exists():
        CASCADE_PATH.parent.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(CASCADE_URL, CASCADE_PATH)
    return cv2.CascadeClassifier(str(CASCADE_PATH))


def _detect(img, scale, scale_factor, min_neighbors):
    import cv2
    import numpy as np
    small = img.convert("RGB").resize((max(1, int(img.width * scale)), max(1, int(img.height * scale))))
    gray = cv2.equalizeHist(cv2.cvtColor(np.asarray(small), cv2.COLOR_RGB2GRAY))
    found = _cascade().detectMultiScale(gray, scaleFactor=scale_factor, minNeighbors=min_neighbors, minSize=(24, 24))
    return [tuple(int(v / scale) for v in f) for f in found]


def detect_faces(img, min_ratio=0.04):
    """PIL画像から顔の枠 (x, y, w, h) を大きい順に返す。
    まず厳しめの条件で探し、見つからなければゆるい条件で探し直す（見逃しが約3割→数%に減る）。
    ゆるい条件では誤検出を避けるため、十分大きく、画像の上6割にある最大の1つだけを使う。"""
    short = min(img.size)
    faces = [f for f in _detect(img, 0.5, 1.08, 4) if max(f[2], f[3]) >= short * min_ratio]
    if not faces:
        loose = [f for f in _detect(img, 0.35, 1.05, 2)
                 if max(f[2], f[3]) >= short * 0.08 and f[1] + f[3] / 2 < img.height * 0.6]
        faces = sorted(loose, key=lambda f: -f[2] * f[3])[:1]
    return sorted(faces, key=lambda f: -f[2] * f[3])


def _square_box(face, size, expand=1.7):
    x, y, w, h = face
    cx, cy = x + w / 2, y + h / 2
    side = min(int(max(w, h) * expand), size[0], size[1])
    left = int(min(max(cx - side / 2, 0), size[0] - side))
    top = int(min(max(cy - side / 2, 0), size[1] - side))
    return left, top, left + side, top + side


def _feather_mask(side, border=0.18):
    from PIL import Image, ImageDraw, ImageFilter
    mask = Image.new("L", (side, side), 0)
    inset = int(side * border / 2)
    ImageDraw.Draw(mask).ellipse((inset, inset, side - inset, side - inset), fill=255)
    return mask.filter(ImageFilter.GaussianBlur(side * border / 3))


def fix_faces(img, refine, max_faces=2, work=512, max_side_ratio=1.0):
    """refine(crop) -> crop で顔を描き直した画像と、処理した顔の数を返す。
    大きく写った顔（アップ）も目が崩れることがあるので対象にし、切り出しが大きいときは
    768px で描き直して解像度を落としすぎないようにする。"""
    from PIL import Image
    out = img.copy()
    done = 0
    for face in detect_faces(img)[:max_faces]:
        box = _square_box(face, img.size)
        side = box[2] - box[0]
        if side > min(img.size) * max_side_ratio:
            continue
        size = 768 if side > 640 else work
        crop = out.crop(box).resize((size, size), Image.LANCZOS)
        fixed = refine(crop).resize((side, side), Image.LANCZOS)
        out.paste(fixed, box[:2], _feather_mask(side))
        done += 1
    return out, done


def make_refiner(pipe, prompt, negative, *, strength=0.45, steps=10, guidance=1.5, seed=0, extra=None):
    """text2img のパイプラインと同じ部品を使う img2img で顔を描き直す関数を作る。"""
    import torch
    from diffusers import AutoPipelineForImage2Image
    i2i = AutoPipelineForImage2Image.from_pipe(pipe)
    i2i.set_progress_bar_config(disable=True)
    full_prompt = f"{EYE_PROMPT}, {prompt}"
    full_negative = ", ".join(x for x in (negative, EYE_NEGATIVE) if x)

    from .sd_prompt import prompt_kwargs
    if getattr(pipe, "tokenizer_2", None) is None:
        emb = prompt_kwargs(pipe, full_prompt, full_negative, use_negative=guidance > 1)
    else:  # SDXL などは従来どおり文字列で渡す
        emb = {"prompt": full_prompt, **({"negative_prompt": full_negative} if guidance > 1 else {})}

    def refine(crop):
        kw = dict(emb)
        kw.update(extra or {})
        return i2i(image=crop, strength=strength, num_inference_steps=steps,
                   guidance_scale=guidance, generator=torch.Generator().manual_seed(seed), **kw).images[0]
    return refine
