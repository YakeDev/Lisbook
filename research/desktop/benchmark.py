"""Alternating same-machine scan benchmark, no personal media or hardware claims."""
import argparse, json, platform, statistics, subprocess, tempfile, time
from pathlib import Path
from fixtures import generate
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--node",required=True,type=Path)
    p.add_argument("--rust",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    p.add_argument("--rounds",type=int,default=5)
    a=p.parse_args()
    assert 3<=a.rounds<=20
    commands={"node":["node",str(a.node.resolve())],"rust":[str(a.rust.resolve())]}
    values={k:[] for k in commands}
    with tempfile.TemporaryDirectory(prefix="lisbook-benchmark-") as tmp:
        root=Path(tmp)/"corpus";generate(root,10000)
        expected=None
        def run(k):
            nonlocal expected
            begin=time.perf_counter()
            proc=subprocess.run([*commands[k],"scan",str(root)],capture_output=True,text=True,timeout=120,check=True)
            elapsed=time.perf_counter()-begin
            result=json.loads(proc.stdout)
            assert len(result["items"])==10001 and not result["errors"]
            items={(x["path"],x["size"],x["mtime"]) for x in result["items"]}
            if expected is None:expected=items
            assert items==expected,"Native candidates returned different records"
            return round(elapsed,4)
        for k in commands:run(k)
        for i in range(a.rounds):
            for k in (("node","rust") if i%2==0 else ("rust","node")):values[k].append(run(k))
    result={"platform":platform.platform(),"processor":platform.processor(),"rounds":a.rounds,"files":10001,"scope":"warm filesystem, CLI startup and JSON output included, not GUI or codec performance","samples_seconds":values,"median_seconds":{k:statistics.median(v) for k,v in values.items()}}
    a.output.write_text(json.dumps(result,indent=2),encoding="utf-8")
    print(json.dumps(result,indent=2))
if __name__=="__main__":main()
