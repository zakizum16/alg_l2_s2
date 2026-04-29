"""энтропийное кодирование: дифференциальное, rle, хаффман как в jpeg."""
import numpy as np
from typing import Dict, List, Tuple


class DifferentialCoder:
    """дифференциальное кодирование для dc коэффициентов."""
    
    @staticmethod
    def encode_dc(values: np.ndarray) -> np.ndarray:
        """
        кодирование dc коэффициентов через разности.
        первый коэффициент остается как есть, остальные становятся разностями.
        """
        if len(values) == 0:
            return values
        
        diff = np.empty_like(values)
        diff[0] = values[0]
        if len(values) > 1:
            np.subtract(values[1:], values[:-1], out=diff[1:])
        return diff
    
    @staticmethod
    def decode_dc(diff: np.ndarray) -> np.ndarray:
        """восстановление dc коэффициентов из разностей."""
        return np.cumsum(diff)


class RLECoder:
    """rle кодирование для ac коэффициентов (как в jpeg)."""
    
    @staticmethod
    def encode_ac(ac: np.ndarray) -> List[Tuple[int, int]]:
        """
        rle кодирование ac коэффициентов.
        возвращает список пар (run, value) с zrl (15,0) и eob (0,0).
        """
        codes = []
        zeros = 0
        
        for val in ac:
            if val == 0:
                zeros += 1
                if zeros == 16:          # zrl: максимум 15 нулей подряд
                    codes.append((15, 0))
                    zeros = 0
            else:
                codes.append((zeros, int(val)))
                zeros = 0
        
        codes.append((0, 0))             # eob в конце
        return codes
    
    @staticmethod
    def decode_ac(codes: List[Tuple[int, int]], max_coeffs: int = 63) -> np.ndarray:
        """
        декодирование rle кодов в массив ac.
        останавливается на eob (0,0) или при достижении max_coeffs.
        """
        result = []
        for run, value in codes:
            if run == 0 and value == 0:  # eob
                break
            
            result.extend([0] * run)     # добавляем нули
            
            if value != 0:               # добавляем ненулевое значение
                result.append(value)
            
            if len(result) >= max_coeffs:
                result = result[:max_coeffs]
                break
        
        # добиваем нулями до нужной длины при необходимости
        if len(result) < max_coeffs:
            result.extend([0] * (max_coeffs - len(result)))
        
        return np.array(result[:max_coeffs], dtype=np.int32)


class HuffmanCoder:
    """кодирование хаффмана как в jpeg (таблицы itu-t81)."""

    # dc коды хаффмана: категория -> биты
    HUFFMAN_DC: Dict[int, str] = {
        0: "00", 1: "010", 2: "011", 3: "100", 4: "101", 5: "110",
        6: "1110", 7: "11110", 8: "111110", 9: "1111110",
        10: "11111110", 11: "111111110",
    }

    # ac коды хаффмана: (run << 4) | size -> биты
    HUFFMAN_AC: Dict[int, str] = {
        0x00: "1010", 0x01: "00", 0x02: "01", 0x03: "100", 0x04: "1011",
        0x05: "11010", 0x06: "1111000", 0x07: "11111000", 0x08: "1111110110",
        0x09: "1111111110000010", 0x0A: "1111111110000011",
        0x11: "1100", 0x12: "11011", 0x13: "1111001", 0x14: "111110110",
        0x15: "11111110110", 0x16: "1111111110000100", 0x17: "1111111110000101",
        0x18: "1111111110000110", 0x19: "1111111110000111", 0x1A: "1111111110001000",
        0x21: "11100", 0x22: "11111001", 0x23: "1111110111", 0x24: "111111110100",
        0x25: "1111111110001001", 0x26: "1111111110001010", 0x27: "1111111110001011",
        0x28: "1111111110001100", 0x29: "1111111110001101", 0x2A: "1111111110001110",
        0x31: "111010", 0x32: "111110111", 0x33: "111111110101",
        0x34: "1111111110001111", 0x35: "1111111110010000", 0x36: "1111111110010001",
        0x37: "1111111110010010", 0x38: "1111111110010011", 0x39: "1111111110010100",
        0x3A: "1111111110010101", 0x41: "111011", 0x42: "1111111000",
        0x43: "1111111110010110", 0x44: "1111111110010111", 0x45: "1111111110011000",
        0x46: "1111111110011001", 0x47: "1111111110011010", 0x48: "1111111110011011",
        0x49: "1111111110011100", 0x4A: "1111111110011101", 0x51: "1111010",
        0x52: "11111110111", 0x53: "1111111110011110", 0x54: "1111111110011111",
        0x55: "1111111110100000", 0x56: "1111111110100001", 0x57: "1111111110100010",
        0x58: "1111111110100011", 0x59: "1111111110100100", 0x5A: "1111111110100101",
        0x61: "1111011", 0x62: "111111110110", 0x63: "1111111110100110",
        0x64: "1111111110100111", 0x65: "1111111110101000", 0x66: "1111111110101001",
        0x67: "1111111110101010", 0x68: "1111111110101011", 0x69: "1111111110101100",
        0x6A: "1111111110101101", 0x71: "11111010", 0x72: "111111110111",
        0x73: "1111111110101110", 0x74: "1111111110101111", 0x75: "1111111110110000",
        0x76: "1111111110110001", 0x77: "1111111110110010", 0x78: "1111111110110011",
        0x79: "1111111110110100", 0x7A: "1111111110110101", 0x81: "111111000",
        0x82: "111111111000000", 0x83: "1111111110110110", 0x84: "1111111110110111",
        0x85: "1111111110111000", 0x86: "1111111110111001", 0x87: "1111111110111010",
        0x88: "1111111110111011", 0x89: "1111111110111100", 0x8A: "1111111110111101",
        0x91: "111111001", 0x92: "1111111110111110", 0x93: "1111111110111111",
        0x94: "1111111111000000", 0x95: "1111111111000001", 0x96: "1111111111000010",
        0x97: "1111111111000011", 0x98: "1111111111000100", 0x99: "1111111111000101",
        0x9A: "1111111111000110", 0xA1: "111111010", 0xA2: "1111111111000111",
        0xA3: "1111111111001000", 0xA4: "1111111111001001", 0xA5: "1111111111001010",
        0xA6: "1111111111001011", 0xA7: "1111111111001100", 0xA8: "1111111111001101",
        0xA9: "1111111111001110", 0xAA: "1111111111001111", 0xB1: "1111111001",
        0xB2: "1111111111010000", 0xB3: "1111111111010001", 0xB4: "1111111111010010",
        0xB5: "1111111111010011", 0xB6: "1111111111010100", 0xB7: "1111111111010101",
        0xB8: "1111111111010110", 0xB9: "1111111111010111", 0xBA: "1111111111011000",
        0xC1: "1111111010", 0xC2: "1111111111011001", 0xC3: "1111111111011010",
        0xC4: "1111111111011011", 0xC5: "1111111111011100", 0xC6: "1111111111011101",
        0xC7: "1111111111011110", 0xC8: "1111111111011111", 0xC9: "1111111111100000",
        0xCA: "1111111111100001", 0xD1: "11111111000", 0xD2: "1111111111100010",
        0xD3: "1111111111100011", 0xD4: "1111111111100100", 0xD5: "1111111111100101",
        0xD6: "1111111111100110", 0xD7: "1111111111100111", 0xD8: "1111111111101000",
        0xD9: "1111111111101001", 0xDA: "1111111111101010", 0xE1: "1111111111101011",
        0xE2: "1111111111101100", 0xE3: "1111111111101101", 0xE4: "1111111111101110",
        0xE5: "1111111111101111", 0xE6: "1111111111110000", 0xE7: "1111111111110001",
        0xE8: "1111111111110010", 0xE9: "1111111111110011", 0xEA: "1111111111110100",
        0xF0: "11111111001", 0xF1: "1111111111110101", 0xF2: "1111111111110110",
        0xF3: "1111111111110111", 0xF4: "1111111111111000", 0xF5: "1111111111111001",
        0xF6: "1111111111111010", 0xF7: "1111111111111011", 0xF8: "1111111111111100",
        0xF9: "1111111111111101", 0xFA: "1111111111111110",
    }
    
    @staticmethod
    def size_category(value: int) -> int:
        """определение категории размера для значения."""
        if value == 0:
            return 0
        return int(np.ceil(np.log2(abs(value) + 1)))
    
    @staticmethod
    def encode_value(value: int, size: int) -> str:
        """кодирование значения в бинарную строку в формате jpeg."""
        if size == 0:
            return ""
        if value >= 0:
            return format(value, f'0{size}b')
        else:
            # для отрицательных: (2^size - 1 + value) в двоичном виде
            return format((1 << size) - 1 + value, f'0{size}b')
    
    @staticmethod
    def decode_value(bits: str, size: int) -> int:
        """декодирование значения из бинарной строки формата jpeg."""
        if size == 0:
            return 0
        
        value = int(bits[:size], 2)
        # первый бит: 1 -> положительное, 0 -> отрицательное
        if bits[0] == '1':
            return value
        else:
            return value - ((1 << size) - 1)
    
    @staticmethod
    def _pack_bits(bits: str) -> bytes:
        """упаковка бинарной строки в байты (добивается нулями в конце)."""
        if len(bits) == 0:
            return b''
        
        if len(bits) % 8:
            bits += "0" * (8 - len(bits) % 8)
        
        return bytes(int(bits[i:i + 8], 2) for i in range(0, len(bits), 8))
    
    @staticmethod
    def _unpack_bits(data: bytes) -> str:
        """распаковка байтов в бинарную строку."""
        return "".join(format(b, "08b") for b in data)
    
    @staticmethod
    def encode_dc_huffman(values: np.ndarray) -> bytes:
        """кодирование dc разностей через хаффман."""
        bits = ""
        for val in values:
            size = HuffmanCoder.size_category(val)
            bits += HuffmanCoder.HUFFMAN_DC[size]
            bits += HuffmanCoder.encode_value(val, size)
        return HuffmanCoder._pack_bits(bits)
    
    @staticmethod
    def decode_dc_huffman(data: bytes, max_values: int = None) -> np.ndarray:
        """декодирование dc значений из хаффмана."""
        bits = HuffmanCoder._unpack_bits(data)
        values = []
        i = 0
        reverse_table = {v: k for k, v in HuffmanCoder.HUFFMAN_DC.items()}
        
        while i < len(bits):
            if max_values is not None and len(values) >= max_values:
                break
            
            found = False
            for huff_len in range(2, 10):
                if i + huff_len > len(bits):
                    break
                
                code = bits[i:i + huff_len]
                if code in reverse_table:
                    size = reverse_table[code]
                    i += huff_len
                    
                    if i + size > len(bits):
                        break
                    
                    if size > 0:
                        mag_bits = bits[i:i + size]
                        value = HuffmanCoder.decode_value(mag_bits, size)
                        i += size
                    else:
                        value = 0
                    
                    values.append(value)
                    found = True
                    break
            
            if not found:
                break
        
        return np.array(values, dtype=np.int32)
    
    @staticmethod
    def encode_ac_huffman(codes: List[Tuple[int, int]]) -> bytes:
        """кодирование rle кодов через хаффман."""
        bits = ""
        for run, val in codes:
            size = HuffmanCoder.size_category(val)
            symbol = (run << 4) | size
            bits += HuffmanCoder.HUFFMAN_AC[symbol]
            bits += HuffmanCoder.encode_value(val, size)
        return HuffmanCoder._pack_bits(bits)
    
    @staticmethod
    def decode_ac_huffman(data: bytes) -> List[Tuple[int, int]]:
        """декодирование ac данных из хаффмана в rle коды."""
        if not data:
            return [(0, 0)]
        
        bits = HuffmanCoder._unpack_bits(data)
        codes = []
        i = 0
        reverse_table = {v: k for k, v in HuffmanCoder.HUFFMAN_AC.items()}
        
        while i < len(bits):
            found = False
            
            for huff_len in range(2, 17):
                if i + huff_len > len(bits):
                    break
                
                code = bits[i:i + huff_len]
                if code in reverse_table:
                    symbol = reverse_table[code]
                    i += huff_len
                    
                    run = (symbol >> 4) & 0x0F
                    size = symbol & 0x0F
                    
                    if run == 0 and size == 0:  # eob
                        codes.append((0, 0))
                        return codes
                    
                    if size > 0:
                        if i + size > len(bits):
                            return codes
                        
                        mag_bits = bits[i:i + size]
                        value = HuffmanCoder.decode_value(mag_bits, size)
                        i += size
                    else:
                        value = 0
                    
                    codes.append((run, value))
                    found = True
                    break
            
            if not found:
                break
        
        # добавляем eob, если его нет (не должно случаться с корректными данными)
        if not codes or codes[-1] != (0, 0):
            codes.append((0, 0))
        
        return codes