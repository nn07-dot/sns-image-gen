"""1つの画風（arm）について、その日の画像をまとめて作り、images/日付/ に置く。

  python -m image_engine.batch --arm anime-bright --count 6

images/YYYYMMDD/<arm>.json に、投稿側が読むための一覧（画像URL・テーマ・キャプション）を書く。
"""
import argparse
import io
import json
import random
import shutil
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .compose import compose, load_effects, pick
from .local_anime import LocalAnime
from .prompting import build_prompt

ROOT = Path(__file__).resolve().parent.parent
JST = timezone(timedelta(hours=9))
SIZE = (1080, 1350)


def to_jpeg(raw, size, max_bytes=900_000):
    from PIL import Image
    img = Image.open(io.BytesIO(raw)).convert("RGB")
    w, h = size
    scale = max(w / img.width, h / img.height)
    img = img.resize((round(img.width * scale), round(img.height * scale)), Image.LANCZOS)
    left, top = (img.width - w) // 2, (img.height - h) // 2
    img = img.crop((left, top, left + w, top + h))
    for quality in (90, 85, 80, 70, 60):
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=quality, optimize=True)
        if buf.tell() <= max_bytes:
            break
    return buf.getvalue()


def prune(keep_days):
    """keep_days 日より古い画像フォルダを消す（リポジトリが大きくなりすぎないように）。"""
    limit = (datetime.now(JST) - timedelta(days=keep_days)).strftime("%Y%m%d")
    base = ROOT / "images"
    for d in sorted(base.glob("*")) if base.exists() else []:
        if d.is_dir() and d.name.isdigit() and d.name < limit:
            shutil.rmtree(d)
            print(f"削除: {d.relative_to(ROOT)}")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", required=True)
    ap.add_argument("--count", type=int, default=6)
    ap.add_argument("--date", default=None, help="YYYYMMDD（JST）。省略時は今日")
    ap.add_argument("--prune-days", type=int, default=0)
    args = ap.parse_args(argv)

    if args.prune_days:
        prune(args.prune_days)
    day = args.date or datetime.now(JST).strftime("%Y%m%d")
    out = ROOT / "images" / day
    out.mkdir(parents=True, exist_ok=True)
    manifest_path = out / f"{args.arm}.json"
    items = json.loads(manifest_path.read_text()) if manifest_path.exists() else []

    themes = json.loads((ROOT / "prompts" / "themes.json").read_text(encoding="utf-8"))
    rng = random.Random()
    effects = load_effects()
    by_id = {t["id"]: t for t in themes}
    used = []
    backend = LocalAnime()
    for i in range(args.count):
        # 場面も学習結果で選ぶ。同じ日の同じ画風で同じ場面は3回まで
        ids = [k for k in by_id if used.count(k) < 3] or list(by_id)
        theme = by_id[pick("theme", ids, effects, rng)]
        used.append(theme["id"])
        seed = rng.randrange(1, 2**31)
        subject, attrs = compose(theme, rng, effects)
        prompt = build_prompt(subject, args.arm)
        t0 = time.time()
        raw, _ = backend.generate(prompt, SIZE[0], SIZE[1], seed)
        name = f"{args.arm}-{theme['id']}-{seed}.jpg"
        (out / name).write_bytes(to_jpeg(raw, SIZE))
        items.append({"file": f"images/{day}/{name}", "arm": args.arm, "theme": theme["id"], "seed": seed,
                      "prompt": prompt, "attrs": attrs, "faces": backend.last_faces, "caption": theme["caption"], "alt": theme.get("alt", subject),
                      "width": SIZE[0], "height": SIZE[1]})
        manifest_path.write_text(json.dumps(items, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"[{i + 1}/{args.count}] {name}  {time.time() - t0:.0f}秒", flush=True)


if __name__ == "__main__":
    main()
