# sns-image-gen

SNS投稿用のアニメ風イラスト（オリジナルの成人キャラクター）を、GitHub Actions で毎日まとめて生成するリポジトリです。

- 毎日 04:11（JST）に、画風ごと（anime-bright / anime-moody / anime-painterly / anime-neon / anime-twilight）に画像を生成し、`images/YYYYMMDD/` に置きます。
- `images/YYYYMMDD/<画風>.json` が一覧です。投稿は別のシステムがこの一覧を読んで行います。
- 画像は生成から10日ほどで削除されます。
- 生成: MeinaMix V11 + TCD-LoRA（6ステップ）→ Real-ESRGAN（アニメ用）で高画質化 → 顔の描き直し。

画像はすべてAIで生成したものです。
