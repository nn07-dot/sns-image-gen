"""毎日の自動生成で使うアニメ風の生成（品質比較で選んだ「設定C」）。

MeinaMix + TCD-LoRA（6段階）+ 色の部品（VAE）差し替え + 品質タグ
→ Real-ESRGAN で高画質化 → 小さく写った顔の描き直し → 投稿サイズに縮小。
GitHub Actions の CPU だけで動く（1枚あたり2〜3分程度）。
"""
import io
import os

DEFAULTS = {
    "model": "Meina/MeinaMix_V11",
    "vae": "stabilityai/sd-vae-ft-mse",
    "lora": "h1t/TCD-SD15-LoRA",
    "steps": 6,
    "guidance": 1.0,
    "eta": 0.3,
    "base": 640,
    "prefix": "masterpiece, best quality, highly detailed, beautiful anime illustration, modest outfit, high neckline",
    "negative": ("worst quality, low quality, normal quality, jpeg artifacts, lowres, blurry, bad anatomy, "
                 "bad hands, extra fingers, deformed face, bad eyes, asymmetrical eyes, monochrome, color cast, "
                 "oversaturated, cleavage, revealing clothes, bare legs, child, signature, watermark, text"),
    "face_fix": True,
    "face_strength": 0.45,
}


class LocalAnime:
    name = "local-anime"
    _pipe = None

    def __init__(self, **overrides):
        from .backends import BackendUnavailable
        try:
            import torch  # noqa: F401
            import diffusers  # noqa: F401
        except ImportError as exc:
            raise BackendUnavailable("torch / diffusers が未インストールです。") from exc
        self.cfg = {**DEFAULTS, **overrides}

    def _load(self):
        if LocalAnime._pipe is None:
            import torch
            from diffusers import AutoencoderKL, AutoPipelineForText2Image, TCDScheduler
            torch.set_num_threads(os.cpu_count() or 1)
            c = self.cfg
            vae = AutoencoderKL.from_pretrained(c["vae"], torch_dtype=torch.float32)
            pipe = AutoPipelineForText2Image.from_pretrained(c["model"], vae=vae, torch_dtype=torch.float32)
            pipe.scheduler = TCDScheduler.from_config(pipe.scheduler.config)
            pipe.load_lora_weights(c["lora"])
            pipe.fuse_lora()
            if getattr(pipe, "safety_checker", None) is not None:
                pipe.safety_checker = None
            pipe.set_progress_bar_config(disable=True)
            LocalAnime._pipe = pipe
        return LocalAnime._pipe

    def generate(self, prompt, width=1080, height=1350, seed=1):
        import torch
        from .face_fix import fix_faces, make_refiner
        from .upscale import finalize
        from .sd_prompt import prompt_kwargs
        from .prompting import NO_TEXT

        c = self.cfg
        pipe = self._load()
        # CFG 1 では否定プロンプトが効かず、"no text" などの語はむしろ文字を描かせるので除く
        prompt = prompt.replace(", " + NO_TEXT, "").replace(NO_TEXT, "")
        full_prompt = f"{c['prefix']}, {prompt}" if c["prefix"] else prompt
        scale = c["base"] / max(width, height)
        w, h = int(width * scale) // 8 * 8, int(height * scale) // 8 * 8
        kw = prompt_kwargs(pipe, full_prompt, c["negative"], use_negative=c["guidance"] > 1)
        image = pipe( num_inference_steps=c["steps"], guidance_scale=c["guidance"],
                     eta=c["eta"], width=w, height=h, generator=torch.Generator().manual_seed(seed),
                     **kw).images[0].convert("RGB")

        after = None
        self.last_faces = None
        if c["face_fix"]:
            refine = make_refiner(pipe, full_prompt, c["negative"], strength=c["face_strength"],
                                  guidance=c["guidance"], seed=seed, extra={"eta": c["eta"]})

            def after(big):
                fixed, self.last_faces = fix_faces(big, refine)
                return fixed
        final = finalize(image, (width, height), "anime", seed=seed, after_upscale=after)
        buf = io.BytesIO()
        final.save(buf, format="PNG")
        return buf.getvalue(), "png"
