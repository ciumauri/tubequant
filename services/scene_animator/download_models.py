#!/usr/bin/env python3
"""
Baixa o checkpoint SVD XT para o diretório local de modelos.
Modelo alvo: stabilityai/stable-video-diffusion-img2vid-xt
"""
from __future__ import annotations

import argparse
from pathlib import Path

from huggingface_hub import snapshot_download


def main() -> None:
    parser = argparse.ArgumentParser(description="Download de modelo SVD XT")
    parser.add_argument(
        "--model-id",
        default="stabilityai/stable-video-diffusion-img2vid-xt",
        help="Hugging Face model id",
    )
    parser.add_argument(
        "--models-dir",
        default=str(Path(__file__).resolve().parent / "models"),
        help="Diretório local para salvar o modelo",
    )
    args = parser.parse_args()

    out_dir = Path(args.models_dir).resolve() / args.model_id.replace("/", "__")
    out_dir.mkdir(parents=True, exist_ok=True)
    print(f"[download] model_id={args.model_id}")
    print(f"[download] out_dir={out_dir}")

    snapshot_download(
        repo_id=args.model_id,
        local_dir=str(out_dir),
        local_dir_use_symlinks=False,
        max_workers=2,
    )
    print("[download] concluído")


if __name__ == "__main__":
    main()
