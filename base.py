"""
Base classes and utilities for JPEG-like image compressor.
Defines abstract interfaces and common data structures.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum
from typing import Tuple, Optional
import numpy as np


class ColorSpace(Enum):
    """Supported color spaces."""
    RGB = 0
    GRAYSCALE = 1
    YCbCr = 2
    BINARY = 3


class ImageType(Enum):
    """Types of images supported."""
    COLOR = 0            # 3 bytes per pixel (RGB/YCbCr)
    GRAYSCALE = 1        # 1 byte per pixel
    BINARY = 2           # 1 bit per pixel


@dataclass
class ImageMetadata:
    """Metadata for raw image format."""
    width: int
    height: int
    image_type: ImageType
    color_space: ColorSpace
    quality: int = 100  # Quality level for compression (1-100)
    quantization_table: Optional[np.ndarray] = None


class Image:
    """Internal image representation."""
    
    def __init__(
        self,
        data: np.ndarray,
        metadata: ImageMetadata
    ):
        """
        Args:
            data: Image pixel data (uint8 array)
                  - Shape (H, W, 3) for color
                  - Shape (H, W) for grayscale
                  - Shape (H, W) for binary
            metadata: Image metadata
        """
        self.data = data.astype(np.uint8)
        self.metadata = metadata
        self._validate()
    
    def _validate(self):
        """Validate image data matches metadata."""
        h, w = self.metadata.height, self.metadata.width
        
        if self.metadata.image_type == ImageType.COLOR:
            assert self.data.shape == (h, w, 3), \
                f"Color image must have shape (H, W, 3), got {self.data.shape}"
        else:
            assert self.data.shape == (h, w), \
                f"Grayscale/binary image must have shape (H, W), got {self.data.shape}"
    
    @property
    def height(self) -> int:
        return self.metadata.height
    
    @property
    def width(self) -> int:
        return self.metadata.width
    
    @property
    def is_color(self) -> bool:
        return self.metadata.image_type == ImageType.COLOR
    
    @property
    def shape(self) -> Tuple[int, ...]:
        return self.data.shape
    
    def copy(self) -> 'Image':
        """Create a deep copy."""
        from dataclasses import replace
        return Image(
            self.data.copy(),
            replace(self.metadata)
        )


class ColorSpaceConverter(ABC):
    """Abstract interface for color space conversions."""
    
    @abstractmethod
    def rgb_to_target(self, rgb_image: Image) -> Image:
        """Convert RGB to target color space."""
        pass
    
    @abstractmethod
    def target_to_rgb(self, target_image: Image) -> Image:
        """Convert from target color space to RGB."""
        pass


class Resampler(ABC):
    """Abstract interface for image resampling."""
    
    @abstractmethod
    def downsample(self, image: Image, factor: int) -> Image:
        """Downsample image by factor."""
        pass
    
    @abstractmethod
    def upsample(self, image: Image, factor: int) -> Image:
        """Upsample image by factor."""
        pass
    
    @abstractmethod
    def resize(self, image: Image, new_width: int, new_height: int) -> Image:
        """Resize image to specified dimensions."""
        pass


class DCTTransformer(ABC):
    """Abstract interface for DCT operations."""
    
    @abstractmethod
    def forward_dct(self, block: np.ndarray) -> np.ndarray:
        """Apply forward DCT to a block."""
        pass
    
    @abstractmethod
    def inverse_dct(self, coefficients: np.ndarray) -> np.ndarray:
        """Apply inverse DCT to coefficients."""
        pass


class Quantizer(ABC):
    """Abstract interface for quantization."""
    
    @abstractmethod
    def quantize(self, coefficients: np.ndarray, table: np.ndarray) -> np.ndarray:
        """Quantize DCT coefficients."""
        pass
    
    @abstractmethod
    def dequantize(self, coefficients: np.ndarray, table: np.ndarray) -> np.ndarray:
        """Dequantize (normalize) coefficients."""
        pass


class Encoder(ABC):
    """Abstract interface for encoding."""
    
    @abstractmethod
    def encode(self, data: np.ndarray) -> bytes:
        """Encode data to bytes."""
        pass
    
    @abstractmethod
    def decode(self, data: bytes) -> np.ndarray:
        """Decode bytes to data."""
        pass


class JPEGLikeCompressor(ABC):
    """Abstract interface for JPEG-like compression."""
    
    @abstractmethod
    def compress(self, image: Image) -> bytes:
        """Compress image to bytes."""
        pass
    
    @abstractmethod
    def decompress(self, data: bytes) -> Image:
        """Decompress bytes to image."""
        pass
    
    @abstractmethod
    def get_compression_ratio(self) -> float:
        """Get compression ratio from last operation."""
        pass


# Utility functions

def pad_block(block: np.ndarray, block_size: int = 8) -> np.ndarray:
    """
    Pad block with averaged pixel values to make it block_size x block_size.
    
    Time complexity: O(block_size^2)
    """
    h, w = block.shape[:2]
    
    if h == block_size and w == block_size:
        return block
    
    # Calculate mean value to pad with
    mean_val = np.mean(block).astype(np.uint8)
    
    if len(block.shape) == 3:  # Color block
        padded = np.full((block_size, block_size, 3), mean_val, dtype=np.uint8)
        padded[:h, :w] = block
    else:  # Grayscale block
        padded = np.full((block_size, block_size), mean_val, dtype=np.uint8)
        padded[:h, :w] = block
    
    return padded


def split_into_blocks(image: np.ndarray, block_size: int = 8) -> list:
    """
    Split image into blocks with zero-padding if necessary.
    
    Args:
        image: (H, W) or (H, W, C) array
        block_size: Size of blocks (default 8x8)
    
    Returns:
        List of blocks, with shape info for reconstruction
    
    Time complexity: O(H*W)
    """
    h, w = image.shape[:2]
    blocks = []
    block_shape_info = []
    
    for i in range(0, h, block_size):
        for j in range(0, w, block_size):
            block_h = min(block_size, h - i)
            block_w = min(block_size, w - j)
            block_shape_info.append((block_h, block_w))
            
            if len(image.shape) == 3:
                block = image[i:i+block_size, j:j+block_size]
            else:
                block = image[i:i+block_size, j:j+block_size]
            
            block = pad_block(block, block_size)
            blocks.append(block)
    
    return blocks, (h, w, block_shape_info)


def merge_blocks(
    blocks: list,
    reconstruct_info: Tuple,
    is_color: bool = False
) -> np.ndarray:
    """
    Merge blocks back into image.
    
    Args:
        blocks: List of blocks
        reconstruct_info: (original_h, original_w, block_shape_info)
        is_color: Whether image is color
    
    Returns:
        Reconstructed image
    
    Time complexity: O(H*W)
    """
    h, w, block_shape_info = reconstruct_info
    block_size = blocks[0].shape[0]
    
    if is_color:
        image = np.zeros((h, w, 3), dtype=np.uint8)
    else:
        image = np.zeros((h, w), dtype=np.uint8)
    
    block_idx = 0
    for i in range(0, h, block_size):
        for j in range(0, w, block_size):
            block_h, block_w = block_shape_info[block_idx]
            
            if is_color:
                image[i:i+block_h, j:j+block_w] = \
                    blocks[block_idx][:block_h, :block_w]
            else:
                image[i:i+block_h, j:j+block_w] = \
                    blocks[block_idx][:block_h, :block_w]
            
            block_idx += 1
    
    return image


def create_quantization_table(quality: int) -> np.ndarray:
    """
    Create JPEG-like quantization table based on quality.
    
    Args:
        quality: Quality level 1-100
    
    Returns:
        8x8 quantization table
    
    References ITU-T81 standard.
    """
    # Standard JPEG luminance quantization table
    base_table = np.array([
        [16, 11, 10, 16, 24, 40, 51, 61],
        [12, 12, 14, 19, 26, 58, 60, 55],
        [14, 13, 16, 24, 40, 57, 69, 56],
        [14, 17, 22, 29, 51, 87, 80, 62],
        [18, 22, 37, 56, 68, 109, 103, 77],
        [24, 35, 55, 64, 81, 104, 113, 92],
        [49, 64, 78, 87, 103, 121, 120, 101],
        [72, 92, 95, 98, 112, 100, 103, 99]
    ], dtype=np.float32)
    
    if 1 <= quality < 50:
        S = 5000 / quality
    else:  # 50 <= quality <= 100
        S = 200 - 2 * quality
    
    scaled_table = np.ceil((base_table * S) / 100).astype(np.uint8)
    return np.maximum(scaled_table, 1)  # Ensure no zeros


if __name__ == "__main__":
    # Simple test
    print("Base classes defined successfully")
    
    # Test metadata
    meta = ImageMetadata(
        width=512,
        height=512,
        image_type=ImageType.GRAYSCALE,
        color_space=ColorSpace.GRAYSCALE
    )
    
    # Test image
    data = np.zeros((512, 512), dtype=np.uint8)
    img = Image(data, meta)
    print(f"Created test image: {img.shape}")
    
    # Test quantization table
    q_table = create_quantization_table(85)
    print(f"Quantization table (Q=85):\n{q_table}")
