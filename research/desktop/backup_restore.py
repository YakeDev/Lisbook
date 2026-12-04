"""POC-09/10: verify migration manifest and back up portable metadata, no destructive operations."""
from pathlib import Path
import hashlib
import json
import os
import shutil
import tempfile

def hash_file(path):
    h=hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda:stream.read(1024*1024),b""):h.update(chunk)
    return h.hexdigest()

def safe_file(root,relative):
    if not isinstance(relative,str) or "\\" in relative or ":" in relative or "\0" in relative or any(p in ("",".","..") for p in relative.split("/")):
        raise ValueError("unsafe relative path")
    base=root.resolve(strict=True);p=base
    for part in relative.split("/"):
        p=p/part
        if p.is_symlink() or (hasattr(p,"is_junction") and p.is_junction()):raise ValueError("linked path")
        if not p.resolve(strict=True).is_relative_to(base):raise ValueError("escaped root")
    if not p.is_file():raise ValueError("not a file")
    return p

def verify_export(root):
    root=Path(root)
    if root.is_symlink() or (hasattr(root,"is_junction") and root.is_junction()):raise ValueError("linked root")
    manifest=json.loads(safe_file(root,"manifest.json").read_text(encoding="utf-8"))
    if manifest.get("version")!=1 or not isinstance(manifest.get("books"),list):raise ValueError("invalid manifest")
    seen=set()
    for book in manifest["books"]:
        if not isinstance(book.get("title"),str) or not isinstance(book.get("files"),list):raise ValueError("invalid book")
        for entry in book["files"]:
            path=entry["path"]
            if path in seen:raise ValueError("duplicate reference")
            seen.add(path);p=safe_file(root,path)
            if p.stat().st_size!=entry["size"] or hash_file(p)!=entry["sha256"]:raise ValueError("checksum mismatch")
    return manifest

def canonical(data):return json.dumps(data,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode("utf-8")
def backup_metadata(data,destination):
    payload=canonical(data);envelope={"version":1,"sha256":hashlib.sha256(payload).hexdigest(),"metadata":data}
    with Path(destination).open("xb") as h:h.write(canonical(envelope))
def restore_metadata(source,destination):
    envelope=json.loads(Path(source).read_text(encoding="utf-8"))
    if envelope.get("version")!=1 or not isinstance(envelope.get("metadata"),dict):raise ValueError("invalid backup")
    data=canonical(envelope["metadata"])
    if hashlib.sha256(data).hexdigest()!=envelope["sha256"]:raise ValueError("invalid checksum")
    with Path(destination).open("xb") as h:h.write(data)

def import_export(source,destination):
    source,destination=Path(source),Path(destination)
    manifest=verify_export(source)
    destination.mkdir(exist_ok=False)
    try:
        for book in manifest["books"]:
            for entry in book["files"]:
                src=safe_file(source,entry["path"]);dst=destination/entry["path"]
                dst.parent.mkdir(parents=True,exist_ok=True)
                with src.open("rb") as a,dst.open("xb") as b:shutil.copyfileobj(a,b,1024*1024)
        (destination/"manifest.json").write_bytes(canonical(manifest))
        verify_export(destination)
    except Exception:
        shutil.rmtree(destination);raise
    return manifest

def test():
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp);source=p/"export";source.mkdir();(source/"book-0001").mkdir()
        data=source/"book-0001"/"0001-test.wav";data.write_bytes(b"synthetic audio")
        entry={"path":"book-0001/0001-test.wav","size":data.stat().st_size,"sha256":hash_file(data)}
        manifest={"version":1,"books":[{"title":"Test","files":[entry]}]}
        (source/"manifest.json").write_bytes(canonical(manifest))
        assert import_export(source,p/"import")==manifest and data.exists()
        backup_metadata({"favorites":["Test"],"progress":42,"notes":["note"]},p/"backup.json")
        restore_metadata(p/"backup.json",p/"restored.json")
        assert json.loads((p/"restored.json").read_text())["progress"]==42
        for bad in ["../outside","/etc/passwd","C:/Windows/file","book-0001/../manifest.json"]:
            try:safe_file(source,bad)
            except (ValueError,FileNotFoundError):pass
            else:raise AssertionError("unsafe path accepted")
        data.write_bytes(b"tampered")
        try:verify_export(source)
        except ValueError:pass
        else:raise AssertionError("corrupt export accepted")
        backup=json.loads((p/"backup.json").read_text());backup["metadata"]["progress"]=99;(p/"backup.json").write_bytes(canonical(backup))
        try:restore_metadata(p/"backup.json",p/"bad.json")
        except ValueError:pass
        else:raise AssertionError("corrupt backup accepted")
        assert not (p/"bad.json").exists()
        print("Migration, checksum, no-overwrite restoration and traversal tests passed")
if __name__=="__main__":test()
