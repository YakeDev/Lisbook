"use strict";
const {app,BrowserWindow,protocol,net,session}=require("electron");
const path=require("node:path");
const {pathToFileURL}=require("node:url");
const fs=require("node:fs");
const root=fs.existsSync(path.join(__dirname,"frontend"))?path.join(__dirname,"frontend"):path.resolve(__dirname,"../frontend");
const allowed=new Set(["index.html","explore.html","player.html","about.html","faq.html","contact.html","profile.html","scan.html","gd.html","pbd.html","fs.html","adventures.html","rdpd.html","pages/login.html","pages/signup.html","data/books.json","phase1.css","explore.js","player.js"]);
protocol.registerSchemesAsPrivileged([{scheme:"lisbook",privileges:{standard:true,secure:true,supportFetchAPI:true}}]);
function internal(url){try{const u=new URL(url);return u.protocol==="lisbook:"&&u.host==="bundle";}catch{return false;}}
app.whenReady().then(()=>{
  protocol.handle("lisbook",request=>{
    const u=new URL(request.url);
    let asset;
    try{asset=decodeURIComponent(u.pathname.slice(1))||"index.html";}catch{return new Response("Bad request",{status:400});}
    if(!internal(request.url)||!allowed.has(asset)||request.method!=="GET")return new Response("Not found",{status:404});
    return net.fetch(pathToFileURL(path.join(root,asset)).href);
  });
  session.defaultSession.setPermissionRequestHandler((_web,_permission,cb)=>cb(false));
  session.defaultSession.setPermissionCheckHandler(()=>false);
  const win=new BrowserWindow({width:1280,height:800,webPreferences:{sandbox:true,contextIsolation:true,nodeIntegration:false,webSecurity:true}});
  win.webContents.on("will-navigate",(event,url)=>{if(!internal(url))event.preventDefault();});
  win.webContents.setWindowOpenHandler(()=>({action:"deny"}));
  win.loadURL("lisbook://bundle/index.html").catch(error=>{console.error(error);app.exit(1);});
});
app.on("window-all-closed",()=>app.quit());
