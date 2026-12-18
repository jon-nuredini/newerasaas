"""Create a minimal experimental Windows icon without external assets."""
import struct
import zlib
from pathlib import Path

size = 32
raw = b''.join(b'\0' + b'\x2a\x36\x45\xff' * size for _ in range(size))
def chunk(kind, data):
    return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data) & 0xffffffff)
png = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', size, size, 8, 6, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b'')
header = struct.pack('<HHH', 0, 1, 1) + struct.pack('<BBBBHHII', size, size, 0, 0, 1, 32, len(png), 22)
path = Path('src-tauri/icons/icon.ico')
path.parent.mkdir(parents=True, exist_ok=True)
path.write_bytes(header + png)
