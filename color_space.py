"""
Color space conversions: RGB <-> YCbCr
Implements ITU-R BT.601 standard
"""

import numpy as np
from base import ColorSpace, ColorSpaceConverter, Image, ImageType, ImageMetadata


class RGBToYCbCrConverter(ColorSpaceConverter):
    """Convert between RGB and YCbCr color spaces."""
    
    # ITU-R BT.601 conversion coefficients
    RGB_TO_YCbCr = np.array([
        [0.299, 0.587, 0.114],
        [-0.168736, -0.331264, 0.5],
        [0.5, -0.418688, -0.081312]
    ], dtype=np.float32)
    
    YCbCr_TO_RGB = np.array([
        [1.0, 0.0, 1.402],
        [1.0, -0.34414, -0.71414],
        [1.0, 1.772, 0.0]
    ], dtype=np.float32)
    
    def rgb_to_target(self, rgb_image: Image) -> Image:
        """
        Convert RGB to YCbCr.
        
        Formula:
            Y  = 0.299*R + 0.587*G + 0.114*B
            Cb = -0.168736*R - 0.331264*G + 0.5*B + 128
            Cr = 0.5*R - 0.418688*G - 0.081312*B + 128
        
        Time complexity: O(H*W*3)
        Space complexity: O(H*W*3)
        """
        assert rgb_image.metadata.color_space == ColorSpace.RGB, \
            "Input must be RGB"
        assert len(rgb_image.data.shape) == 3, \
            "RGB image must have 3 channels"
        
        rgb = rgb_image.data.astype(np.float32)
        ycbcr = np.zeros_like(rgb)
        
        # Y channel
        ycbcr[:, :, 0] = (
            0.299 * rgb[:, :, 0] +
            0.587 * rgb[:, :, 1] +
            0.114 * rgb[:, :, 2]
        )
        
        # Cb channel
        ycbcr[:, :, 1] = (
            -0.168736 * rgb[:, :, 0] -
            0.331264 * rgb[:, :, 1] +
            0.5 * rgb[:, :, 2] +
            128
        )
        
        # Cr channel
        ycbcr[:, :, 2] = (
            0.5 * rgb[:, :, 0] -
            0.418688 * rgb[:, :, 1] -
            0.081312 * rgb[:, :, 2] +
            128
        )
        
        ycbcr = np.clip(ycbcr, 0, 255).astype(np.uint8)
        
        new_metadata = ImageMetadata(
            width=rgb_image.metadata.width,
            height=rgb_image.metadata.height,
            image_type=ImageType.COLOR,
            color_space=ColorSpace.YCbCr,
            quality=rgb_image.metadata.quality
        )
        
        return Image(ycbcr, new_metadata)
    
    def target_to_rgb(self, target_image: Image) -> Image:
        """
        Convert YCbCr to RGB.
        
        Formula:
            R = Y + 1.402*(Cr - 128)
            G = Y - 0.34414*(Cb - 128) - 0.71414*(Cr - 128)
            B = Y + 1.772*(Cb - 128)
        
        Time complexity: O(H*W*3)
        Space complexity: O(H*W*3)
        """
        assert target_image.metadata.color_space == ColorSpace.YCbCr, \
            "Input must be YCbCr"
        
        ycbcr = target_image.data.astype(np.float32)
        rgb = np.zeros_like(ycbcr)
        
        y = ycbcr[:, :, 0]
        cb = ycbcr[:, :, 1] - 128
        cr = ycbcr[:, :, 2] - 128
        
        # R channel
        rgb[:, :, 0] = y + 1.402 * cr
        
        # G channel
        rgb[:, :, 1] = y - 0.34414 * cb - 0.71414 * cr
        
        # B channel
        rgb[:, :, 2] = y + 1.772 * cb
        
        rgb = np.clip(rgb, 0, 255).astype(np.uint8)
        
        new_metadata = ImageMetadata(
            width=target_image.metadata.width,
            height=target_image.metadata.height,
            image_type=ImageType.COLOR,
            color_space=ColorSpace.RGB,
            quality=target_image.metadata.quality
        )
        
        return Image(rgb, new_metadata)
    
    @staticmethod
    def rgb_to_grayscale(rgb_image: Image) -> Image:
        """Convert RGB to grayscale using ITU-R BT.601."""
        assert len(rgb_image.data.shape) == 3, "Input must be color image"
        
        rgb = rgb_image.data.astype(np.float32)
        gray = (
            0.299 * rgb[:, :, 0] +
            0.587 * rgb[:, :, 1] +
            0.114 * rgb[:, :, 2]
        ).astype(np.uint8)
        
        new_metadata = ImageMetadata(
            width=rgb_image.metadata.width,
            height=rgb_image.metadata.height,
            image_type=ImageType.GRAYSCALE,
            color_space=ColorSpace.GRAYSCALE,
            quality=rgb_image.metadata.quality
        )
        
        return Image(gray, new_metadata)
    
    @staticmethod
    def grayscale_to_binary(gray_image: Image, dither: bool = False) -> Image:
        """
        Convert grayscale to binary (black and white).
        
        Args:
            gray_image: Grayscale image
            dither: Apply dithering (not implemented - simple thresholding only)
        
        Returns:
            Binary image (values 0 or 255)
        """
        assert gray_image.metadata.color_space == ColorSpace.GRAYSCALE, \
            "Input must be grayscale"
        
        # Simple thresholding at 128
        gray = gray_image.data
        binary = ((gray // 128) * 255).astype(np.uint8)
        
        new_metadata = ImageMetadata(
            width=gray_image.metadata.width,
            height=gray_image.metadata.height,
            image_type=ImageType.BINARY,
            color_space=ColorSpace.BINARY,
            quality=gray_image.metadata.quality
        )
        
        return Image(binary, new_metadata)


def validate_rgb_ycbcr_conversion():
    """Test RGB <-> YCbCr conversion correctness."""
    print("Testing RGB <-> YCbCr conversion...")
    
    converter = RGBToYCbCrConverter()
    
    # Test case 1: Pure red
    rgb_data = np.zeros((10, 10, 3), dtype=np.uint8)
    rgb_data[:, :, 0] = 255  # Red channel
    
    rgb_meta = ImageMetadata(
        width=10, height=10,
        image_type=ImageType.COLOR,
        color_space=ColorSpace.RGB
    )
    rgb_img = Image(rgb_data, rgb_meta)
    
    # Convert to YCbCr and back
    ycbcr_img = converter.rgb_to_target(rgb_img)
    rgb_reconstructed = converter.target_to_rgb(ycbcr_img)
    
    # Check if reconstruction is close to original
    error = np.mean(np.abs(rgb_img.data.astype(float) - 
                           rgb_reconstructed.data.astype(float)))
    print(f"  Pure red - Reconstruction error: {error:.2f}")
    assert error < 2, f"Reconstruction error too high: {error}"
    
    # Test case 2: Grayscale
    gray_data = np.arange(256, dtype=np.uint8).reshape(16, 16)
    gray_meta = ImageMetadata(
        width=16, height=16,
        image_type=ImageType.GRAYSCALE,
        color_space=ColorSpace.GRAYSCALE
    )
    gray_img = Image(gray_data, gray_meta)
    
    gray_to_rgb = np.stack([gray_img.data] * 3, axis=2)
    rgb_from_gray = Image(gray_to_rgb, ImageMetadata(
        width=16, height=16,
        image_type=ImageType.COLOR,
        color_space=ColorSpace.RGB
    ))
    
    ycbcr = converter.rgb_to_target(rgb_from_gray)
    reconstructed = converter.target_to_rgb(ycbcr)
    
    error = np.mean(np.abs(rgb_from_gray.data.astype(float) - 
                           reconstructed.data.astype(float)))
    print(f"  Grayscale - Reconstruction error: {error:.2f}")
    
    print("✓ Color space conversion tests passed\n")


if __name__ == "__main__":
    validate_rgb_ycbcr_conversion()
