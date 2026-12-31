package org.lenaga.sailstore.removal;

import android.app.*;
import android.content.*;
import android.content.pm.PackageInstaller;
import android.net.Uri;
import android.os.Bundle;
import android.provider.Settings;
import android.widget.TextView;
import java.io.*;
import java.security.MessageDigest;
import org.json.*;

public final class InstallActivity extends Activity {
    private String token;
    static File job(Context c,String token) throws IOException {
        if (token==null || !token.matches("[a-f0-9]{32}")) throw new IOException();
        File root=c.getExternalMediaDirs()[0];
        if (root==null) throw new IOException();
        File dir=new File(root,token);
        if (!dir.isDirectory() || !dir.equals(dir.getCanonicalFile())) throw new IOException();
        return dir;
    }
    static void report(Context c,String token,String status) {
        try (FileOutputStream stream=new FileOutputStream(new File(job(c,token),"status"))) {
            stream.write(status.getBytes("UTF-8"));
        } catch (Exception ignored) {}
    }
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        Uri uri=getIntent().getData();
        if (uri==null || !"sailstore-install".equals(uri.getScheme())) {finish();return;}
        token=uri.getSchemeSpecificPart();
        try {
            job(this,token);
            if (!getPackageManager().canRequestPackageInstalls()) {
                if (state==null) startActivityForResult(new Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,
                        Uri.parse("package:"+getPackageName())),1);
            } else begin();
        } catch (Exception e) { fail(e); }
    }
    @Override protected void onActivityResult(int request,int result,Intent data) {
        super.onActivityResult(request,result,data);
        if (getPackageManager().canRequestPackageInstalls()) begin();
        else { report(this,token,"permission");finish(); }
    }
    private void fail(Exception e) {
        android.util.Log.w("SailStore","Install: "+e.getClass().getSimpleName());
        report(this,token,"error");
        finish();
    }
    private void begin() {
        TextView view=new TextView(this);
        view.setGravity(android.view.Gravity.CENTER);
        view.setText("SailStore …");
        setContentView(view);
        new Thread(()->{
            try { stage(); }
            catch(Exception e) { runOnUiThread(()->fail(e)); }
        }).start();
    }
    private void stage() throws Exception {
        File dir=job(this,token);
        File lock=new File(dir,"started");
        if (!lock.createNewFile()) {runOnUiThread(this::finish);return;}
        File manifest=new File(dir,"request.json");
        if (manifest.length()>32768) throw new IOException();
        JSONObject meta=new JSONObject(new String(java.nio.file.Files.readAllBytes(manifest.toPath()),"UTF-8"));
        JSONArray hashes=meta.getJSONArray("hashes");
        if (hashes.length()<1 || hashes.length()>100) throw new IOException();
        PackageInstaller pm=getPackageManager().getPackageInstaller();
        PackageInstaller.SessionParams params=new PackageInstaller.SessionParams(PackageInstaller.SessionParams.MODE_FULL_INSTALL);
        params.setAppPackageName(meta.getString("package"));
        if (android.os.Build.VERSION.SDK_INT>=31)
            params.setRequireUserAction(PackageInstaller.SessionParams.USER_ACTION_REQUIRED);
        int sessionId=pm.createSession(params);
        try (PackageInstaller.Session session=pm.openSession(sessionId)) {
            for(int i=0;i<hashes.length();i++) {
                String name=i==0?"base.apk":"split"+i+".apk";
                File apk=new File(dir,name);
                if (!apk.equals(apk.getCanonicalFile())) throw new IOException();
                MessageDigest hash=MessageDigest.getInstance("SHA-256");
                try(InputStream in=new FileInputStream(apk);OutputStream out=session.openWrite(name,0,apk.length())) {
                    byte[] buf=new byte[131072];
                    int n;
                    while ((n=in.read(buf))!=-1) {hash.update(buf,0,n);out.write(buf,0,n);}
                    session.fsync(out);
                }
                StringBuilder hex=new StringBuilder();
                for(byte b:hash.digest()) hex.append(String.format("%02x",b&255));
                if (!hex.toString().equalsIgnoreCase(hashes.getString(i))) throw new IOException();
            }
            Intent reply=new Intent(this,InstallResult.class).setAction(token);
            PendingIntent callback=PendingIntent.getBroadcast(this,sessionId,reply,PendingIntent.FLAG_MUTABLE|PendingIntent.FLAG_UPDATE_CURRENT);
            session.commit(callback.getIntentSender());
        } catch(Exception e) {pm.abandonSession(sessionId);throw e;}
    }
    static InstallActivity active;
    @Override protected void onStart(){super.onStart();active=this;}
    @Override protected void onDestroy(){if(active==this)active=null;super.onDestroy();}
    static void close(String id){if(active!=null && id.equals(active.token)) active.finish();}
}
