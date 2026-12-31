package org.lenaga.sailstore.removal;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Bundle;
import java.io.File;
import java.io.IOException;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.Collections;

public final class BackupActivity extends Activity {
    private String token;

    private void done(String status) {
        InstallActivity.report(this, token, status);
        finish();
    }

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        Uri uri = getIntent().getData();
        if (uri == null || !"sailstore-backup".equals(uri.getScheme())) { finish(); return; }
        token = uri.getSchemeSpecificPart();
        try {
            File dir = InstallActivity.job(this, token);
            File request = new File(dir, "package");
            if (request.length()>255 || !request.equals(request.getCanonicalFile())) throw new IOException();
            String pkg = new String(Files.readAllBytes(request.toPath()), "UTF-8");
            if (!pkg.matches("[a-zA-Z][a-zA-Z0-9_]*(\\.[a-zA-Z][a-zA-Z0-9_]*)+")) throw new IOException();
            PackageManager pm = getPackageManager();
            ApplicationInfo app = pm.getApplicationInfo(pkg, 0);
            if ((app.flags & ApplicationInfo.FLAG_SYSTEM)!=0) throw new IOException();
            boolean de = new File(dir, "de").exists();
            new AlertDialog.Builder(this).setTitle(de ? "APK archivieren?" : "Archive APK?")
                .setMessage(pkg + (de ? "\nNur Installationsdateien, keine App-Daten." :
                    "\nInstallation files only. No app data."))
                .setNegativeButton(android.R.string.cancel, (d,i)->done("cancelled"))
                .setOnCancelListener(d->done("cancelled"))
                .setPositiveButton(android.R.string.ok, (d,i)->new Thread(()->{
                    try {
                        ArrayList<String> files = new ArrayList<>();
                        files.add(app.sourceDir);
                        if (app.splitSourceDirs!=null) Collections.addAll(files, app.splitSourceDirs);
                        if (files.size()>100) throw new IOException();
                        for (int j=0;j<files.size();j++)
                            Files.copy(new File(files.get(j)).toPath(),new File(dir,j+".apk").toPath());
                        String installer=pm.getInstallerPackageName(pkg);
                        String source="org.fdroid.fdroid".equals(installer)?"fdroid":
                            "com.android.vending".equals(installer)?"play":"unknown";
                        Files.write(new File(dir,"result").toPath(),(files.size()+" "+source).getBytes("UTF-8"));
                        runOnUiThread(()->done("success"));
                    } catch(Exception e) { runOnUiThread(()->done("error")); }
                }).start()).show();
        } catch(Exception e) { done("error"); }
    }
}
