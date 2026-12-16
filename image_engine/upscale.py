"""高画質化（Real-ESRGAN で4倍拡大 → 投稿サイズに縮小）と、写真をAIっぽく見せないための仕上げ。

  pip install spandrel   （torch が必要）
重みは GitHub Releases から自動で取得して ~/.cache/upscale に置く。
"""
import io
import random
import urllib.request
from pathlib import Path

CACHE = Path.home() / ".cache" / "upscale"
MODELS = {
    "photo": "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.1.0/RealESRGAN_x4plus.pth",
    "anime": "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.2.4/RealESRGAN_x4plus_anime_6B.pth",
}
_loaded = {}


def _model(kind):
    if kind not in _loaded:
        from spandrel import ModelLoader
        url = MODELS[kind]
        path = CACHE / url.rsplit("/", 1)[-1]
        if not path.exists():
            CACHE.mkdir(parents=True, exist_ok=True)
            urllib.request.urlretrieve(url, path)
        _loaded[kind] = ModelLoader().load_from_file(str(path)).eval()
    return _loaded[kind]


def upscale(img, kind="photo", tile=192, pad=16):
    """PIL画像を4倍に拡大する。CPUのメモリに収まるようにタイルに分けて処理する。"""
    import numpy as np
    import torch
    from PIL import Image

    model = _model(kind)
    scale = model.scale
    arr = np.asarray(img.convert("RGB"), dtype=np.float32) / 255.0
    x = torch.from_numpy(arr).permute(2, 0, 1).unsqueeze(0)
    _, _, h, w = x.shape
    out = torch.zeros(1, 3, h * scale, w * scale)
    with torch.inference_mode():
        for top in range(0, h, tile):
            for left in range(0, w, tile):
                t0, l0 = max(top - pad, 0), max(left - pad, 0)
                t1, l1 = min(top + tile + pad, h), min(left + tile + pad, w)
                y = model(x[:, :, t0:t1, l0:l1])
                bh, bw = min(tile, h - top), min(tile, w - left)
                oy, ox = (top - t0) * scale, (left - l0) * scale
                out[:, :, top * scale:(top + bh) * scale, left * scale:(left + bw) * scale] = \
                    y[:, :, oy:oy + bh * scale, ox:ox + bw * scale]
    res = (out.clamp(0, 1)[0].permute(1, 2, 0).numpy() * 255).round().astype("uint8")
    return Image.fromarray(res)


def natural_photo(img, seed=0, grain=0.035, strength=1.0):
    """AI写真特有の「つるつる・完璧すぎる」印象を和らげる仕上げ。
    フィルム粒子、わずかな色ずれ（レンズの色収差）、周辺減光、色の浅い補正を加える。"""
    import numpy as np
    from PIL import Image, ImageFilter

    rng = np.random.default_rng(seed)
    a = np.asarray(img.convert("RGB"), dtype=np.float32) / 255.0
    h, w, _ = a.shape

    # 色収差: 赤と青をごくわずかに逆方向へずらす
    shift = max(1, round(w / 1400 * strength))
    a[:, :, 0] = np.roll(a[:, :, 0], shift, axis=1)
    a[:, :, 2] = np.roll(a[:, :, 2], -shift, axis=1)

    # 周辺減光
    yy, xx = np.mgrid[0:h, 0:w]
    d = ((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2
    a *= (1 - 0.12 * strength * np.clip(d, 0, 1.5))[..., None]

    # 色: 黒を少し持ち上げ、彩度をわずかに下げる（スマホ写真・フィルム風）
    gray = a.mean(axis=2, keepdims=True)
    a = gray + (a - gray) * (1 - 0.08 * strength)
    a = 0.03 * strength + a * (1 - 0.03 * strength)

    # 粒子: 明るさに応じた細かいノイズ（暗部ほど目立つ）
    noise = rng.normal(0, grain * strength, (h, w, 1)).astype(np.float32)
    a += noise * (1.2 - a.mean(axis=2, keepdims=True))

    out = Image.fromarray((np.clip(a, 0, 1) * 255).astype("uint8"))
    # 拡大でできた不自然に鋭いエッジをほんの少しだけ丸める
    return out.filter(ImageFilter.GaussianBlur(radius=0.35 * strength))


def finalize(img, size, kind="photo", natural=None, seed=0, after_upscale=None):
    """拡大 →（任意の処理）→ 投稿サイズに縮小（中央で切り抜き）→ 写真なら自然な仕上げ。PIL画像を返す。
    after_upscale: 拡大直後の大きな画像に対して行う処理（顔の描き直しなど）。"""
    from PIL import Image

    big = upscale(img, kind)
    if after_upscale is not None:
        big = after_upscale(big)
    w, h = size
    scale = max(w / big.width, h / big.height)
    big = big.resize((round(big.width * scale), round(big.height * scale)), Image.LANCZOS)
    left, top = (big.width - w) // 2, (big.height - h) // 2
    big = big.crop((left, top, left + w, top + h))
    if natural if natural is not None else kind == "photo":
        big = natural_photo(big, seed)
    return big


def to_jpeg_bytes(img, quality=88):
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=quality, optimize=True)
    return buf.getvalue()


def random_seed():
    return random.randrange(1, 2**31)
