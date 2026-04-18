"""DCT helpers for JPEG-inspired compressor."""
import math
import numpy as np
from typing import List, Tuple


def split_into_blocks_2d(image: np.ndarray, block_h: int = 8, block_w: int = 8) -> List[Tuple[int, int, np.ndarray]]:
    """
    Split 2D image into blocks with edge padding by local mean.
    Returns list[(row, col, block)] where block is always block_h x block_w.
    """
    h, w = image.shape
    blocks = []
    for row in range(0, h, block_h):
        for col in range(0, w, block_w):
            chunk = image[row:row + block_h, col:col + block_w]
            if chunk.shape != (block_h, block_w):
                # Используем отражение (mirror) вместо среднего - лучше для JPEG
                padded = np.pad(chunk, 
                               ((0, block_h - chunk.shape[0]), 
                                (0, block_w - chunk.shape[1])),
                               mode='reflect')
                chunk = padded
            blocks.append((row, col, chunk))
    return blocks


class DCTTransformer2D:
    """2D DCT/IDCT: matrix implementation optimized for 8x8 blocks."""
    _matrix_cache = {}

    @staticmethod
    def _alpha(k: int, n: int) -> float:
        return 1.0 / math.sqrt(n) if k == 0 else math.sqrt(2.0 / n)

    def forward_dct_naive(self, block: np.ndarray) -> np.ndarray:
        """Direct DCT-II for arbitrary NxM block, O(N^2 M^2)."""
        src = block.astype(np.float64)
        n, m = src.shape
        out = np.zeros((n, m), dtype=np.float64)
        for u in range(n):
            au = self._alpha(u, n)
            for v in range(m):
                av = self._alpha(v, m)
                s = 0.0
                for x in range(n):
                    for y in range(m):
                        s += (
                            src[x, y]
                            * math.cos(((2 * x + 1) * u * math.pi) / (2 * n))
                            * math.cos(((2 * y + 1) * v * math.pi) / (2 * m))
                        )
                out[u, v] = au * av * s
        return out

    def inverse_dct_naive(self, coeffs: np.ndarray) -> np.ndarray:
        """Direct inverse DCT-III for arbitrary NxM block, O(N^2 M^2)."""
        c = coeffs.astype(np.float64)
        n, m = c.shape
        out = np.zeros((n, m), dtype=np.float64)
        for x in range(n):
            for y in range(m):
                s = 0.0
                for u in range(n):
                    au = self._alpha(u, n)
                    for v in range(m):
                        av = self._alpha(v, m)
                        s += (
                            au
                            * av
                            * c[u, v]
                            * math.cos(((2 * x + 1) * u * math.pi) / (2 * n))
                            * math.cos(((2 * y + 1) * v * math.pi) / (2 * m))
                        )
                out[x, y] = s
        return out

    @classmethod
    def dct_matrix(cls, n: int) -> np.ndarray:
        """Build orthonormal DCT transform matrix C (n x n)."""
        if n in cls._matrix_cache:
            return cls._matrix_cache[n]
        
        C = np.zeros((n, n), dtype=np.float64)
        for i in range(n):  # rows
            for j in range(n):  # columns
                # Строим матрицу так, что C @ X @ C.T даёт DCT
                C[i, j] = math.cos(((2 * j + 1) * i * math.pi) / (2 * n))
        
        # Нормализация
        C[0, :] /= math.sqrt(n)
        for i in range(1, n):
            C[i, :] *= math.sqrt(2.0 / n)
        
        cls._matrix_cache[n] = C
        return C

    def forward_dct(self, block: np.ndarray) -> np.ndarray:
        """Matrix-based DCT: C @ X @ C.T."""
        src = block.astype(np.float64)
        n, m = src.shape
        
        if n != m:
            # Для неквадратных блоков используем naive реализацию
            return self.forward_dct_naive(src)
        
        C = self.dct_matrix(n)
        return C @ src @ C.T

    def inverse_dct(self, coeffs: np.ndarray) -> np.ndarray:
        """Matrix-based IDCT: C.T @ Y @ C."""
        c = coeffs.astype(np.float64)
        n, m = c.shape
        
        if n != m:
            return self.inverse_dct_naive(c)
        
        C = self.dct_matrix(n)
        return C.T @ c @ C


class Quantizer2D:
    """Quantization and dequantization of DCT coefficients."""

    def quantize(self, coeffs: np.ndarray, table: np.ndarray) -> np.ndarray:
        """Quantize DCT coefficients."""
        return np.round(coeffs / table).astype(np.int32)

    def dequantize(self, quantized: np.ndarray, table: np.ndarray) -> np.ndarray:
        """Dequantize DCT coefficients."""
        return quantized.astype(np.float64) * table