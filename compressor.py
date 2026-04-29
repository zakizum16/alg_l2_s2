"""JPEG-like image compressor."""
import numpy as np
import struct
from typing import List, Tuple, Union
from base import Image, ImageMetadata, ImageType, ColorSpace, split_into_blocks, create_quantization_table, merge_blocks
from color_space import RGBToYCbCrConverter
from dct import DCTTransformer2D, Quantizer2D
from zigzag import ZigzagTraversal, AC_DC_Separator
from encoding import DifferentialCoder, RLECoder, HuffmanCoder


class JPEGLikeCompressor:
    """JPEG-like image compressor."""
    
    def __init__(self, quality: int = 85):
        self.quality = np.clip(quality, 1, 100)
        self.q_table = create_quantization_table(self.quality)
        self.converter = RGBToYCbCrConverter()
        self.dct = DCTTransformer2D()
        self.quantizer = Quantizer2D()
        self.zigzag_indices = ZigzagTraversal.create_zigzag_indices(8)[1:]  # Cache AC indices

    @staticmethod
    def _is_color_like(image) -> bool:
        if hasattr(image, "is_color"):
            try:
                return bool(image.is_color)
            except Exception:
                pass
        meta = getattr(image, "metadata", None)
        image_type = getattr(meta, "image_type", None)
        if image_type is not None and getattr(image_type, "name", None) == "COLOR":
            return True
        data = getattr(image, "data", None)
        return isinstance(data, np.ndarray) and data.ndim == 3 and data.shape[2] == 3
    
    def _process_channel_blocks(self, channel_data: np.ndarray) -> Tuple[List[int], List[List[Tuple[int, int]]]]:
        """Process blocks for a single channel, return DC values and RLE-encoded AC."""
        blocks, _ = split_into_blocks(channel_data, 8)
        ch_dc = []
        ch_ac_rle = []
        
        for block in blocks:
            # Shift by 128 before DCT (JPEG standard)
            dct_coeff = self.dct.forward_dct(block.astype(np.float32) - 128)
            quant = self.quantizer.quantize(dct_coeff, self.q_table)
            
            ch_dc.append(int(quant[0, 0]))
            ac = AC_DC_Separator.get_ac_coefficients(quant)
            ch_ac_rle.append(RLECoder.encode_ac(ac))
        
        return ch_dc, ch_ac_rle
    
    def compress(self, image) -> bytes:
        """Compress image to bytes."""
        is_color = self._is_color_like(image)
        color_space_name = getattr(getattr(image, "metadata", None), "color_space", None)
        color_space_name = getattr(color_space_name, "name", str(color_space_name))
        
        # Convert to YCbCr
        if color_space_name == "RGB":
            ycbcr = self.converter.rgb_to_target(image)
        else:
            ycbcr = image
        
        # Process channels separately
        if is_color:
            channels = [ycbcr.data[:, :, i] for i in range(3)]
        else:
            channels = [ycbcr.data]
        
        data = bytearray()
        
        # Header
        data.append(self.quality)
        data.append(len(channels))
        data.extend(struct.pack('<HH', image.width, image.height))
        
        # Process each channel independently
        channels_dc = []
        channels_ac_rle = []
        
        for channel in channels:
            dc_vals, ac_rle = self._process_channel_blocks(channel)
            channels_dc.append(dc_vals)
            channels_ac_rle.append(ac_rle)
        
        # Encode DC coefficients (separately per channel)
        dc_encoded_channels = []
        for ch_dc in channels_dc:
            dc_diff = DifferentialCoder.encode_dc(np.array(ch_dc))
            dc_encoded_channels.append(HuffmanCoder.encode_dc_huffman(dc_diff))
        
        # Encode AC coefficients
        ac_encoded_channels = []
        for ch_ac_rle in channels_ac_rle:
            ch_encoded = []
            for rle_list in ch_ac_rle:
                encoded_block = HuffmanCoder.encode_ac_huffman(rle_list)
                ch_encoded.append(encoded_block)
            ac_encoded_channels.append(ch_encoded)
        
        # Write DC section
        # Format: [num_channels][len_ch0][data_ch0][len_ch1][data_ch1]...
        data.append(len(channels_dc))
        for dc_enc in dc_encoded_channels:
            data.extend(struct.pack('<I', len(dc_enc)))
            data.extend(dc_enc)
        
        # Write AC section
        # Format: [num_channels][num_blocks_ch0][len_block0][data_block0]...
        data.append(len(ac_encoded_channels))
        for ch_encoded in ac_encoded_channels:
            data.extend(struct.pack('<I', len(ch_encoded)))
            for block_enc in ch_encoded:
                data.extend(struct.pack('<I', len(block_enc)))
                data.extend(block_enc)
        
        return bytes(data)
    
    def _safe_read(self, data: bytearray, offset: int, n: int) -> Tuple[bytes, int]:
        """Safely read n bytes from data at offset, raise if out of bounds."""
        if offset + n > len(data):
            raise ValueError(f"Attempted to read {n} bytes at offset {offset}, but only {len(data)} bytes available")
        return bytes(data[offset:offset + n]), offset + n
    
    def decompress(self, data: bytes) -> Image:
        """Decompress bytes to image."""
        data = bytearray(data)
        offset = 0
        
        # Read header
        quality_bytes, offset = self._safe_read(data, offset, 1)
        quality = quality_bytes[0]
        
        n_ch_bytes, offset = self._safe_read(data, offset, 1)
        n_ch = n_ch_bytes[0]
        
        dims_bytes, offset = self._safe_read(data, offset, 4)
        w, h = struct.unpack('<HH', dims_bytes)
        
        q_table = create_quantization_table(quality)
        n_blocks_h, n_blocks_w = (h + 7) // 8, (w + 7) // 8
        n_blocks_per_channel = n_blocks_h * n_blocks_w
        
        # Read DC section
        n_dc_channels_bytes, offset = self._safe_read(data, offset, 1)
        n_dc_channels = n_dc_channels_bytes[0]
        
        if n_dc_channels != n_ch:
            raise ValueError(f"DC channels count mismatch: {n_dc_channels} != {n_ch}")
        
        dc_encoded = []
        for _ in range(n_dc_channels):
            len_bytes, offset = self._safe_read(data, offset, 4)
            dc_len = struct.unpack('<I', len_bytes)[0]
            dc_data, offset = self._safe_read(data, offset, dc_len)
            dc_encoded.append(dc_data)
        
        # Decode DC for each channel
        channels_dc = []
        for dc_enc in dc_encoded:
            dc_diff = HuffmanCoder.decode_dc_huffman(dc_enc, max_values=n_blocks_per_channel)
            channels_dc.append(DifferentialCoder.decode_dc(dc_diff))
        
        # Read AC section
        n_ac_channels_bytes, offset = self._safe_read(data, offset, 1)
        n_ac_channels = n_ac_channels_bytes[0]
        
        if n_ac_channels != n_ch:
            raise ValueError(f"AC channels count mismatch: {n_ac_channels} != {n_ch}")
        
        ac_encoded_channels = []
        for _ in range(n_ac_channels):
            n_blocks_bytes, offset = self._safe_read(data, offset, 4)
            n_blocks = struct.unpack('<I', n_blocks_bytes)[0]
            
            if n_blocks != n_blocks_per_channel:
                raise ValueError(f"Block count mismatch: expected {n_blocks_per_channel}, got {n_blocks}")
            
            ch_encoded = []
            for _ in range(n_blocks):
                len_bytes, offset = self._safe_read(data, offset, 4)
                block_len = struct.unpack('<I', len_bytes)[0]
                block_data, offset = self._safe_read(data, offset, block_len)
                ch_encoded.append(block_data)
            ac_encoded_channels.append(ch_encoded)
        
        # Reconstruct channels
        channels = []
        
        for ch_idx in range(n_ch):
            dc_vals = channels_dc[ch_idx]
            ac_encoded = ac_encoded_channels[ch_idx]
            
            if len(dc_vals) != n_blocks_per_channel:
                raise ValueError(f"DC values count mismatch for channel {ch_idx}")
            
            blocks = []
            
            for block_idx in range(n_blocks_per_channel):
                quant = np.zeros((8, 8), dtype=np.int32)
                quant[0, 0] = dc_vals[block_idx]
                
                # Decode AC coefficients
                rle_list = HuffmanCoder.decode_ac_huffman(ac_encoded[block_idx])
                ac_full = RLECoder.decode_ac(rle_list, 63)
                
                # Place AC coefficients using zigzag order
                for i, idx in enumerate(self.zigzag_indices):
                    if i < len(ac_full):
                        quant.flat[idx] = ac_full[i]
                
                dequant = self.quantizer.dequantize(quant, q_table)
                block = np.clip(self.dct.inverse_dct(dequant) + 128, 0, 255).astype(np.uint8)
                blocks.append(block)
            
            # Merge blocks into channel
            result = np.zeros((h, w), dtype=np.uint8)
            for b_idx, block in enumerate(blocks):
                i, j = (b_idx // n_blocks_w) * 8, (b_idx % n_blocks_w) * 8
                h_end, w_end = min(i + 8, h), min(j + 8, w)
                result[i:h_end, j:w_end] = block[:h_end - i, :w_end - j]
            
            channels.append(result)
        
        # Stack and convert color space if needed
        if n_ch == 3:
            pixel_data = np.stack(channels, axis=2).astype(np.float32)
            # YCbCr -> RGB (ITU-R BT.601)
            rgb = np.zeros_like(pixel_data)
            rgb[:, :, 0] = pixel_data[:, :, 0] + 1.402 * (pixel_data[:, :, 2] - 128)
            rgb[:, :, 1] = pixel_data[:, :, 0] - 0.34414 * (pixel_data[:, :, 1] - 128) - 0.71414 * (pixel_data[:, :, 2] - 128)
            rgb[:, :, 2] = pixel_data[:, :, 0] + 1.772 * (pixel_data[:, :, 1] - 128)
            image_data = np.clip(rgb, 0, 255).astype(np.uint8)
            meta = ImageMetadata(w, h, ImageType.COLOR, ColorSpace.RGB)
        else:
            image_data = channels[0]
            meta = ImageMetadata(w, h, ImageType.GRAYSCALE, ColorSpace.GRAYSCALE)
        
        return Image(image_data, meta)
    
    def get_compression_ratio(self, original_size: int, compressed_size: int) -> float:
        """Calculate compression ratio."""
        if compressed_size == 0:
            return float('inf')
        return original_size / compressed_size