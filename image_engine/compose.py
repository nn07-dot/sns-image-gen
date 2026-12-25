"""キャラクターと場面を「属性」の組み合わせで作る。

属性ごとに値をランダムに選び、どの値を使ったかを一覧（JSON）に残す。
投稿側はその記録と反応を突き合わせて、髪色・服・構図・表情などの細かい好みを学習する。
方針：オリジナルの成人キャラクター、露出の少ない服装。
"""
import random

BASE = "anime illustration of an original adult woman character in her twenties"

# 属性名 → {値のID: プロンプト文}
ATTRS = {
    "hair_color": {
        "black": "black hair", "silver": "silver hair", "white": "white hair", "pink": "pastel pink hair",
        "lavender": "lavender hair", "navy": "dark navy hair", "blonde": "pale blonde hair",
        "chestnut": "chestnut brown hair", "red": "deep red hair",
    },
    "hair_accent": {
        "none": "", "pink_inner": "with pink inner color", "purple_inner": "with purple inner color",
        "blue_inner": "with blue inner color", "red_streaks": "with red streaks", "black_tips": "with black tips",
    },
    "hairstyle": {
        "long_straight": "long straight hair", "long_wavy": "long wavy hair", "twin_tails": "hair in twin tails",
        "bob": "short bob hair", "wolf_cut": "wolf cut hair", "half_updo": "hair in a half updo",
        "ponytail": "hair in a low ponytail", "hime": "hime cut hair with blunt bangs",
    },
    "eye_color": {
        "red": "red eyes", "purple": "violet eyes", "pink": "pink eyes", "gold": "golden eyes",
        "blue": "blue eyes", "green": "green eyes", "silver": "silver eyes", "heterochromia": "heterochromia, one red eye and one blue eye",
    },
    "outfit": {
        "gothic_dress": "elegant black gothic dress with lace and long sleeves",
        "jirai": "black and pastel pink jirai-kei frilly blouse with long sleeves and a long skirt",
        "lolita": "classical lolita dress with long sleeves and a high collar",
        "hoodie": "oversized black hoodie and long pleated skirt",
        "coat": "black long coat with a lace collar",
        "high_collar": "black high-collar long dress",
        "techwear": "black techwear jacket with long sleeves and wide pants",
        "knit": "oversized knit sweater and a long skirt",
        "military": "black military-style long coat with gold buttons",
        "white_dress": "white long-sleeve dress with a black ribbon",
    },
    "accessory": {
        "none": "", "ribbon": "black ribbon headdress", "lace_band": "white lace headband",
        "headphones": "headphones around her neck", "beret": "black beret", "flower": "small flowers in her hair",
        "choker": "black lace choker", "glasses": "round glasses",
    },
    "expression": {
        "smile": "gentle smile", "calm": "calm expression", "shy": "slightly shy blush",
        "melancholy": "melancholic expression", "smirk": "confident smirk", "sleepy": "sleepy eyes",
    },
    "framing": {
        "closeup": "close-up portrait", "upper": "upper body", "cowboy": "three-quarter body shot",
        "full": "full body",
    },
    "gaze": {
        "viewer": "looking at viewer", "away": "looking away", "over_shoulder": "looking back over her shoulder",
        "down": "looking down",
    },
    "lighting": {
        "day": "soft daylight", "golden": "golden hour sunlight", "blue_hour": "blue hour twilight",
        "neon": "neon light at night", "candle": "warm candlelight", "moon": "moonlight",
    },
    "palette": {
        "black_red": "black and crimson color palette", "pink_black": "pastel pink and black color palette",
        "purple": "purple and black color palette", "blue": "cool blue color palette",
        "warm": "warm amber color palette", "pastel": "soft pastel color palette",
    },
}

# 場面（テーマ）ごとに固定する属性。着物の場面なら服は着物、など。
FIXED = {
    "cherry-night": {"outfit": ("kimono", "dark navy kimono with cherry blossom patterns")},
    "hatsumode": {"outfit": ("furisode", "black furisode kimono with red camellia patterns and a fur stole")},
    "tea-party": {"outfit": ("lolita", ATTRS["outfit"]["lolita"])},
}


# 夜の場面では昼の光を選ばない（矛盾した指示で絵が崩れるのを防ぐ）
NIGHT = {"neon-crosswalk", "library-night", "station-platform", "winter-lights", "snowy-street", "starry-hill",
         "neon-alley", "cherry-night", "hatsumode", "game-night", "moonlit-balcony", "konbini-night",
         "night-train", "planetarium", "lantern-forest"}
NIGHT_LIGHTS = ["blue_hour", "neon", "candle", "moon"]


EXPLORE = 0.25      # この割合は学習結果を無視して完全にランダムに選ぶ（新しい好みを見つけるため）
PRIOR_SD = 0.3      # まだデータのない値の効果のばらつき


def load_effects(path=None):
    """投稿側が学習した「属性ごとの効果」（平均と不確かさ）。なければ空。"""
    import json
    from pathlib import Path
    p = Path(path or Path(__file__).resolve().parent.parent / "learned" / "effects.json")
    try:
        return json.loads(p.read_text(encoding="utf-8")).get("effects", {})
    except (OSError, ValueError):
        return {}


def pick(slot, keys, effects, rng=random):
    """値を1つ選ぶ。75%は効果を不確かさ込みで1回ずつ引いて一番高いもの（トンプソン抽出）、25%はランダム。
    件数の少ない値は不確かさが大きいので、ときどき勝って試される。"""
    if not effects or rng.random() < EXPLORE:
        return rng.choice(keys)
    def draw(k):
        e = effects.get(f"{slot}={k}")
        return rng.gauss(e["mean"], e["sd"]) if e else rng.gauss(0.0, PRIOR_SD)
    return max(keys, key=draw)


def compose(theme, rng=random, effects=None):
    """theme["scene"] を使って、キャラクターの属性を組み合わせたプロンプトを作る。"""
    attrs, text = {}, {}
    for slot, values in ATTRS.items():
        keys = NIGHT_LIGHTS if slot == "lighting" and theme["id"] in NIGHT else list(values)
        key = pick(slot, keys, effects or {}, rng)
        attrs[slot], text[slot] = key, values[key]
    for slot, (key, phrase) in FIXED.get(theme["id"], {}).items():
        attrs[slot], text[slot] = key, phrase
    hair = " ".join(p for p in (text["hair_color"], text["hair_accent"]) if p) + ", " + text["hairstyle"]
    parts = [BASE, text["expression"], hair, text["eye_color"], text["outfit"], text["accessory"],
             text["framing"], text["gaze"], theme["scene"], text["lighting"], text["palette"]]
    return ", ".join(p for p in parts if p), attrs
