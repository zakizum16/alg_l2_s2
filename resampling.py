"""Downsampling, upsampling and interpolation utilities."""
from bisect import bisect_right
import numpy as np


def downsample_decimation(image: np.ndarray, factor: int = 2) -> np.ndarray:
    """Downsample by decimation for 2D/3D image arrays."""
    if factor <= 0:
        raise ValueError("factor must be positive")
    return image[::factor, ::factor].copy()


def upsample_nearest(image: np.ndarray, factor: int = 2) -> np.ndarray:
    """Nearest-neighbor upsampling for 2D/3D image arrays."""
    if factor <= 0:
        raise ValueError("factor must be positive")
    up = np.repeat(image, factor, axis=0)
    up = np.repeat(up, factor, axis=1)
    return up


def linear_interpolate(x1: float, x2: float, y1: float, y2: float, x: float) -> float:
    """Linear interpolation between two points."""
    if x2 == x1:
        return float(y1)
    t = (x - x1) / (x2 - x1)
    return float(y1 + t * (y2 - y1))


def linear_spline(xs, ys, x: float) -> float:
    """Value of linear spline at x for sorted nodes xs."""
    if len(xs) != len(ys) or len(xs) < 2:
        raise ValueError("xs and ys must have same length >= 2")
    if x <= xs[0]:
        return float(ys[0])
    if x >= xs[-1]:
        return float(ys[-1])
    idx = bisect_right(xs, x) - 1
    return linear_interpolate(xs[idx], xs[idx + 1], ys[idx], ys[idx + 1], x)


def bilinear_interpolate(
    x1: float,
    x2: float,
    y1: float,
    y2: float,
    z11: float,
    z12: float,
    z21: float,
    z22: float,
    x: float,
    y: float,
) -> float:
    """Bilinear interpolation in rectangle [x1,x2] x [y1,y2]."""
    if x2 == x1 or y2 == y1:
        return float(z11)
    tx = (x - x1) / (x2 - x1)
    ty = (y - y1) / (y2 - y1)
    a = z11 * (1 - tx) + z21 * tx
    b = z12 * (1 - tx) + z22 * tx
    return float(a * (1 - ty) + b * ty)


def resize_bilinear(image: np.ndarray, out_h: int, out_w: int) -> np.ndarray:
    """Resize 2D/3D image to out_h x out_w with bilinear interpolation."""
    if out_h <= 0 or out_w <= 0:
        raise ValueError("output size must be positive")
    src_h, src_w = image.shape[:2]
    channels = 1 if image.ndim == 2 else image.shape[2]
    dst = np.zeros((out_h, out_w, channels), dtype=np.float64)

    y_scale = (src_h - 1) / max(out_h - 1, 1)
    x_scale = (src_w - 1) / max(out_w - 1, 1)

    for oy in range(out_h):
        sy = oy * y_scale
        y0 = int(np.floor(sy))
        y1 = min(y0 + 1, src_h - 1)
        for ox in range(out_w):
            sx = ox * x_scale
            x0 = int(np.floor(sx))
            x1 = min(x0 + 1, src_w - 1)
            if channels == 1:
                dst[oy, ox, 0] = bilinear_interpolate(
                    x0, x1, y0, y1,
                    image[y0, x0], image[y1, x0], image[y0, x1], image[y1, x1],
                    sx, sy
                )
            else:
                for c in range(channels):
                    dst[oy, ox, c] = bilinear_interpolate(
                        x0, x1, y0, y1,
                        image[y0, x0, c], image[y1, x0, c],
                        image[y0, x1, c], image[y1, x1, c],
                        sx, sy
                    )

    dst = np.clip(np.round(dst), 0, 255).astype(np.uint8)
    if image.ndim == 2:
        return dst[:, :, 0]
    return dst
