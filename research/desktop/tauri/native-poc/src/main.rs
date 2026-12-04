use serde::{Serialize,Deserialize};
use serde_json::{json,Value};
use sha2::{Digest,Sha256};
use std::{collections::BTreeMap,env,fs,io::{Read,Seek,SeekFrom},path::{Path,PathBuf},time::{Duration,SystemTime,UNIX_EPOCH}};
use notify::{RecursiveMode,Watcher};
type Result<T> = std::result::Result<T,Box<dyn std::error::Error>>;
const DIRS:[&str;7]=["Audiobooks","Ebooks","Courses","Videos","Documents","Inbox",".lisbook"];
#[derive(Serialize,Deserialize,Clone)]
struct Item {path:String,size:u64,mtime:u64}
#[derive(Serialize,Deserialize)]
struct Snapshot {items:Vec<Item>,errors:Vec<String>}
fn linklike(m:&fs::Metadata)->bool{
    if m.file_type().is_symlink(){return true;}
    #[cfg(windows)] {use std::os::windows::fs::MetadataExt; if m.file_attributes() & 0x400 !=0{return true;}}
    false
}
fn root(p:&Path)->Result<PathBuf>{let m=fs::symlink_metadata(p)?;if !m.is_dir()||linklike(&m){return Err("invalid root".into());}Ok(fs::canonicalize(p)?)}
fn inside(base:&Path,rel:&str)->Result<PathBuf>{
    if rel.is_empty()||rel.contains('\\')||rel.contains(':')||rel.contains('\0')||rel.split('/').any(|s|s.is_empty()||s=="."||s==".."){return Err("invalid relative path".into());}
    let mut p=base.to_path_buf();
    for part in rel.split('/'){p.push(part);if linklike(&fs::symlink_metadata(&p)?){return Err("links not allowed".into());}if !fs::canonicalize(&p)?.starts_with(base){return Err("outside root".into());}}
    Ok(p)
}
fn init(p:&Path)->Result<Value>{
    let base=root(p)?;
    for name in DIRS {let dest=base.join(name);match fs::symlink_metadata(&dest){Ok(m) if !m.is_dir()||linklike(&m)=>return Err("unsafe destination".into()),Ok(_)=>{},Err(e) if e.kind()==std::io::ErrorKind::NotFound=>{},Err(e)=>return Err(e.into())}}
    for name in DIRS {let dest=base.join(name);match fs::create_dir(&dest){Ok(())=>{},Err(e) if e.kind()==std::io::ErrorKind::AlreadyExists=>{},Err(e)=>return Err(e.into())}inside(&base,name)?;}
    Ok(json!({"folders":DIRS}))
}
fn natural(a:&str,b:&str)->std::cmp::Ordering{
    use std::cmp::Ordering;
    let (a,b)=(a.as_bytes(),b.as_bytes());let (mut i,mut j)=(0,0);
    while i<a.len()&&j<b.len(){
        if a[i].is_ascii_digit()&&b[j].is_ascii_digit(){
            let (mut x,mut y)=(i,j);
            while i<a.len()&&a[i].is_ascii_digit(){i+=1;}while j<b.len()&&b[j].is_ascii_digit(){j+=1;}
            while x+1<i&&a[x]==b'0'{x+=1;}while y+1<j&&b[y]==b'0'{y+=1;}
            let o=(i-x).cmp(&(j-y)).then_with(||a[x..i].cmp(&b[y..j]));if o!=Ordering::Equal{return o;}
        }else{let o=a[i].to_ascii_lowercase().cmp(&b[j].to_ascii_lowercase());if o!=Ordering::Equal{return o;}i+=1;j+=1;}
    }
    (a.len()-i).cmp(&(b.len()-j)).then_with(||a.cmp(b))
}
fn scan(p:&Path)->Result<Snapshot>{
    let base=root(p)?;let mut stack=vec![base.clone()];let mut items=vec![];let mut errors=vec![];
    while let Some(dir)=stack.pop(){
        let children=match fs::read_dir(&dir){Ok(x)=>x,Err(_)=>{errors.push(dir.strip_prefix(&base)?.to_string_lossy().replace('\\',"/"));continue;}};
        for child in children {
            let d=child?;if d.file_name()==".lisbook"{continue;}
            let p=d.path();let rel=p.strip_prefix(&base)?.to_string_lossy().replace('\\',"/");
            let m=match fs::symlink_metadata(&p){Ok(x)=>x,Err(_)=>{errors.push(rel);continue;}};
            if linklike(&m){continue;}
            if inside(&base,&rel).is_err(){errors.push(rel);continue;}
            if m.is_dir(){stack.push(p);}else if m.is_file(){
                let ext=p.extension().and_then(|v|v.to_str()).unwrap_or("").to_ascii_lowercase();
                if ["mp3","m4a","m4b","wav","ogg","flac","aac","opus","mp4","mkv","webm","pdf","epub"].contains(&ext.as_str()){
                    let mtime=m.modified().unwrap_or(SystemTime::UNIX_EPOCH).duration_since(UNIX_EPOCH).unwrap_or_default().as_secs();
                    items.push(Item{path:rel,size:m.len(),mtime});
                }
            }
        }
    }
    items.sort_by(|a,b|natural(&a.path,&b.path));errors.sort();Ok(Snapshot{items,errors})
}
fn diff(a:&Snapshot,b:&Snapshot)->Value{
    let old:BTreeMap<_,_>=a.items.iter().map(|i|(&i.path,i)).collect();let new:BTreeMap<_,_>=b.items.iter().map(|i|(&i.path,i)).collect();
    let added:Vec<_>=new.keys().filter(|k|!old.contains_key(*k)).collect();
    let removed:Vec<_>=old.keys().filter(|k|!new.contains_key(*k)).collect();
    let changed:Vec<_>=new.iter().filter(|(k,v)|old.get(*k).is_some_and(|o|o.size!=v.size||o.mtime!=v.mtime)).map(|(k,_)|k).collect();
    json!({"added":added,"removed":removed,"changed":changed})
}
fn range(p:&Path,rel:&str,offset:u64,length:usize)->Result<Value>{
    if length==0||length>1048576{return Err("invalid range".into());}
    let full=inside(&root(p)?,rel)?;if !fs::metadata(&full)?.is_file(){return Err("not a file".into());}
    let mut file=fs::File::open(full)?;file.seek(SeekFrom::Start(offset))?;
    let mut data=Vec::with_capacity(length);file.take(length as u64).read_to_end(&mut data)?;
    Ok(json!({"bytes":data.len(),"sha256":format!("{:x}",Sha256::digest(&data))}))
}
fn watch(p:&Path,ms:u64)->Result<Value>{
    let before=scan(p)?;let (tx,rx)=std::sync::mpsc::channel();
    let mut watcher=notify::recommended_watcher(move |event:notify::Result<notify::Event>|{let _=tx.send(event);}).ok();
    let backend=if watcher.as_mut().is_some_and(|w|w.watch(p,RecursiveMode::Recursive).is_ok()){"native+rescan"}else{"poll"};
    eprintln!("READY");std::thread::sleep(Duration::from_millis(ms.clamp(100,10000)));
    let events=rx.try_iter().count();drop(watcher);
    let mut result=diff(&before,&scan(p)?);result["events"]=json!(events);result["backend"]=json!(backend);Ok(result)
}
fn run()->Result<Value>{
    let args:Vec<String>=env::args().collect();
    let cmd=args.get(1).ok_or("missing command")?;let p=Path::new(args.get(2).ok_or("missing root")?);
    match cmd.as_str(){
        "init"=>init(p),"scan"=>Ok(serde_json::to_value(scan(p)?)?),
        "range"=>range(p,args.get(3).ok_or("path")?,args.get(4).ok_or("offset")?.parse()?,args.get(5).ok_or("length")?.parse()?),
        "watch"=>watch(p,args.get(3).ok_or("duration")?.parse()?),
        _=>Err("unknown command".into())
    }
}
fn main(){match run(){Ok(v)=>println!("{}",v),Err(e)=>{eprintln!("{e}");std::process::exit(1);}}}
