"""SNS投稿用の画像プロンプトを組み立てる。

画像モデルは日本語の文字描画が苦手なため、画像内に文字を入れない指定を必ず付ける。
文字入れが必要な場合は後工程で重ねる。
"""

STYLES = {
    "illustration": "flat vector illustration, soft pastel colors, clean shapes, friendly mood",
    "photo": "realistic photograph, natural light, shallow depth of field, high detail",
    "anime": "anime style illustration, vivid colors, detailed background, soft lighting",
    "minimal": "minimalist design, lots of negative space, simple geometric composition, muted palette",
    "portrait": "realistic portrait photograph, 85mm lens, soft natural light, shallow depth of field, detailed face, natural skin texture",
    "anime-bright": "anime style, bright soft daylight, clean lineart, pastel accents, balanced natural colors",
    "anime-moody": "anime style, moody low-key lighting, deep shadows, cinematic atmosphere, balanced colors",
    "anime-painterly": "anime style, soft painterly shading, delicate watercolor texture, gentle light, balanced colors",
    "anime-neon": "anime style, night scene with glowing neon rim light, vivid cyan and magenta accents, cinematic, balanced skin tones",
    "anime-twilight": "anime style, soft painterly shading, blue hour twilight glow, gentle neon accents, atmospheric, balanced skin tones",
    "anime-cel": "anime key visual, crisp cel shading, bold clean lineart, flat vivid colors, sharp highlights",
    "candid": "candid smartphone snapshot, natural ambient light, realistic skin texture with visible pores, slightly imperfect framing, unedited, subtle film grain",
    "3d": "3D render, soft clay style, cute, studio lighting, isometric",
}

NO_TEXT = "no text, no letters, no watermark, no logo"

SIZES = {
    "square": (1024, 1024),      # Instagram / X
    "portrait": (864, 1080),     # Instagram 4:5
    "story": (720, 1280),        # ストーリーズ / リール / TikTok 9:16
    "landscape": (1280, 720),    # X / YouTube サムネイル 16:9
}


# 高画質化後の投稿サイズ
HD_SIZES = {
    "square": (1080, 1080),
    "portrait": (1080, 1350),
    "story": (1080, 1920),
    "landscape": (1920, 1080),
}


def build_prompt(subject, style="illustration", extra=""):
    if style not in STYLES:
        raise ValueError(f"未知のスタイル: {style}（候補: {', '.join(STYLES)}）")
    parts = [subject.strip(), STYLES[style]]
    if extra:
        parts.append(extra.strip())
    parts.append(NO_TEXT)
    return ", ".join(p for p in parts if p)
