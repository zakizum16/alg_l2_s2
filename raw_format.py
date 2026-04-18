"""
RAW image format with metadata.
Stores images with color space info, dimensions, and quantization tables.
"""

import struct
import tempfile
import numpy as np
from typing import Tuple, Optional
from enum import Enum
from dataclasses import dataclass
from PIL import Image as PILImage
import os


# ============================================================================
# Base classes and enums
# ============================================================================

class ImageType(Enum):
    """Type of image based on color depth."""
    COLOR = 0      # RGB or YCbCr (3 channels)
    GRAYSCALE = 1  # Single channel grayscale
    BINARY = 2     # Binary black and white


class ColorSpace(Enum):
    """Color space of the image."""
    RGB = 0
    GRAYSCALE = 1
    YCbCr = 2
    BINARY = 3


@dataclass
class ImageMetadata:
    """Metadata for image representation."""
    width: int
    height: int
    image_type: ImageType
    color_space: ColorSpace
    quality: int = 85
    quantization_table: Optional[np.ndarray] = None
    
    def __post_init__(self):
        """Validate metadata after initialization."""
        if self.width <= 0 or self.height <= 0:
            raise ValueError(f"Invalid dimensions: {self.width}x{self.height}")
        if self.quality < 1 or self.quality > 100:
            raise ValueError(f"Quality must be in [1, 100], got {self.quality}")
        if self.quantization_table is not None:
            if self.quantization_table.shape != (8, 8):
                raise ValueError(f"Quantization table must be 8x8, got {self.quantization_table.shape}")


class Image:
    """Image container with data and metadata."""
    
    def __init__(self, data: np.ndarray, metadata: ImageMetadata):
        """
        Initialize image with data and metadata.
        
        Args:
            data: Pixel data as numpy array
            metadata: Image metadata
        """
        self.data = data
        self.metadata = metadata
        self._validate()
    
    def _validate(self):
        """Validate that data matches metadata."""
        expected_shape = self._get_expected_shape()
        if self.data.shape != expected_shape:
            raise ValueError(
                f"Data shape {self.data.shape} doesn't match metadata "
                f"(expected {expected_shape})"
            )
        if self.data.dtype != np.uint8:
            raise ValueError(f"Data must be uint8, got {self.data.dtype}")
    
    def _get_expected_shape(self) -> tuple:
        """Get expected shape based on metadata."""
        if self.metadata.image_type == ImageType.COLOR:
            return (self.metadata.height, self.metadata.width, 3)
        else:
            return (self.metadata.height, self.metadata.width)
    
    @property
    def size_bytes(self) -> int:
        """Get size of raw pixel data in bytes."""
        return self.data.nbytes
    
    @property
    def shape(self) -> tuple:
        """Get shape of pixel data."""
        return self.data.shape
    
    @property
    def width(self) -> int:
        """Get image width."""
        return self.metadata.width
    
    @property
    def height(self) -> int:
        """Get image height."""
        return self.metadata.height
    
    def copy(self) -> 'Image':
        """Create a deep copy of the image."""
        return Image(
            data=self.data.copy(),
            metadata=ImageMetadata(
                width=self.metadata.width,
                height=self.metadata.height,
                image_type=self.metadata.image_type,
                color_space=self.metadata.color_space,
                quality=self.metadata.quality,
                quantization_table=(
                    self.metadata.quantization_table.copy() 
                    if self.metadata.quantization_table is not None 
                    else None
                )
            )
        )


# ============================================================================
# Quantization table utilities
# ============================================================================

def create_quantization_table(quality: int = 85) -> np.ndarray:
    """
    Create standard JPEG quantization table scaled by quality.
    
    Args:
        quality: Quality factor [1, 100]
    
    Returns:
        8x8 quantization table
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
    ], dtype=np.uint8)
    
    return scale_quantization_table(base_table, quality)


def scale_quantization_table(base_table: np.ndarray, quality: int) -> np.ndarray:
    """
    Scale quantization table based on quality factor.
    
    Args:
        base_table: Base 8x8 quantization table
        quality: Quality factor [1, 100]
    
    Returns:
        Scaled quantization table
    """
    if quality < 1 or quality > 100:
        raise ValueError(f"Quality must be in [1, 100], got {quality}")
    
    # Calculate scale factor
    if quality < 50:
        scale = 5000 / quality
    else:
        scale = 200 - 2 * quality
    
    # Scale and clip
    scaled = np.floor((base_table * scale + 50) / 100)
    scaled = np.clip(scaled, 1, 255)
    
    return scaled.astype(np.uint8)


# ============================================================================
# Raw format handler
# ============================================================================

class RawFormat:
    """Raw image format handler with metadata support."""
    
    # File signature and version
    MAGIC = b'JRAW'
    VERSION = 1
    
    # Header size constants
    HEADER_MIN_SIZE = 4 + 1 + 2 + 2 + 1 + 1 + 1 + 1 + 4  # 17 bytes
    
    @staticmethod
    def save(image: Image, filepath: str, compressed_data: Optional[bytes] = None) -> int:
        """
        Save image to raw format with metadata.
        
        File format structure:
        ┌─────────────────────────────────────┐
        │ Magic: 4 bytes ('JRAW')             │
        │ Version: 1 byte                     │
        │ Width: 2 bytes (uint16)             │
        │ Height: 2 bytes (uint16)            │
        │ ImageType: 1 byte                   │
        │ ColorSpace: 1 byte                  │
        │ Quality: 1 byte                     │
        │ Has Q-Table: 1 byte                 │
        │ Q-Table: 64 bytes (if present)      │
        │ Compressed size: 4 bytes (uint32)   │
        │ Compressed data: variable           │
        │ Pixel data: variable                │
        └─────────────────────────────────────┘
        
        Args:
            image: Image to save
            filepath: Output file path
            compressed_data: Optional compressed data to embed
        
        Returns:
            Total file size in bytes
        
        Time complexity: O(H*W*C) for writing pixel data
        Space complexity: O(1) additional
        """
        with open(filepath, 'wb') as f:
            # Write header
            f.write(RawFormat.MAGIC)
            f.write(struct.pack('B', RawFormat.VERSION))
            
            # Write basic metadata
            f.write(struct.pack('<H', image.metadata.width))
            f.write(struct.pack('<H', image.metadata.height))
            f.write(struct.pack('B', image.metadata.image_type.value))
            f.write(struct.pack('B', image.metadata.color_space.value))
            f.write(struct.pack('B', image.metadata.quality))
            
            # Write quantization table if present
            if image.metadata.quantization_table is not None:
                f.write(struct.pack('B', 1))
                q_table_bytes = image.metadata.quantization_table.astype(np.uint8).tobytes()
                f.write(q_table_bytes)
            else:
                f.write(struct.pack('B', 0))
            
            # Write compressed data size and data
            if compressed_data is not None:
                f.write(struct.pack('<I', len(compressed_data)))
                f.write(compressed_data)
            else:
                f.write(struct.pack('<I', 0))
            
            # Write raw pixel data
            pixel_bytes = image.data.tobytes()
            f.write(pixel_bytes)
            
            # Return total file size
            return f.tell()
    
    @staticmethod
    def load(filepath: str) -> Tuple[Image, bytes]:
        """
        Load image from raw format.
        
        Args:
            filepath: Path to raw file
        
        Returns:
            Tuple of (Image, compressed_data)
        
        Raises:
            ValueError: If file format is invalid
            IOError: If file cannot be read
        
        Time complexity: O(H*W*C) for reading pixel data
        Space complexity: O(H*W*C) for pixel data
        """
        with open(filepath, 'rb') as f:
            # Validate magic
            magic = f.read(4)
            if magic != RawFormat.MAGIC:
                raise ValueError(
                    f"Invalid file format. Expected {RawFormat.MAGIC!r}, got {magic!r}"
                )
            
            # Check version
            version = struct.unpack('B', f.read(1))[0]
            if version != RawFormat.VERSION:
                raise ValueError(
                    f"Unsupported format version: {version}. Expected {RawFormat.VERSION}"
                )
            
            # Read basic metadata
            width = struct.unpack('<H', f.read(2))[0]
            height = struct.unpack('<H', f.read(2))[0]
            
            image_type_val = struct.unpack('B', f.read(1))[0]
            image_type = ImageType(image_type_val)
            
            color_space_val = struct.unpack('B', f.read(1))[0]
            color_space = ColorSpace(color_space_val)
            
            quality = struct.unpack('B', f.read(1))[0]
            
            # Read quantization table if present
            has_q_table = struct.unpack('B', f.read(1))[0]
            q_table = None
            if has_q_table:
                q_data = f.read(64)
                if len(q_data) != 64:
                    raise ValueError("Incomplete quantization table data")
                q_table = np.frombuffer(q_data, dtype=np.uint8).reshape(8, 8)
            
            # Read compressed data
            compressed_len = struct.unpack('<I', f.read(4))[0]
            compressed_data = b''
            if compressed_len > 0:
                compressed_data = f.read(compressed_len)
                if len(compressed_data) != compressed_len:
                    raise ValueError("Incomplete compressed data")
            
            # Calculate expected pixel data size
            if image_type == ImageType.COLOR:
                bytes_expected = width * height * 3
                pixel_shape = (height, width, 3)
            else:
                bytes_expected = width * height
                pixel_shape = (height, width)
            
            # Read pixel data
            pixel_bytes = f.read(bytes_expected)
            if len(pixel_bytes) != bytes_expected:
                raise ValueError(
                    f"Incomplete pixel data. Expected {bytes_expected} bytes, "
                    f"got {len(pixel_bytes)}"
                )
            
            pixel_data = np.frombuffer(pixel_bytes, dtype=np.uint8).reshape(pixel_shape)
            
            # Create metadata and image
            metadata = ImageMetadata(
                width=width,
                height=height,
                image_type=image_type,
                color_space=color_space,
                quality=quality,
                quantization_table=q_table
            )
            
            image = Image(pixel_data, metadata)
            
            return image, compressed_data
    
    @staticmethod
    def get_compression_ratio(original_size: int, compressed_size: int) -> float:
        """
        Calculate compression ratio.
        
        Args:
            original_size: Size of original data in bytes
            compressed_size: Size of compressed data in bytes
        
        Returns:
            Compression ratio (>1 means compression occurred, 1 = no compression)
        """
        if original_size <= 0 or compressed_size <= 0:
            return 1.0
        return original_size / compressed_size
    
    @staticmethod
    def get_file_info(filepath: str) -> dict:
        """
        Get information about raw file without loading pixel data.
        
        Args:
            filepath: Path to raw file
        
        Returns:
            Dictionary with file information
        """
        with open(filepath, 'rb') as f:
            # Read magic and version
            magic = f.read(4)
            if magic != RawFormat.MAGIC:
                return {'valid': False, 'error': 'Invalid magic'}
            
            version = struct.unpack('B', f.read(1))[0]
            
            # Read metadata
            width = struct.unpack('<H', f.read(2))[0]
            height = struct.unpack('<H', f.read(2))[0]
            image_type = struct.unpack('B', f.read(1))[0]
            color_space = struct.unpack('B', f.read(1))[0]
            quality = struct.unpack('B', f.read(1))[0]
            has_q_table = struct.unpack('B', f.read(1))[0]
            
            # Skip q-table if present
            if has_q_table:
                f.seek(64, 1)
            
            # Read compressed size
            compressed_len = struct.unpack('<I', f.read(4))[0]
            
            file_size = os.path.getsize(filepath)
            
            return {
                'valid': True,
                'version': version,
                'width': width,
                'height': height,
                'image_type': ImageType(image_type).name,
                'color_space': ColorSpace(color_space).name,
                'quality': quality,
                'has_quantization_table': bool(has_q_table),
                'compressed_size': compressed_len,
                'file_size': file_size,
                'pixel_data_size': file_size - (f.tell() + compressed_len if compressed_len else f.tell())
            }


# ============================================================================
# Test image generation
# ============================================================================

def create_test_image(width: int = 512, height: int = 512) -> Image:
    """Create a test color image with gradient."""
    data = np.zeros((height, width, 3), dtype=np.uint8)
    
    # Create RGB gradient
    for i in range(height):
        for j in range(width):
            data[i, j, 0] = int((i / height) * 255)  # Red: vertical gradient
            data[i, j, 1] = int((j / width) * 255)   # Green: horizontal gradient
            data[i, j, 2] = 128                       # Blue: constant
    
    metadata = ImageMetadata(
        width=width,
        height=height,
        image_type=ImageType.COLOR,
        color_space=ColorSpace.RGB,
        quality=85,
        quantization_table=create_quantization_table(85)
    )
    
    return Image(data, metadata)


def convert_to_grayscale(image: Image) -> Image:
    """Convert color image to grayscale."""
    if image.metadata.image_type != ImageType.COLOR:
        raise ValueError("Can only convert COLOR images to grayscale")
    
    # ITU-R BT.601 conversion
    gray_data = (0.299 * image.data[:, :, 0] + 
                 0.587 * image.data[:, :, 1] + 
                 0.114 * image.data[:, :, 2]).astype(np.uint8)
    
    metadata = ImageMetadata(
        width=image.metadata.width,
        height=image.metadata.height,
        image_type=ImageType.GRAYSCALE,
        color_space=ColorSpace.GRAYSCALE,
        quality=image.metadata.quality,
        quantization_table=image.metadata.quantization_table.copy() 
        if image.metadata.quantization_table is not None else None
    )
    
    return Image(gray_data, metadata)


def convert_to_binary(image: Image, threshold: int = 128) -> Image:
    """Convert grayscale image to binary."""
    if image.metadata.image_type == ImageType.COLOR:
        image = convert_to_grayscale(image)
    
    binary_data = ((image.data >= threshold) * 255).astype(np.uint8)
    
    metadata = ImageMetadata(
        width=image.metadata.width,
        height=image.metadata.height,
        image_type=ImageType.BINARY,
        color_space=ColorSpace.BINARY,
        quality=image.metadata.quality,
        quantization_table=None  # Binary images don't need quantization table
    )
    
    return Image(binary_data, metadata)


def save_test_images(test_dir: str = "test_data") -> dict:
    """
    Create and save test images in raw format.
    
    Args:
        test_dir: Directory to save test images
    
    Returns:
        Dictionary with file information
    """
    os.makedirs(test_dir, exist_ok=True)
    
    print("Creating test images...")
    
    # Create test images
    color_img = create_test_image(512, 512)
    gray_img = convert_to_grayscale(color_img)
    binary_img = convert_to_binary(gray_img)
    
    # Save images
    files = {
        'color': os.path.join(test_dir, "test_color.raw"),
        'gray': os.path.join(test_dir, "test_gray.raw"),
        'binary': os.path.join(test_dir, "test_binary.raw")
    }
    
    sizes = {}
    sizes['color'] = RawFormat.save(color_img, files['color'])
    sizes['gray'] = RawFormat.save(gray_img, files['gray'])
    sizes['binary'] = RawFormat.save(binary_img, files['binary'])
    
    print(f"  ✓ Saved test images to {test_dir}/")
    
    # Print size information
    print(f"\nImage sizes:")
    print(f"  Color:   {sizes['color']:>8} bytes ({sizes['color'] / 1024:.2f} KB)")
    print(f"  Gray:    {sizes['gray']:>8} bytes ({sizes['gray'] / 1024:.2f} KB)")
    print(f"  Binary:  {sizes['binary']:>8} bytes ({sizes['binary'] / 1024:.2f} KB)")
    
    # Calculate theoretical sizes
    print(f"\nTheoretical sizes (uncompressed):")
    print(f"  Color:   512x512x3 = {512*512*3} bytes ({512*512*3/1024:.2f} KB)")
    print(f"  Gray:    512x512x1 = {512*512} bytes ({512*512/1024:.2f} KB)")
    
    return {'files': files, 'sizes': sizes, 'images': (color_img, gray_img, binary_img)}


# ============================================================================
# Validation and testing
# ============================================================================

def validate_raw_format() -> bool:
    """
    Comprehensive validation of raw format.
    
    Returns:
        True if all tests pass
    """
    print("=" * 60)
    print("Validating Raw Format")
    print("=" * 60)
    
    tests_passed = 0
    total_tests = 5
    img = None  # Initialize img at function level
    test_file = None  # Initialize test_file at function level
    
    # Test 1: Basic save/load
    print("\n[1/5] Testing basic save/load...")
    try:
        # Create test image
        data = np.random.randint(0, 256, (100, 100, 3), dtype=np.uint8)
        metadata = ImageMetadata(
            width=100, height=100,
            image_type=ImageType.COLOR,
            color_space=ColorSpace.RGB,
            quality=85,
            quantization_table=create_quantization_table(85)
        )
        img = Image(data, metadata)
        
        # Save and load
        with tempfile.NamedTemporaryFile(suffix='.raw', delete=False) as tmp:
            test_file = tmp.name
        
        RawFormat.save(img, test_file)
        loaded_img, compressed = RawFormat.load(test_file)
        
        # Verify
        assert np.array_equal(img.data, loaded_img.data), "Pixel data mismatch"
        assert loaded_img.metadata.width == 100, "Width mismatch"
        assert loaded_img.metadata.height == 100, "Height mismatch"
        assert loaded_img.metadata.quality == 85, "Quality mismatch"
        assert loaded_img.metadata.image_type == ImageType.COLOR, "Image type mismatch"
        
        print("  ✓ Basic save/load successful")
        tests_passed += 1
    except Exception as e:
        print(f"  ✗ Failed: {e}")
    finally:
        if test_file is not None and os.path.exists(test_file):
            os.remove(test_file)
        test_file = None
    
    # Test 2: Compressed data embedding
    print("\n[2/5] Testing compressed data embedding...")
    try:
        # Create img if not available from Test 1
        if img is None:
            data = np.random.randint(0, 256, (100, 100, 3), dtype=np.uint8)
            metadata = ImageMetadata(
                width=100, height=100,
                image_type=ImageType.COLOR,
                color_space=ColorSpace.RGB,
                quality=85
            )
            img = Image(data, metadata)
        
        test_compressed = b"TEST_COMPRESSED_DATA_12345"
        
        with tempfile.NamedTemporaryFile(suffix='.raw', delete=False) as tmp:
            test_file = tmp.name
        
        RawFormat.save(img, test_file, compressed_data=test_compressed)
        _, loaded_compressed = RawFormat.load(test_file)
        
        assert loaded_compressed == test_compressed, "Compressed data mismatch"
        
        print("  ✓ Compressed data embedding successful")
        tests_passed += 1
    except Exception as e:
        print(f"  ✗ Failed: {e}")
    finally:
        if test_file is not None and os.path.exists(test_file):
            os.remove(test_file)
        test_file = None
    
    # Test 3: Grayscale image
    print("\n[3/5] Testing grayscale image...")
    try:
        gray_data = np.random.randint(0, 256, (64, 64), dtype=np.uint8)
        gray_meta = ImageMetadata(
            width=64, height=64,
            image_type=ImageType.GRAYSCALE,
            color_space=ColorSpace.GRAYSCALE,
            quality=90
        )
        gray_img = Image(gray_data, gray_meta)
        
        with tempfile.NamedTemporaryFile(suffix='.raw', delete=False) as tmp:
            test_file = tmp.name
        
        RawFormat.save(gray_img, test_file)
        loaded_gray, _ = RawFormat.load(test_file)
        
        assert np.array_equal(gray_img.data, loaded_gray.data), "Grayscale data mismatch"
        assert loaded_gray.metadata.image_type == ImageType.GRAYSCALE
        
        print("  ✓ Grayscale image save/load successful")
        tests_passed += 1
    except Exception as e:
        print(f"  ✗ Failed: {e}")
    finally:
        if test_file is not None and os.path.exists(test_file):
            os.remove(test_file)
        test_file = None
    
    # Test 4: Quantization table scaling
    print("\n[4/5] Testing quantization table scaling...")
    try:
        q_high = create_quantization_table(90)
        q_low = create_quantization_table(10)
        
        # High quality should have smaller values (less quantization)
        assert np.mean(q_high) < np.mean(q_low), "Quality scaling logic error"
        
        print("  ✓ Quantization table scaling correct")
        tests_passed += 1
    except Exception as e:
        print(f"  ✗ Failed: {e}")
    
    # Test 5: File info reading
    print("\n[5/5] Testing file info reading...")
    try:
        # Create img if not available from Test 1
        if img is None:
            data = np.random.randint(0, 256, (100, 100, 3), dtype=np.uint8)
            metadata = ImageMetadata(
                width=100, height=100,
                image_type=ImageType.COLOR,
                color_space=ColorSpace.RGB,
                quality=85
            )
            img = Image(data, metadata)
        
        with tempfile.NamedTemporaryFile(suffix='.raw', delete=False) as tmp:
            test_file = tmp.name
        
        RawFormat.save(img, test_file)
        info = RawFormat.get_file_info(test_file)
        
        assert info['valid'], "File info reports invalid"
        assert info['width'] == 100, "Width in file info incorrect"
        assert info['height'] == 100, "Height in file info incorrect"
        
        print("  ✓ File info reading successful")
        tests_passed += 1
    except Exception as e:
        print(f"  ✗ Failed: {e}")
    finally:
        if test_file is not None and os.path.exists(test_file):
            os.remove(test_file)
    
    # Summary
    print("\n" + "=" * 60)
    print(f"Tests passed: {tests_passed}/{total_tests}")
    print("=" * 60)
    
    return tests_passed == total_tests


# ============================================================================
# Main
# ============================================================================

if __name__ == "__main__":
    # Run validation
    if validate_raw_format():
        print("\n✓ All validation tests passed!\n")
        
        # Create test images
        result = save_test_images()
        
        print("\nTest images created successfully!")
        print(f"Files saved in: {os.path.abspath('test_data')}")
    else:
        print("\n✗ Some tests failed. Please check the implementation.")