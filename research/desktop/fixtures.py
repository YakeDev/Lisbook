"""Generate non-personal deterministic benchmark fixtures in a new directory."""
import argparse
from pathlib import Path
import wave

def generate(root, count=10000):
    root.mkdir(parents=True, exist_ok=False)
    for i in range(count):
        folder=root/"Audiobooks"/f"Book {i//100+1}"
        folder.mkdir(parents=True,exist_ok=True)
        (folder/f"Chapter {i%100+1}.mp3").write_bytes(b"INDEXING FIXTURE - NOT AUDIO\n")
    with wave.open(str(root/"playback.wav"),"wb") as out:
        out.setnchannels(1);out.setsampwidth(2);out.setframerate(8000)
        out.writeframes(b"\x00\x00"*8000*60)
    assert len(list((root/"Audiobooks").rglob("*.mp3")))==count
    print(f"Generated {count} indexing placeholders and one valid 60-second WAV")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("directory",type=Path)
    p.add_argument("--count",type=int,default=10000)
    args=p.parse_args()
    if not 1<=args.count<=100000: p.error("count must be 1–100000")
    generate(args.directory,args.count)
