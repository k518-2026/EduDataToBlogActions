"""記事のイメージ画像を、LAN 内の Draw Things で作る（手元の PC で実行。要 Pillow）。

  python mathhistory/make_images.py                画像がまだ無い記事の分を作る
  python mathhistory/make_images.py rhind-papyrus  指定した記事を作り直す
接続先は環境変数 DRAW_THINGS_HOST（例 http://192.168.128.59:7860）。
"""
from __future__ import annotations

import base64
import io
import json
import os
import random
import sys
import urllib.request
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
HOST = os.environ.get("DRAW_THINGS_HOST", "http://192.168.128.59:7860").rstrip("/")
MODEL = os.environ.get("DRAW_THINGS_MODEL", "flux_2_klein_4b_i8x.ckpt")
# 「文字なし」と否定形で書くと、かえって看板や文字が出やすいので、肯定形だけで書く
STYLE = "Soft watercolor and ink illustration, gentle colors, calm composition, clean blank surfaces, edge-to-edge painting."


def generate(prompt: str, seed: int) -> Image.Image:
    payload = {
        "prompt": f"{prompt}. {STYLE}", "model": MODEL, "width": 1024, "height": 576,
        "steps": 4, "guidance_scale": 1, "sampler": "DDIM Trailing", "shift": 3, "seed": seed,
    }
    request = urllib.request.Request(
        f"{HOST}/sdapi/v1/txt2img", json.dumps(payload).encode(), {"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(request, timeout=600) as response:
        data = json.load(response)["images"][0]
    return Image.open(io.BytesIO(base64.b64decode(data.split(",")[-1]))).convert("RGB")


def main() -> None:
    prompts = json.loads((HERE / "prompts.json").read_text(encoding="utf-8"))
    out = HERE / "images"
    out.mkdir(exist_ok=True)
    wanted = sys.argv[1:] or [i for i in prompts if not (out / f"{i}.png").exists()]
    for number, article_id in enumerate(wanted, 1):
        seed = random.randrange(2**31)
        image = generate(prompts[article_id], seed).quantize(256)
        image.save(out / f"{article_id}.png", optimize=True)
        print(f"{number}/{len(wanted)} {article_id} seed={seed}", flush=True)


if __name__ == "__main__":
    main()
