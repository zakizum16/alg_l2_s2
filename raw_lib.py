"""работа с raw форматом: заголовок (1 byte тип + 2 byte ширина + 2 byte высота) + данные."""
import os
import struct
import numpy as np
from PIL import Image
from typing import Tuple, Optional
from dataclasses import dataclass
from enum import Enum

class ImageType(Enum):
    COLOR = 0
    GRAYSCALE = 1
    BINARY = 2

class ColorSpace(Enum):
    RGB = 0
    GRAYSCALE = 1
    BINARY = 2

@dataclass
class ImageMetadata:
    width: int
    height: int
    image_type: ImageType
    color_space: ColorSpace
    quality: int = 85
    quantization_table: Optional[np.ndarray] = None

class Image:
    def __init__(self, data: np.ndarray, metadata: ImageMetadata):
        self.data = data
        self.metadata = metadata

class RawFormat:
    @staticmethod
    def load(filepath: str) -> Tuple[Image, bytes]:
        with open(filepath, 'rb') as f:
            data = f.read()
        if len(data) < 5:
            raise ValueError("файл слишком мал")
        img_type = data[0]
        width = (data[1] << 8) | data[2]   # big-endian
        height = (data[3] << 8) | data[4]
        pixel_bytes = data[5:]

        if img_type == 0:          # ч/б (1 бит на пиксель, упаковано)
            total_bits = width * height
            expected = (total_bits + 7) // 8
            if len(pixel_bytes) < expected:
                raise ValueError("недостаточно данных для ч/б")
            bits = ''.join(f'{b:08b}' for b in pixel_bytes[:expected])
            bits = bits[:total_bits]
            arr = np.array([255 if b == '1' else 0 for b in bits], dtype=np.uint8).reshape(height, width)
            meta = ImageMetadata(width, height, ImageType.BINARY, ColorSpace.BINARY)
            return Image(arr, meta), b''
        elif img_type == 1:         # grayscale
            expected = width * height
            if len(pixel_bytes) < expected:
                raise ValueError("недостаточно данных для grayscale")
            arr = np.frombuffer(pixel_bytes[:expected], dtype=np.uint8).reshape(height, width)
            meta = ImageMetadata(width, height, ImageType.GRAYSCALE, ColorSpace.GRAYSCALE)
            return Image(arr, meta), b''
        elif img_type == 2:         # rgb
            expected = width * height * 3
            if len(pixel_bytes) < expected:
                raise ValueError("недостаточно данных для rgb")
            arr = np.frombuffer(pixel_bytes[:expected], dtype=np.uint8).reshape(height, width, 3)
            meta = ImageMetadata(width, height, ImageType.COLOR, ColorSpace.RGB)
            return Image(arr, meta), b''
        else:
            raise ValueError(f"неизвестный тип: {img_type}")

    @staticmethod
    def save(image: Image, filepath: str, compressed_data: Optional[bytes] = None) -> int:
        with open(filepath, 'wb') as f:
            if image.metadata.image_type == ImageType.BINARY:
                img_type = 0
                bin_arr = (image.data > 128).astype(np.uint8).flatten()
                bits = ''.join(str(b) for b in bin_arr)
                if len(bits) % 8:
                    bits += '0' * (8 - len(bits) % 8)
                pixel_bytes = bytes(int(bits[i:i+8], 2) for i in range(0, len(bits), 8))
            elif image.metadata.image_type == ImageType.GRAYSCALE:
                img_type = 1
                pixel_bytes = image.data.tobytes()
            else:  # COLOR
                img_type = 2
                pixel_bytes = image.data.tobytes()
            f.write(struct.pack('B', img_type))
            f.write(struct.pack('>H', image.metadata.width))
            f.write(struct.pack('>H', image.metadata.height))
            f.write(pixel_bytes)
            size = f.tell()
        return size

def show_raw(file_path):
    """простой просмотр raw файла (информация + дамп)"""
    with open(file_path, 'rb') as f:
        data = f.read()
    print(f"\n{os.path.basename(file_path)} ({len(data)} байт)")
    print("-"*50)
    print("hex (первые 64):")
    for i in range(0, min(64, len(data)), 16):
        hex_part = ' '.join(f'{b:02X}' for b in data[i:i+16])
        print(f"  {hex_part}")
    print("\nбиты (первые 32 байта):")
    for i in range(min(32, len(data))):
        print(f"  {format(data[i], '08b')}")
    if len(data) >= 5:
        img_type = data[0]
        width = (data[1] << 8) | data[2]
        height = (data[3] << 8) | data[4]
        print(f"\nтип: {img_type}, ширина: {width}, высота: {height}")