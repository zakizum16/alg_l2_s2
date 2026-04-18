"""JPEG-like image compressor demonstration."""
import numpy as np
from base import Image, ImageMetadata, ImageType, ColorSpace
from compressor import JPEGLikeCompressor
from raw_format import RawFormat


def demo_simple():
    """Demonstrate compression with a simple test image."""
    print("\n" + "="*60)
    print("JPEG-LIKE COMPRESSOR DEMO")
    print("="*60)
    
    test = np.zeros((256, 256, 3), dtype=np.uint8)
    test[:128, :128] = [255, 0, 0]      # Red
    test[:128, 128:] = [0, 255, 0]      # Green
    test[128:, :128] = [0, 0, 255]      # Blue
    test[128:, 128:] = [255, 255, 0]    # Yellow
    
    meta = ImageMetadata(256, 256, ImageType.COLOR, ColorSpace.RGB)
    img = Image(test, meta)
    
    print(f"\nImage: {img.width}×{img.height}, {img.data.nbytes:,} bytes")
    print("\nQuality | Size (B) | Ratio  | Description")
    print("--------|----------|--------|------------------")
    
    for quality in [50, 75, 95]:
        try:
            comp = JPEGLikeCompressor(quality=quality)
            print(f"  {quality:3d}   | Compressing... ", end="", flush=True)
            compressed = comp.compress(img)
            ratio = img.data.nbytes / len(compressed)
            print(f"{len(compressed):8d} | {ratio:5.2f}x | ", end="", flush=True)
            
            print("Decompressing... ", end="", flush=True)
            decompressed = comp.decompress(compressed)
            error = np.mean(np.abs(img.data.astype(float) - decompressed.data.astype(float)))
            
            if error < 5:
                print("Excellent")
            elif error < 10:
                print("Good")
            else:
                print("Fair")
        except Exception as e:
            print(f"ERROR: {e}")
            import traceback
            traceback.print_exc()
    
    print("\n✓ Demo complete!")


def demo_load_test():
    """Demonstrate compression on test data."""
    test_file = r"test_data\small_256.raw"
    
    try:
        img, _ = RawFormat.load(test_file)
        print(f"\nLoaded: {test_file}")
        print(f"Size: {img.width}×{img.height}, {img.data.nbytes:,} bytes")
        
        comp = JPEGLikeCompressor(quality=75)
        compressed = comp.compress(img)
        ratio = img.data.nbytes / len(compressed)
        
        print(f"Compressed: {len(compressed):,} bytes ({ratio:.2f}x)")
        
        # Verify round-trip
        decompressed = comp.decompress(compressed)
        assert decompressed.data.shape == img.data.shape
        print("✓ Round-trip successful!")
        
    except Exception as e:
        print(f"Error: {e}")


if __name__ == "__main__":
    demo_simple()
    print("\n")
    demo_load_test()
