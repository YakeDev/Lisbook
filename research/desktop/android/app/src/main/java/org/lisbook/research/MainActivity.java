package org.lisbook.research;
import android.app.Activity;
import android.content.Intent;
import android.database.Cursor;
import android.net.Uri;
import android.os.Bundle;
import android.provider.DocumentsContract;
import android.media.MediaPlayer;
import android.widget.*;
import android.view.View;
import java.util.*;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class MainActivity extends Activity {
    private static final String[] FOLDERS={"Audiobooks","Ebooks","Courses","Videos","Documents","Inbox",".lisbook"};
    private static final int REFERENCE=1,MANAGED=2,MEDIA=3;
    private TextView status;
    private VideoView video;
    private MediaPlayer player;
    private final ExecutorService worker=Executors.newSingleThreadExecutor();
    private Uri tree;
    @Override public void onCreate(Bundle state){
        super.onCreate(state);
        LinearLayout layout=new LinearLayout(this);layout.setOrientation(1);layout.setPadding(24,32,24,24);
        status=new TextView(this);status.setText("Research only. Choose an authorized folder.");layout.addView(status);
        button(layout,"Reference existing folder (read only)",()->pick(REFERENCE));
        button(layout,"Create managed folders",()->pick(MANAGED));
        button(layout,"Rescan saved folder",()->{if(tree!=null)scan(tree,false);else status.setText("No saved folder.");});
        button(layout,"Choose audio / video",()->{Intent i=new Intent(Intent.ACTION_OPEN_DOCUMENT);i.setType("*/*");i.putExtra(Intent.EXTRA_MIME_TYPES,new String[]{"audio/*","video/*"});i.addCategory(Intent.CATEGORY_OPENABLE);i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);startActivityForResult(i,MEDIA);});
        button(layout,"Pause",()->{if(player!=null)try{player.pause();}catch(IllegalStateException ignored){} if(video.isPlaying())video.pause();});
        video=new VideoView(this);layout.addView(video,new LinearLayout.LayoutParams(-1,360));
        ScrollView scroll=new ScrollView(this);scroll.addView(layout);setContentView(scroll);
        String saved=getPreferences(0).getString("tree",null);if(saved!=null)tree=Uri.parse(saved);
    }
    private void button(LinearLayout layout,String label,Runnable action){Button b=new Button(this);b.setText(label);b.setOnClickListener(v->action.run());layout.addView(b);}
    private void pick(int request){Intent i=new Intent(Intent.ACTION_OPEN_DOCUMENT_TREE);i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION|Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION);if(request==MANAGED)i.addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION);startActivityForResult(i,request);}
    @Override protected void onActivityResult(int request,int result,Intent data){
        super.onActivityResult(request,result,data);if(result!=RESULT_OK||data==null||data.getData()==null){status.setText("Selection cancelled.");return;}
        Uri uri=data.getData();
        if(request==MEDIA){play(uri);return;}
        int flags=data.getFlags()&(Intent.FLAG_GRANT_READ_URI_PERMISSION|Intent.FLAG_GRANT_WRITE_URI_PERMISSION);
        if(request==REFERENCE)flags &= Intent.FLAG_GRANT_READ_URI_PERMISSION;
        try{getContentResolver().takePersistableUriPermission(uri,flags);tree=uri;getPreferences(0).edit().putString("tree",uri.toString()).apply();scan(uri,request==MANAGED&&(flags&Intent.FLAG_GRANT_WRITE_URI_PERMISSION)!=0);}
        catch(Exception e){status.setText("Permission unavailable: "+e.getClass().getSimpleName());}
    }
    private Map<String,String[]> children(Uri tree,String id){
        Map<String,String[]> out=new LinkedHashMap<>();
        Uri uri=DocumentsContract.buildChildDocumentsUriUsingTree(tree,id);
        String[] cols={DocumentsContract.Document.COLUMN_DOCUMENT_ID,DocumentsContract.Document.COLUMN_DISPLAY_NAME,DocumentsContract.Document.COLUMN_MIME_TYPE};
        try(Cursor c=getContentResolver().query(uri,cols,null,null,null)){
            if(c==null)throw new IllegalStateException("Provider unavailable");
            while(c.moveToNext())out.put(c.getString(0),new String[]{c.getString(1),c.getString(2)});
        }
        return out;
    }
    private void scan(Uri uri,boolean create){
        status.setText("Scanning authorized folder…");
        worker.submit(()->{
            try{
                String root=DocumentsContract.getTreeDocumentId(uri);
                if(create){
                    Map<String,String[]> existing=children(uri,root);
                    for(String name:FOLDERS)for(String[] value:existing.values())if(name.equals(value[0])&&!DocumentsContract.Document.MIME_TYPE_DIR.equals(value[1]))throw new IllegalStateException("Folder name conflict");
                    Uri parent=DocumentsContract.buildDocumentUriUsingTree(uri,root);
                    for(String name:FOLDERS){boolean found=false;for(String[] value:existing.values())if(name.equals(value[0]))found=true;
                        if(!found&&DocumentsContract.createDocument(getContentResolver(),parent,DocumentsContract.Document.MIME_TYPE_DIR,name)==null)throw new IllegalStateException("Cannot create folder");}
                }
                ArrayDeque<String> pending=new ArrayDeque<>();Set<String> visited=new HashSet<>();pending.add(root);int files=0;
                while(!pending.isEmpty()){
                    String id=pending.remove();if(!visited.add(id))continue;
                    if(visited.size()>10000||files>10000)throw new IllegalStateException("Research scan limit");
                    for(Map.Entry<String,String[]> item:children(uri,id).entrySet()){
                        if(DocumentsContract.Document.MIME_TYPE_DIR.equals(item.getValue()[1]))pending.add(item.getKey());else files++;
                    }
                }
                int count=files;runOnUiThread(()->status.setText("Found "+count+" files. "+(create?"Managed folders initialized.":"Read-only scan.")));
            }catch(Exception e){runOnUiThread(()->status.setText("Folder unavailable or permission revoked: "+e.getClass().getSimpleName()));}
        });
    }
    private void play(Uri uri){
        release();video.stopPlayback();
        try{
            String mime=getContentResolver().getType(uri);
            if(mime!=null&&mime.startsWith("video/")){video.setVideoURI(uri);video.setOnErrorListener((mp,a,b)->{status.setText("Video format unavailable.");return true;});video.start();}
            else{player=new MediaPlayer();player.setDataSource(this,uri);player.setOnPreparedListener(mp->{if(player==mp)mp.start();});player.setOnErrorListener((mp,a,b)->{status.setText("Audio format unavailable.");return true;});player.prepareAsync();}
            status.setText("Opened authorized media URI.");
        }catch(Exception e){release();status.setText("Unable to play this media.");}
    }
    private void release(){if(player!=null){player.release();player=null;}}
    @Override protected void onStop(){super.onStop();release();video.stopPlayback();}
    @Override protected void onDestroy(){worker.shutdownNow();super.onDestroy();}
}
