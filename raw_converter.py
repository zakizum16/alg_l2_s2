import os
from pathlib import Path
from PIL import Image as PILImage
import numpy as np
from raw_lib import RawFormat, Image as RawImage, ImageMetadata, ImageType, ColorSpace

def convert(img_path, raw_path):
    pil = PILImage.open(img_path)
    if pil.mode == 'RGBA':
        pil = pil.convert('RGB')
    if pil.mode == 'RGB':
        data = np.array(pil)
        img_type = ImageType.COLOR
        cs = ColorSpace.RGB
    elif pil.mode == 'L':
        data = np.array(pil)
        img_type = ImageType.GRAYSCALE
        cs = ColorSpace.GRAYSCALE
    elif pil.mode == '1':
        data = (np.array(pil) * 255).astype(np.uint8)
        img_type = ImageType.BINARY
        cs = ColorSpace.BINARY
    else:
        pil = pil.convert('RGB')
        data = np.array(pil)
        img_type = ImageType.COLOR
        cs = ColorSpace.RGB
    meta = ImageMetadata(pil.width, pil.height, img_type, cs)
    RawFormat.save(RawImage(data, meta), str(raw_path))

input_folder = Path("test_png")
raw_folder = Path("test_data")
raw_folder.mkdir(exist_ok=True)

extensions = (".png", ".jpg", ".jpeg")
files = [f for f in input_folder.glob("*") if f.suffix.lower() in extensions]
for i, f in enumerate(files, 1):
    print(f"{i}. {f.name}")
choice = int(input("выберите файл: ")) - 1
selected = files[choice]
raw_path = raw_folder / (selected.stem + ".raw")
convert(selected, raw_path)
print(f"сохранено: {raw_path}")