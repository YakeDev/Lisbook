"""Prepare test-only Windows portable folders; no installer or signing."""
import argparse, hashlib, json, shutil
from pathlib import Path
HERE=Path(__file__).resolve().parent
def measure(p):return sum(f.stat().st_size for f in p.rglob("*") if f.is_file())
def main():
    p=argparse.ArgumentParser();p.add_argument("output",type=Path);a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=False)
    electron=out/"Electron";tauri=out/"Tauri"
    runtime=HERE/"electron"/"node_modules"/"electron"/"dist"
    if not (runtime/"electron.exe").is_file():raise FileNotFoundError("Electron distribution missing")
    shutil.copytree(runtime,electron)
    app=electron/"resources"/"app";app.mkdir()
    for name in ["main.cjs","package.json"]:shutil.copy2(HERE/"electron"/name,app/name)
    shutil.copytree(HERE/"frontend",app/"frontend")
    # main.cjs resolves staged frontend adjacent to app in source or inside packaged app.
    tauri.mkdir()
    shutil.copy2(HERE/"tauri"/"src-tauri"/"target"/"release"/"lisbook-tauri-poc.exe",tauri/"lisbook-tauri-poc.exe")
    shutil.copy2(HERE/"README.md",out/"README.md")
    shutil.copy2(HERE/"manual-test-plan.md",out/"manual-test-plan.md")
    shutil.copy2(HERE/"windows-measure.ps1",out/"windows-measure.ps1")
    # Include a small valid common WAV, not any copyrighted media.
    import wave
    with wave.open(str(out/"playback.wav"),"wb") as w:w.setnchannels(1);w.setsampwidth(2);w.setframerate(8000);w.writeframes(b"\0\0"*8000*60)
    result={"electron_distribution_bytes":measure(electron),"tauri_distribution_bytes":measure(tauri),"scope":"uncompressed portable files; Electron includes runtime, Tauri needs system WebView2; not installer size"}
    (out/"sizes.json").write_text(json.dumps(result,indent=2),encoding="utf-8");print(json.dumps(result,indent=2))
    files=[]
    for path in sorted(out.rglob("*")):
        if path.is_file():
            h=hashlib.sha256()
            with path.open("rb") as stream:
                for chunk in iter(lambda:stream.read(1048576),b""):h.update(chunk)
            files.append(h.hexdigest()+"  "+path.relative_to(out).as_posix())
    (out/"SHA256SUMS.txt").write_text("\n".join(files)+"\n",encoding="utf-8")
if __name__=="__main__":main()
