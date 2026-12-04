"""Actual Chromium metadata and seek on a valid 2 GiB sparse PCM WAV.
Not a native-shell codec or memory benchmark. Requires an OS/filesystem supporting large files.
"""
from pathlib import Path
import tempfile,struct
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from functools import partial
from threading import Thread
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[3]
server=ThreadingHTTPServer(("127.0.0.1",0),partial(SimpleHTTPRequestHandler,directory=str(root)))
Thread(target=server.serve_forever,daemon=True).start()
try:
    with tempfile.TemporaryDirectory() as tmp:
        audio=Path(tmp)/"large.wav";size=2*1024**3;data=size-44
        header=struct.pack("<4sI4s4sIHHIIHH4sI",b"RIFF",size-8,b"WAVE",b"fmt ",16,1,1,8000,16000,2,16,b"data",data)
        with audio.open("wb") as h:h.write(header);h.truncate(size)
        with sync_playwright() as p:
            browser=p.chromium.launch();page=browser.new_page()
            page.goto(f"http://127.0.0.1:{server.server_port}/player.html")
            page.locator("#files").set_input_files(str(audio))
            media=page.locator("#audio")
            from time import monotonic,sleep
            def wait(predicate):
                end=monotonic()+30
                while monotonic()<end:
                    if predicate():return
                    sleep(.1)
                raise AssertionError("media operation timed out")
            wait(lambda:media.evaluate("(a)=>a.readyState>=1 && Number.isFinite(a.duration)"))
            duration=media.evaluate("(a)=>a.duration")
            assert abs(duration-data/16000)<1,duration
            media.evaluate("(a)=>{a.currentTime=a.duration-30;}")
            wait(lambda:media.evaluate("(a)=>!a.seeking && a.currentTime>a.duration-31"))
            print("2 GiB WAV metadata and near-end seek passed; duration",duration)
            browser.close()
finally:server.shutdown();server.server_close()
