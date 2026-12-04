"""Browser permission and migration contract; fake directory handles, real IndexedDB."""
from pathlib import Path
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from functools import partial
from threading import Thread
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[3]
server=ThreadingHTTPServer(("127.0.0.1",0),partial(SimpleHTTPRequestHandler,directory=str(root)))
Thread(target=server.serve_forever,daemon=True).start()
try:
    with sync_playwright() as p:
        browser=p.chromium.launch()
        page=browser.new_page()
        page.goto(f"http://127.0.0.1:{server.server_port}/research/desktop/browser/index.html")
        result=page.evaluate("""async () => {
          const api=window.LisbookStorageResearch;
          const makeFolder=(name,denied=false,quota=false)=>{
            const children=new Map();
            return {name,kind:'directory',queryPermission:async()=>denied?'denied':'granted',
              async *entries(){yield*children.entries();},
              async getDirectoryHandle(n){if(!children.has(n))children.set(n,makeFolder(n,false,quota));return children.get(n);},
              async getFileHandle(n){if(!children.has(n)){let bytes=new Blob();children.set(n,{name:n,kind:'file',
                async createWritable(){return {async write(v){if(quota)throw new DOMException('full','QuotaExceededError');bytes=new Blob([v]);},async close(){},async abort(){}};},
                async getFile(){return new File([bytes],n);}});}return children.get(n);}};
          };
          let denied=false,quota=false,revoked=false;
          const changed=makeFolder('revoked');await api.permission(changed,'read');changed.queryPermission=async()=> 'denied';try{await api.list(changed);}catch(e){revoked=e.name==='NotAllowedError';}
          try{await api.list(makeFolder('denied',true));}catch(e){denied=e.name==='NotAllowedError';}
          const db=await new Promise((resolve,reject)=>{const req=indexedDB.open('lisbook.library',1);req.onupgradeneeded=()=>req.result.createObjectStore('books',{keyPath:'id'});req.onsuccess=()=>resolve(req.result);req.onerror=reject;});
          await new Promise((resolve,reject)=>{const tx=db.transaction('books','readwrite');tx.objectStore('books').put({id:'fixture',title:'Research fixture',author:'Test',collection:'Science',files:[new File(['synthetic'],'01.wav',{lastModified:123})]});tx.oncomplete=resolve;tx.onerror=reject;});db.close();
          const source=await api.books(),folder=makeFolder('root');
          const exported=await api.exportCopies(folder,source);
          const exportFolder=await folder.getDirectoryHandle(exported.folder),manifest=JSON.parse(await (await (await exportFolder.getFileHandle('manifest.json')).getFile()).text());
          const files=await api.list(folder);
          try{await api.exportCopies(makeFolder('quota',false,true),source);}catch(e){quota=e.name==='QuotaExceededError';}
          return {denied,quota,revoked,books:exported.books,sourceRetained:(await api.books()).length===1,manifestVerified:manifest.books[0].files[0].sha256.length===64,files:files.length};
        }""")
        assert result=={"denied":True,"quota":True,"revoked":True,"books":1,"sourceRetained":True,"manifestVerified":True,"files":2},result
        print(result);browser.close()
finally:server.shutdown();server.server_close()
