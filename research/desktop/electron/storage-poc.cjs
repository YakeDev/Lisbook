"use strict";
const fs=require("node:fs"),path=require("node:path"),crypto=require("node:crypto");
const categories=["Audiobooks","Ebooks","Courses","Videos","Documents","Inbox",".lisbook"];
const extensions=new Set([".mp3",".m4a",".m4b",".wav",".ogg",".flac",".aac",".opus",".mp4",".mkv",".webm",".pdf",".epub"]);
function root(p){const s=fs.lstatSync(p);if(!s.isDirectory()||s.isSymbolicLink())throw Error("Invalid root");return fs.realpathSync(p);}
function inside(base,relative){
  if(typeof relative!=="string"||!relative||relative.includes("\\")||relative.includes(":")||relative.includes("\0")||relative.split("/").some(s=>!s||s==="."||s===".."))throw Error("Invalid relative path");
  let current=base;
  for(const part of relative.split("/")){
    current=path.join(current,part);
    if(fs.lstatSync(current).isSymbolicLink())throw Error("Links not allowed");
    const real=fs.realpathSync(current),rel=path.relative(base,real);
    if(rel===".."||rel.startsWith(".."+path.sep)||path.isAbsolute(rel))throw Error("Outside root");
  }
  return current;
}
function init(p){
  const base=root(p);
  // Validate all existing destinations before making changes.
  for(const name of categories){const dest=path.join(base,name);if(fs.existsSync(dest)&&(!fs.lstatSync(dest).isDirectory()||fs.lstatSync(dest).isSymbolicLink()))throw Error("Unsafe destination "+name);}
  for(const name of categories){const dest=path.join(base,name);try{fs.mkdirSync(dest);}catch(e){if(e.code!=="EEXIST")throw e;}inside(base,name);}
  return {folders:categories};
}
function scan(p){
  const base=root(p),items=[],errors=[];
  const stack=[base];
  while(stack.length){
    const dir=stack.pop();
    let children;try{children=fs.readdirSync(dir,{withFileTypes:true});}catch(e){errors.push(path.relative(base,dir));continue;}
    for(const d of children){
      if(d.name===".lisbook"||d.isSymbolicLink())continue;
      const full=path.join(dir,d.name),rel=path.relative(base,full).split(path.sep).join("/");
      try{inside(base,rel);if(d.isDirectory())stack.push(full);
      else if(d.isFile()&&extensions.has(path.extname(d.name).toLowerCase())){const s=fs.statSync(full);items.push({path:rel,size:s.size,mtime:Math.floor(s.mtimeMs/1000)});}
      }catch{errors.push(rel);}
    }
  }
  items.sort((a,b)=>a.path.localeCompare(b.path,"en",{numeric:true}) || (a.path<b.path?-1:a.path>b.path?1:0));
  return {items,errors:errors.sort()};
}
function diff(old,next){
  const a=new Map(old.items.map(x=>[x.path,x])),b=new Map(next.items.map(x=>[x.path,x]));
  return {added:[...b.keys()].filter(k=>!a.has(k)).sort(),removed:[...a.keys()].filter(k=>!b.has(k)).sort(),changed:[...b.keys()].filter(k=>a.has(k)&&(a.get(k).size!==b.get(k).size||a.get(k).mtime!==b.get(k).mtime)).sort()};
}
function range(p,rel,offset,length){
  const full=inside(root(p),rel);if(!fs.statSync(full).isFile()||!Number.isSafeInteger(offset)||offset<0||!Number.isSafeInteger(length)||length<1||length>1048576)throw Error("Invalid range");
  const fd=fs.openSync(full,"r");try{const buf=Buffer.alloc(length),n=fs.readSync(fd,buf,0,length,offset);return {bytes:n,sha256:crypto.createHash("sha256").update(buf.subarray(0,n)).digest("hex")};}finally{fs.closeSync(fd);}
}
async function watch(p,ms){
  const before=scan(p);let events=0,watcher,backend="poll";
  try{watcher=fs.watch(root(p),{recursive:true},()=>events++);backend="native+rescan";}catch{}
  process.stderr.write("READY\n");
  await new Promise(resolve=>setTimeout(resolve,Math.min(Math.max(ms,100),10000)));
  if(watcher)watcher.close();
  return {backend,events,...diff(before,scan(p))};
}
async function main(){
  const [cmd,p,...args]=process.argv.slice(2);let result;
  if(cmd==="init")result=init(p);
  else if(cmd==="scan")result=scan(p);
  else if(cmd==="range")result=range(p,args[0],Number(args[1]),Number(args[2]));
  else if(cmd==="watch")result=await watch(p,Number(args[0]));
  else throw Error("Unknown command");
  console.log(JSON.stringify(result));
}
if(require.main===module)main().catch(e=>{console.error(e.message);process.exitCode=1;});
module.exports={init,scan,range,diff,watch};
