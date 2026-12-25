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


# 作る段階での出やすさ（1.0が標準）。投稿側の学習結果を見て毎日の見直しで調整する。
# 反応の良い値を多めに作り、悪い値も少しは作り続けて（0にしない）学び直せるようにする。
# 12/25 時点（各10件以上）：銀髪+31% 白髪+23% ロリータ+27% 青い目+24% / 全身-20% オッドアイ-21% リボン-21%
WEIGHTS = {
    "hair_color": {"silver": 2.0, "white": 1.7},
    "outfit": {"lolita": 1.8},
    "eye_color": {"blue": 1.7, "heterochromia": 0.5},
    "framing": {"closeup": 1.5, "full": 0.5},
    "accessory": {"ribbon": 0.5},
    "hairstyle": {"wolf_cut": 0.6},
    "expression": {"sleepy": 0.5},
}


def compose(theme, rng=random):
    """theme["scene"] を使って、キャラクターの属性を組み合わせたプロンプトを作る。"""
    attrs, text = {}, {}
    for slot, values in ATTRS.items():
        keys = NIGHT_LIGHTS if slot == "lighting" and theme["id"] in NIGHT else list(values)
        wts = [WEIGHTS.get(slot, {}).get(k, 1.0) for k in keys]
        key = rng.choices(keys, weights=wts)[0]
        attrs[slot], text[slot] = key, values[key]
    for slot, (key, phrase) in FIXED.get(theme["id"], {}).items():
        attrs[slot], text[slot] = key, phrase
    hair = " ".join(p for p in (text["hair_color"], text["hair_accent"]) if p) + ", " + text["hairstyle"]
    parts = [BASE, text["expression"], hair, text["eye_color"], text["outfit"], text["accessory"],
             text["framing"], text["gaze"], theme["scene"], text["lighting"], text["palette"]]
    return ", ".join(p for p in parts if p), attrs
