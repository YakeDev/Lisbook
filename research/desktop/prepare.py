"""Stage the exact same tracked web frontend into both experimental shells."""
from pathlib import Path
import shutil
import struct
import zlib

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ASSETS = ("index.html","explore.html","player.html","about.html","faq.html","contact.html","profile.html","scan.html","gd.html","pbd.html","fs.html","adventures.html","rdpd.html","pages/login.html","pages/signup.html","data/books.json","phase1.css","explore.js","player.js")

def chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind+data))

def icon():
    # Original solid-color 32x32 PNG inside a Windows ICO.
    raw = (b"\x00" + bytes((143,209,79,255))*32)*32
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR",struct.pack(">IIBBBBB",32,32,8,6,0,0,0)) + chunk(b"IDAT",zlib.compress(raw)) + chunk(b"IEND",b"")
    dest=HERE/"tauri"/"src-tauri"/"icons"
    dest.mkdir(parents=True,exist_ok=True)
    (dest/"icon.ico").write_bytes(struct.pack("<HHHBBBBHHII",0,1,1,32,32,0,0,1,32,len(png),22)+png)
    (dest/"icon.png").write_bytes(png)

if __name__ == "__main__":
    target=HERE/"frontend"
    for name in ASSETS:
        dest=target/name
        dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(ROOT/name,dest)
    icon()
    print(f"Staged {len(ASSETS)} identical frontend assets")
