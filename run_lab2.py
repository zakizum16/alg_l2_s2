"""One-command runner for Laboratory Work 2 experiments."""
from pathlib import Path
import csv
import importlib
from typing import Iterable, List, Tuple

import numpy as np
from PIL import Image as PILImage

from compressor import JPEGLikeCompressor
from raw_format import RawFormat
from base import Image as BaseImage, ImageMetadata as BaseMetadata, ImageType as BaseImageType, ColorSpace as BaseColorSpace


def _to_png(array: np.ndarray, out_path: Path) -> None:
    if array.ndim == 2:
        img = PILImage.fromarray(array, mode="L")
    else:
        img = PILImage.fromarray(array, mode="RGB")
    img.save(out_path)


def _adapt_raw_image_for_compressor(raw_image):
    """Convert raw_format.Image to base.Image with compatible enums/metadata."""
    raw_meta = raw_image.metadata
    image_type = BaseImageType[raw_meta.image_type.name]
    color_space = BaseColorSpace[raw_meta.color_space.name]
    meta = BaseMetadata(
        width=int(raw_meta.width),
        height=int(raw_meta.height),
        image_type=image_type,
        color_space=color_space,
        quality=int(getattr(raw_meta, "quality", 85)),
        quantization_table=getattr(raw_meta, "quantization_table", None),
    )
    return BaseImage(raw_image.data.copy(), meta)


def run_quality_sweep_for_raw(
    raw_path: Path,
    out_root: Path,
    qualities: Iterable[int],
) -> List[Tuple[int, int, float]]:
    """Compress/decompress one raw file for all qualities."""
    image, _ = RawFormat.load(str(raw_path))
    image = _adapt_raw_image_for_compressor(image)
    image_name = raw_path.stem
    out_dir = out_root / image_name
    out_dir.mkdir(parents=True, exist_ok=True)

    _to_png(image.data, out_dir / f"{image_name}_original.png")

    rows: List[Tuple[int, int, float]] = []
    original_size = image.data.nbytes

    for quality in qualities:
        compressor = JPEGLikeCompressor(quality=quality)
        compressed = compressor.compress(image)
        restored = compressor.decompress(compressed)

        compressed_path = out_dir / f"{image_name}_q{quality}.jlike"
        restored_png_path = out_dir / f"{image_name}_q{quality}_decoded.png"

        with open(compressed_path, "wb") as f:
            f.write(compressed)
        _to_png(restored.data, restored_png_path)

        ratio = original_size / len(compressed) if len(compressed) else 0.0
        rows.append((quality, len(compressed), ratio))

    csv_path = out_dir / "quality_vs_size.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["quality", "compressed_size_bytes", "compression_ratio"])
        writer.writerows(rows)

    return rows


def save_global_summary(
    all_rows: List[Tuple[str, int, int, float]],
    out_root: Path,
) -> None:
    summary_path = out_root / "summary_quality_vs_size.csv"
    with open(summary_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["image", "quality", "compressed_size_bytes", "compression_ratio"])
        writer.writerows(all_rows)


def maybe_plot(all_data: dict, out_root: Path) -> None:
    try:
        plt = importlib.import_module("matplotlib.pyplot")
    except Exception:
        print("matplotlib not found, skipping plot generation.", flush=True)
        return

    plt.figure(figsize=(10, 6))
    for image_name, rows in all_data.items():
        xs = [row[0] for row in rows]
        ys = [row[1] for row in rows]
        plt.plot(xs, ys, marker="o", label=image_name)

    plt.title("Compressed size vs quality")
    plt.xlabel("Quality")
    plt.ylabel("Compressed size (bytes)")
    plt.grid(True, alpha=0.3)
    plt.legend()
    plt.tight_layout()
    plt.savefig(out_root / "quality_vs_size.png", dpi=150)
    plt.close()


def run_all(
    input_dir: str = "test_data",
    output_dir: str = "lab2_outputs",
    quality_step: int = 10,
) -> None:
    in_dir = Path(input_dir)
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    qualities = list(range(10, 101, quality_step))
    raw_files = sorted(in_dir.glob("*.raw"))
    if not raw_files:
        raise FileNotFoundError(f"No .raw files found in {in_dir}")

    all_rows: List[Tuple[str, int, int, float]] = []
    all_data = {}

    print(f"Found {len(raw_files)} raw files", flush=True)
    print(f"Qualities: {qualities}", flush=True)

    for raw_path in raw_files:
        print(f"Processing {raw_path.name} ...", flush=True)
        rows = run_quality_sweep_for_raw(raw_path, out_dir, qualities)
        all_data[raw_path.stem] = rows
        for q, size, ratio in rows:
            all_rows.append((raw_path.stem, q, size, ratio))

    save_global_summary(all_rows, out_dir)
    maybe_plot(all_data, out_dir)
    print(f"Done. Results saved to: {out_dir.resolve()}", flush=True)


if __name__ == "__main__":
    run_all()
