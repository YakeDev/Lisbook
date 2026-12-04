"use strict";
(() => {
  const MAX=32*1024*1024;
  const message=e=>e?.name==="AbortError"?"Selection cancelled.":e?.name==="NotAllowedError"?"Permission denied.":e?.name==="QuotaExceededError"?"Insufficient storage.":"Operation failed; source files unchanged.";
  function requirePicker(){if(typeof window.showDirectoryPicker!=="function")throw new DOMException("Directory picker unavailable","NotSupportedError");}
  async function permission(handle,mode){
    if(typeof handle.queryPermission!=="function")throw new DOMException("Permission query unavailable","NotSupportedError");
    if(await handle.queryPermission({mode})!=="granted")throw new DOMException("Permission denied","NotAllowedError");
  }
  async function choose(){requirePicker();const handle=await window.showDirectoryPicker({mode:"read"});await permission(handle,"read");return handle;}
  async function list(handle,limit=10000){
    await permission(handle,"read");const stack=[{handle,path:""}],items=[];let visited=0;
    while(stack.length){const node=stack.pop();for await(const [name,child] of node.handle.entries()){
      if(++visited>limit)throw new Error("Scan limit reached");
      const path=node.path+name;
      if(child.kind==="directory")stack.push({handle:child,path:path+"/"});
      else if(child.kind==="file"){items.push(path);}
    }}
    return items.sort((a,b)=>a.localeCompare(b,undefined,{numeric:true}));
  }
  function books(){
    return new Promise((resolve,reject)=>{
      const request=indexedDB.open("lisbook.library",1);
      request.onupgradeneeded=()=>request.result.createObjectStore("books",{keyPath:"id"});
      request.onerror=()=>reject(request.error);
      request.onsuccess=()=>{
        const db=request.result;
        try{
          const tx=db.transaction("books","readonly"),get=tx.objectStore("books").getAll();
          let data;get.onsuccess=()=>{data=get.result;};
          tx.oncomplete=()=>{db.close();resolve(data);};
          tx.onabort=()=>{db.close();reject(tx.error);};
          tx.onerror=()=>{db.close();reject(tx.error);};
        }catch(error){db.close();reject(error);}
      };
    });
  }
  async function digest(blob){
    if(blob.size>MAX)throw new Error("File exceeds research memory limit");
    return [...new Uint8Array(await crypto.subtle.digest("SHA-256",await blob.arrayBuffer()))].map(x=>x.toString(16).padStart(2,"0")).join("");
  }
  async function write(folder,name,data){
    const handle=await folder.getFileHandle(name,{create:true}),writer=await handle.createWritable();
    try{await writer.write(data);await writer.close();}catch(e){try{await writer.abort();}catch{}throw e;}
    return handle;
  }
  const nameOf=(name,i)=>String(i+1).padStart(4,"0")+"-"+String(name).replace(/[^a-zA-Z0-9._-]/g,"_").slice(0,100);
  async function exportCopies(root,records){
    await permission(root,"readwrite");
    if(!Array.isArray(records)||records.some(b=>!Array.isArray(b.files)||b.files.some(f=>!(f instanceof Blob)||f.size>MAX)))throw new Error("Unsupported source or file too large");
    const folderName="Lisbook-export-"+crypto.randomUUID();
    const folder=await root.getDirectoryHandle(folderName,{create:true});
    const manifest={version:1,books:[]};
    for(let i=0;i<records.length;i++){
      const book=records[i],sub=await folder.getDirectoryHandle("book-"+String(i+1).padStart(4,"0"),{create:true});
      const entry={title:String(book.title||""),author:String(book.author||""),collection:String(book.collection||""),favorite:!!book.favorite,files:[]};
      for(let j=0;j<book.files.length;j++){
        const file=book.files[j],name=nameOf(file.name,j),hash=await digest(file),handle=await write(sub,name,file),copy=await handle.getFile();
        if(copy.size!==file.size||await digest(copy)!==hash)throw new Error("Copy verification failed");
        entry.files.push({path:sub.name+"/"+name,name:file.name,size:file.size,lastModified:file.lastModified,sha256:hash});
      }
      manifest.books.push(entry);
    }
    // A missing manifest identifies an incomplete export. Never remove the original.
    await write(folder,"manifest.json",JSON.stringify(manifest,null,2));
    return {folder:folderName,books:manifest.books.length};
  }
  window.LisbookStorageResearch={permission,list,books,exportCopies,message};
  document.addEventListener("DOMContentLoaded",()=>{
    const status=document.getElementById("status"),chooseButton=document.getElementById("choose"),exportButton=document.getElementById("export");
    async function perform(fn){chooseButton.disabled=exportButton.disabled=true;try{status.textContent=await fn();}catch(e){status.textContent=message(e)+" "+(e?.name==="NotSupportedError"?"Directory access is unsupported here.":"");}finally{chooseButton.disabled=exportButton.disabled=false;}}
    chooseButton.addEventListener("click",()=>perform(async()=>{const handle=await choose();return (await list(handle)).length+" files found. No files changed.";}));
    exportButton.addEventListener("click",()=>perform(async()=>{requirePicker();const handle=await window.showDirectoryPicker({mode:"readwrite"});const result=await exportCopies(handle,await books());return "Verified "+result.books+" books in "+result.folder+". Originals retained.";}));
  });
})();
