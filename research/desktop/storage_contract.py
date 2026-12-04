"""Identical black-box tests for Node and Rust native-storage candidates.
Never runs against a real user library. Results are correctness checks, not UX benchmarks.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time

def natural(text):
    return [int(x) if x.isdigit() else x.lower() for x in re.split(r"(\d+)",text)]

def invoke(command,*args,ok=True):
    p=subprocess.run([*command,*map(str,args)],capture_output=True,text=True,timeout=120)
    if not ok:
        assert p.returncode != 0,(args,p.stdout)
        return
    assert p.returncode==0,(args,p.stderr)
    return json.loads(p.stdout)

def contract(command,count):
    with tempfile.TemporaryDirectory(prefix="lisbook-poc-") as tmp:
        base=Path(tmp);root=base/"library";root.mkdir()
        init=invoke(command,"init",root)
        assert len(init["folders"])==7
        marker=root/"Audiobooks"/"keep.txt";marker.write_text("keep")
        assert invoke(command,"init",root)==init and marker.read_text()=="keep"
        bad=base/"bad";bad.mkdir();(bad/"Audiobooks").write_text("do not overwrite")
        invoke(command,"init",bad,ok=False);assert (bad/"Audiobooks").read_text()=="do not overwrite"
        for i in range(count):
            dest=root/"Audiobooks"/f"Book {i//100+1}";dest.mkdir(exist_ok=True)
            (dest/f"Chapter {i%100+1}.mp3").write_bytes(b"synthetic indexing placeholder")
        start=time.perf_counter();snapshot=invoke(command,"scan",root);elapsed=time.perf_counter()-start
        assert len(snapshot["items"])==count and not snapshot["errors"],snapshot["errors"]
        paths=[x["path"] for x in snapshot["items"]]
        first=[x for x in paths if x.startswith("Audiobooks/Book 1/")]
        assert first==sorted(first,key=natural)
        assert first[0].endswith("Chapter 1.mp3") and first[1].endswith("Chapter 2.mp3")
        # Watcher must reconcile actual added, changed, removed files even if notifications are lost.
        proc=subprocess.Popen([*command,"watch",str(root),"1600"],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        try:
            assert proc.stderr.readline().strip()=="READY"
            (root/"Inbox"/"new.pdf").write_bytes(b"new")
            old=root/"Audiobooks"/"Book 1"/"Chapter 1.mp3";old.rename(old.with_name("Renamed.mp3"))
            (root/"Audiobooks"/"Book 1"/"Chapter 2.mp3").write_bytes(b"modified")
            stdout,stderr=proc.communicate(timeout=30);assert proc.returncode==0,stderr
            delta=json.loads(stdout)
            assert "Inbox/new.pdf" in delta["added"]
            assert "Audiobooks/Book 1/Chapter 1.mp3" in delta["removed"]
            assert "Audiobooks/Book 1/Renamed.mp3" in delta["added"]
            assert "Audiobooks/Book 1/Chapter 2.mp3" in delta["changed"]
        finally:
            if proc.poll() is None:proc.kill();proc.wait()
        # Missing root cannot be confused with an empty successful scan.
        offline=base/"disconnected";root.rename(offline)
        invoke(command,"scan",root,ok=False);root=offline
        assert len(invoke(command,"scan",root)["items"])==count+1
        # Sparse 2 GiB file: bounded random read, not proof of media decoding.
        large=root/"Videos"/"large.mp4"
        with large.open("wb") as h:
            h.seek(2*1024**3-4);h.write(b"TAIL")
        result=invoke(command,"range",root,"Videos/large.mp4",2*1024**3-4,16)
        assert result=={"bytes":4,"sha256":hashlib.sha256(b"TAIL").hexdigest()}
        invoke(command,"range",root,"../bad/Audiobooks",0,16,ok=False)
        invoke(command,"range",root,"Videos/large.mp4",0,1048577,ok=False)
        try:(root/"Inbox"/"escape").symlink_to(base/"bad",target_is_directory=True)
        except OSError:link_test="skipped: symlink privilege unavailable"
        else:
            invoke(command,"range",root,"Inbox/escape/Audiobooks",0,16,ok=False)
            assert not any("escape" in i["path"] for i in invoke(command,"scan",root)["items"])
            link_test="passed"
        print(json.dumps({"files":count,"scan_seconds":round(elapsed,3),"watch":delta["backend"],"events":delta["events"],"range":"passed","disconnect":"simulated rename passed","symlink":link_test},indent=2))

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--count",type=int,default=10000);p.add_argument("command",nargs=argparse.REMAINDER);a=p.parse_args()
    if a.command and a.command[0]=="--":a.command.pop(0)
    assert a.command and a.count>=2
    contract(a.command,a.count)
