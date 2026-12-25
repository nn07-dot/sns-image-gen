# sns-image-gen

SNS投稿用のアニメ風イラスト（オリジナルの成人キャラクター）を、GitHub Actions で毎日まとめて生成するリポジトリです。

- 毎日 04:11（JST）に、画風ごと（anime-bright / anime-moody / anime-painterly / anime-neon / anime-twilight）に画像を生成し、`images/YYYYMMDD/` に置きます。
- `images/YYYYMMDD/<画風>.json` が一覧です。投稿は別のシステムがこの一覧を読んで行います。
- 画像は生成から10日ほどで削除されます。
- `learned/effects.json`（投稿の反応から学習した、属性ごとの効果）をもとに、反応の良い組み合わせを多めに作ります。4回に1回は完全にランダムに選び、新しい好みも探します。
- キャラクターは髪色・髪型・目の色・服・小物・表情・構図・視線・光・配色の組み合わせで毎回変わります（`image_engine/compose.py`）。使った組み合わせは一覧の `attrs` に残ります。
- 生成: MeinaMix V11 + TCD-LoRA（6ステップ）→ Real-ESRGAN（アニメ用）で高画質化 → 顔の描き直し。

画像はすべてAIで生成したものです。
