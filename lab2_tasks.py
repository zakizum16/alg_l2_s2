"""Utilities to run required laboratory experiments."""
from pathlib import Path
from typing import Dict, Iterable, List, Tuple
import os

import numpy as np
from PIL import Image as PILImage

from raw_format import (
    RawFormat, Image, ImageMetadata, ImageType, ColorSpace
)
from base import ImageMetadata as BaseImageMetadata
from base import Image as BaseImage
from color_space import RGBToYCbCrConverter
from compressor import JPEGLikeCompressor


def _load_rgb(path: str) -> np.ndarray:
    img = PILImage.open(path).convert("RGB")
    return np.array(img, dtype=np.uint8)


def prepare_test_data(input_color_path: str, out_dir: str = "test_data") -> Dict[str, str]:
    """
    Build required test set: RGB, grayscale, BW w/o dithering, BW with dithering and raw files.
    """
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    rgb = PILImage.open(input_color_path).convert("RGB")
    if rgb.width < 512 or rgb.height < 512:
        raise ValueError("Color source must be at least 512x512")
    rgb = rgb.resize((512, 512), PILImage.Resampling.LANCZOS)

    gray = rgb.convert("L")
    bw_no_dither = gray.convert("1", dither=PILImage.Dither.NONE)
    bw_dither = gray.convert("1")

    rgb_path = out / "color_512.png"
    gray_path = out / "gray.png"
    bw_no_dither_path = out / "bw_no_dither.png"
    bw_dither_path = out / "bw_dither.png"

    rgb.save(rgb_path)
    gray.save(gray_path)
    bw_no_dither.save(bw_no_dither_path)
    bw_dither.save(bw_dither_path)

    # Save in custom raw format with metadata.
    rgb_arr = np.array(rgb, dtype=np.uint8)
    gray_arr = np.array(gray, dtype=np.uint8)
    bw0_arr = (np.array(bw_no_dither, dtype=np.uint8) > 0).astype(np.uint8) * 255
    bw1_arr = (np.array(bw_dither, dtype=np.uint8) > 0).astype(np.uint8) * 255

    RawFormat.save(
        Image(rgb_arr, ImageMetadata(512, 512, ImageType.COLOR, ColorSpace.RGB)),
        str(out / "color_512.raw")
    )
    RawFormat.save(
        Image(gray_arr, ImageMetadata(512, 512, ImageType.GRAYSCALE, ColorSpace.GRAYSCALE)),
        str(out / "gray.raw")
    )
    RawFormat.save(
        Image(bw0_arr, ImageMetadata(512, 512, ImageType.BINARY, ColorSpace.BINARY)),
        str(out / "bw_no_dither.raw")
    )
    RawFormat.save(
        Image(bw1_arr, ImageMetadata(512, 512, ImageType.BINARY, ColorSpace.BINARY)),
        str(out / "bw_dither.raw")
    )

    return {
        "rgb": str(rgb_path),
        "gray": str(gray_path),
        "bw_no_dither": str(bw_no_dither_path),
        "bw_dither": str(bw_dither_path),
    }


def estimate_size_ratio(original_file: str, raw_file: str) -> float:
    """Approximate compression ratio of original encoded format against raw."""
    raw_size = os.path.getsize(raw_file)
    src_size = os.path.getsize(original_file)
    return raw_size / src_size if src_size else 0.0


def quality_curve(
    input_image: str,
    qualities: Iterable[int] = range(10, 101, 10),
    output_csv: str = "test_data/quality_curve.csv"
) -> List[Tuple[int, int]]:
    """Build dependency quality -> compressed size and save CSV."""
    rgb = _load_rgb(input_image)
    h, w = rgb.shape[:2]
    image = Image(rgb, ImageMetadata(w, h, ImageType.COLOR, ColorSpace.RGB))
    rows: List[Tuple[int, int]] = []
    for q in qualities:
        compressor = JPEGLikeCompressor(quality=q)
        data = compressor.compress(image)
        rows.append((q, len(data)))

    out = Path(output_csv)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        f.write("quality,size_bytes\n")
        for q, size in rows:
            f.write(f"{q},{size}\n")
    return rows


def validate_rgb_ycbcr_roundtrip(input_image: str) -> float:
    """Return mean absolute error after RGB->YCbCr->RGB."""
    rgb = _load_rgb(input_image)
    h, w = rgb.shape[:2]
    # Need base.ImageMetadata and base.Image for converter
    from base import ImageMetadata as BaseImageMetadata, Image as BaseImage, ImageType as BaseImageType, ColorSpace as BaseColorSpace
    src = BaseImage(rgb, BaseImageMetadata(w, h, BaseImageType.COLOR, BaseColorSpace.RGB))
    conv = RGBToYCbCrConverter()
    restored = conv.target_to_rgb(conv.rgb_to_target(src))
    return float(np.abs(src.data.astype(np.int16) - restored.data.astype(np.int16)).mean())
