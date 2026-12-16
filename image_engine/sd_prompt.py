"""SD1.5 の CLIP は 77 トークンで切り捨てるため、長いプロンプトを 75 トークンずつ
分けてエンコードし、つなげた埋め込みを返す（画風指定などが落ちないようにする）。"""


def _chunks(pipe, text):
    tok = pipe.tokenizer
    ids = tok(text, truncation=False, add_special_tokens=False).input_ids
    size = tok.model_max_length - 2
    return [ids[i:i + size] for i in range(0, len(ids), size)] or [[]]


def _encode(pipe, chunks, n):
    import torch
    tok = pipe.tokenizer
    bos, eos = tok.bos_token_id, tok.eos_token_id
    pad = tok.pad_token_id if tok.pad_token_id is not None else eos
    rows = []
    for i in range(n):
        c = chunks[i] if i < len(chunks) else []
        row = [bos] + c + [eos]
        rows.append(row + [pad] * (tok.model_max_length - len(row)))
    ids = torch.tensor(rows, device=pipe.text_encoder.device)
    with torch.no_grad():
        emb = pipe.text_encoder(ids)[0]
    return emb.reshape(1, -1, emb.shape[-1]).to(pipe.unet.dtype)


def prompt_kwargs(pipe, prompt, negative=None, use_negative=False):
    """pipe(...) に渡す prompt_embeds（と negative_prompt_embeds）を作る。"""
    pos = _chunks(pipe, prompt)
    if not use_negative:
        return {"prompt_embeds": _encode(pipe, pos, len(pos))}
    neg = _chunks(pipe, negative or "")
    n = max(len(pos), len(neg))
    return {"prompt_embeds": _encode(pipe, pos, n), "negative_prompt_embeds": _encode(pipe, neg, n)}
