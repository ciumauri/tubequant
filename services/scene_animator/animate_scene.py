#!/usr/bin/env python3
"""
Gera clipe de cena com Stable Video Diffusion (img2vid).
Entrada: imagem
Saída: mp4 mudo
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path

import cv2
import numpy as np
import torch
from diffusers import StableVideoDiffusionPipeline
from PIL import Image

try:
    from accelerate import dispatch_model  # noqa: F401  # apenas para manter compatibilidade de ambiente
except Exception:
    dispatch_model = None


def _load_pipeline(model_path_or_id: str) -> StableVideoDiffusionPipeline:
    use_cuda = torch.cuda.is_available()
    dtype = torch.float16 if use_cuda else torch.float32
    pipe = StableVideoDiffusionPipeline.from_pretrained(
        model_path_or_id,
        torch_dtype=dtype,
        variant="fp16" if use_cuda else None,
    )
    if use_cuda:
        pipe = pipe.to("cuda")
    else:
        pipe = pipe.to("cpu")
        # otimizações de memória para CPU
        try:
            pipe.enable_model_cpu_offload()
        except Exception:
            pass
    return pipe


def _write_video(frames: list[np.ndarray], output_path: str, fps: int = 6) -> None:
    if not frames:
        raise RuntimeError("Nenhum frame foi gerado pelo SVD.")
    h, w, _ = frames[0].shape
    writer = cv2.VideoWriter(
        output_path,
        cv2.VideoWriter_fourcc(*"mp4v"),
        fps,
        (w, h),
    )
    if not writer.isOpened():
        raise RuntimeError("Falha ao abrir VideoWriter para saída MP4.")
    for fr in frames:
        bgr = cv2.cvtColor(fr, cv2.COLOR_RGB2BGR)
        writer.write(bgr)
    writer.release()


def main() -> None:
    parser = argparse.ArgumentParser(description="Scene Animator SVD (img2vid)")
    parser.add_argument("--input_image", required=True, help="Caminho da imagem de entrada")
    parser.add_argument("--output_path", required=True, help="Caminho do vídeo de saída")
    parser.add_argument(
        "--model",
        default=os.getenv(
            "SCENE_ANIMATOR_MODEL",
            "stabilityai/stable-video-diffusion-img2vid-xt",
        ),
        help="Model id (HF) ou path local do checkpoint",
    )
    parser.add_argument("--fps", type=int, default=6)
    parser.add_argument("--num_frames", type=int, default=25)
    parser.add_argument("--motion_bucket_id", type=int, default=127)
    parser.add_argument("--decode_chunk_size", type=int, default=4)
    parser.add_argument("--num_inference_steps", type=int, default=25)
    parser.add_argument("--noise_aug_strength", type=float, default=0.08)
    args = parser.parse_args()

    input_image = Path(args.input_image).resolve()
    output_path = Path(args.output_path).resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if not input_image.is_file():
        raise FileNotFoundError(f"Imagem não encontrada: {input_image}")

    print(f"[svd] modelo: {args.model}")
    print(f"[svd] input: {input_image}")
    print(f"[svd] output: {output_path}")

    pipe = _load_pipeline(args.model)
    image = Image.open(str(input_image)).convert("RGB")

    generator = torch.Generator(device="cuda" if torch.cuda.is_available() else "cpu").manual_seed(42)
    result = pipe(
        image,
        decode_chunk_size=args.decode_chunk_size,
        motion_bucket_id=args.motion_bucket_id,
        noise_aug_strength=args.noise_aug_strength,
        num_frames=args.num_frames,
        num_inference_steps=args.num_inference_steps,
        generator=generator,
    )

    frames = result.frames[0]
    np_frames = [np.asarray(f) for f in frames]
    _write_video(np_frames, str(output_path), fps=args.fps)
    print(str(output_path))


if __name__ == "__main__":
    main()
