"""Zigzag traversal and DC/AC separation."""
import numpy as np


class ZigzagTraversal:
   
    
    @staticmethod
    def create_zigzag_indices(n: int) -> np.ndarray:
        """Create zigzag traversal indices for n×n matrix."""
        indices = np.arange(n * n).reshape(n, n)
        zigzag = []
        
        for d in range(2 * n - 1):
            diag = []
            for i in range(n):
                j = d - i
                if 0 <= j < n:
                    diag.append((i, j))
            
            if d % 2 == 0:
                diag.reverse()
            zigzag.extend(indices[i, j] for i, j in diag)
        
        return np.array(zigzag)
    
    @staticmethod
    def encode_zigzag(matrix: np.ndarray) -> np.ndarray:
        """Encode matrix in zigzag order."""
        indices = ZigzagTraversal.create_zigzag_indices(matrix.shape[0])
        return matrix.flatten()[indices]
    
    @staticmethod
    def decode_zigzag(values: np.ndarray, n: int) -> np.ndarray:
        """Decode zigzag values back to matrix."""
        indices = ZigzagTraversal.create_zigzag_indices(n)
        result = np.zeros(n * n, dtype=values.dtype)
        result[indices] = values
        return result.reshape(n, n)

    @staticmethod
    def create_zigzag_indices_rect(rows: int, cols: int) -> np.ndarray:
        
        indices = np.arange(rows * cols).reshape(rows, cols)
        zigzag = []
        for d in range(rows + cols - 1):
            diag = []
            for i in range(rows):
                j = d - i
                if 0 <= j < cols:
                    diag.append((i, j))
            if d % 2 == 0:
                diag.reverse()
            zigzag.extend(indices[i, j] for i, j in diag)
        return np.array(zigzag, dtype=np.int32)

    @staticmethod
    def encode_zigzag_rect(matrix: np.ndarray) -> np.ndarray:
        """Encode rectangular matrix in zigzag order."""
        rows, cols = matrix.shape
        idx = ZigzagTraversal.create_zigzag_indices_rect(rows, cols)
        return matrix.flatten()[idx]


class AC_DC_Separator:
    """Separate DC and AC coefficients."""
    
    @staticmethod
    def get_dc_coefficient(coeffs: np.ndarray) -> float:
        return coeffs[0, 0]
    
    @staticmethod
    def get_ac_coefficients(coeffs: np.ndarray) -> np.ndarray:
        """Extract 63 AC coefficients in zigzag order."""
        zigzag = ZigzagTraversal.encode_zigzag(coeffs)
        return zigzag[1:]  # Skip DC
    
    @staticmethod
    def set_ac_coefficients(coeffs: np.ndarray, ac_values: np.ndarray) -> np.ndarray:
        """Set AC coefficients from zigzag array."""
        result = coeffs.copy()
        zigzag = ZigzagTraversal.create_zigzag_indices(8)
        for i, idx in enumerate(zigzag[1:]):
            if i < len(ac_values):
                result.flat[idx] = ac_values[i]
        return result
