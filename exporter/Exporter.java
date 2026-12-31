package org.lenaga.sailstore.exporter;

import android.app.*;
import android.content.*;
import android.content.pm.*;
import android.net.Uri;
import android.os.Bundle;
import android.text.*;
import android.view.*;
import android.widget.*;
import java.io.*;
import java.util.*;
import java.util.zip.*;

public final class Exporter extends Activity {
    private static final int SAVE = 10;
    private final List<String> apps = new ArrayList<>();
    private ArrayAdapter<String> adapter;
    private TextView status;
    private ListView list;
    private EditText search;
    private String selected;
    private boolean de, writing;

    private String t(String german, String english) { return de ? german : english; }
    private int dp(int value) { return Math.round(value * getResources().getDisplayMetrics().density); }

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        de = Locale.getDefault().getLanguage().equals("de");
        if (state!=null) selected=state.getString("selected");
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setOnApplyWindowInsetsListener((view,insets)->{
            view.setPadding(dp(16),dp(12)+insets.getSystemWindowInsetTop(),
                dp(16),dp(8)+insets.getSystemWindowInsetBottom());
            return insets;
        });
        LinearLayout bar = new LinearLayout(this);
        TextView title = new TextView(this);
        title.setText("SailStore Exporter");
        title.setTextSize(21);
        bar.addView(title,new LinearLayout.LayoutParams(0,-2,1));
        Button help = new Button(this);
        help.setText(t("Hilfe","Help"));
        help.setOnClickListener(v->new AlertDialog.Builder(this).setTitle(help.getText())
            .setMessage(t("1. App antippen und Speicherort wählen.\n\n2. Die APK oder APKS auf das Sailfish-Gerät übertragen. APKS enthält mehrere APK-Dateien. Nicht entpacken.\n\n3. In SailStore das APK-Archiv öffnen und im Ziehmenü importieren. Eintrag antippen und installieren.\n\nEs werden keine persönlichen App-Daten kopiert. Gerätevarianten und Lizenzprüfungen können die Nutzung einschränken.",
                "1. Tap an app and choose a destination.\n\n2. Transfer the APK or APKS to your Sailfish device. APKS contains multiple APK files. Keep it intact.\n\n3. Open the APK archive in SailStore and import from the pull-down menu. Tap the entry to install.\n\nNo personal app data is copied. Device variants and licence checks may limit use."))
            .setPositiveButton(android.R.string.ok,null).show());
        bar.addView(help);
        root.addView(bar);
        search=new EditText(this);
        search.setSingleLine();
        search.setHint(t("App suchen","Search apps"));
        root.addView(search);
        status=new TextView(this);
        status.setPadding(0,dp(8),0,dp(8));
        status.setText(t("Apps werden geladen …","Loading apps …"));
        root.addView(status);
        list=new ListView(this);
        adapter=new ArrayAdapter<>(this,android.R.layout.simple_list_item_1,new ArrayList<String>());
        list.setAdapter(adapter);
        list.setOnItemClickListener((parent,view,index,id)->choose(adapter.getItem(index).split("\n")[1]));
        root.addView(list,new LinearLayout.LayoutParams(-1,0,1));
        setContentView(root);
        getWindow().setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_STATE_HIDDEN);
        search.addTextChangedListener(new TextWatcher(){
            public void beforeTextChanged(CharSequence s,int start,int count,int after){}
            public void afterTextChanged(Editable s){}
            public void onTextChanged(CharSequence s,int start,int before,int count){ filter(); }
        });
        new Thread(()->{
            PackageManager pm=getPackageManager();
            List<String> rows=new ArrayList<>();
            for(ApplicationInfo a:pm.getInstalledApplications(0)) {
                if ((a.flags & ApplicationInfo.FLAG_SYSTEM)!=0 || a.packageName.equals(getPackageName())) continue;
                String label=a.loadLabel(pm).toString().replace('\n',' ').replace('\r',' ');
                rows.add(label+"\n"+a.packageName);
            }
            rows.sort(String.CASE_INSENSITIVE_ORDER);
            runOnUiThread(()->{
                apps.addAll(rows);
                filter();
                if (!writing) status.setText(t("Zum Exportieren eine App antippen.","Tap an app to export it."));
            });
        }).start();
    }

    private void filter() {
        String q=search.getText().toString().trim().toLowerCase(Locale.ROOT);
        adapter.setNotifyOnChange(false);
        adapter.clear();
        for(String row:apps) if(row.toLowerCase(Locale.ROOT).contains(q)) adapter.add(row);
        adapter.notifyDataSetChanged();
    }

    @Override protected void onSaveInstanceState(Bundle state) {
        super.onSaveInstanceState(state);
        state.putString("selected",selected);
    }

    private List<String> paths(String pkg) throws Exception {
        ApplicationInfo a=getPackageManager().getApplicationInfo(pkg,0);
        if ((a.flags & ApplicationInfo.FLAG_SYSTEM)!=0) throw new IOException();
        List<String> files=new ArrayList<>();
        files.add(a.sourceDir);
        if(a.splitSourceDirs!=null) Collections.addAll(files,a.splitSourceDirs);
        if(files.size()>100) throw new IOException();
        return files;
    }

    private void choose(String pkg) {
        try {
            boolean single=paths(pkg).size()==1;
            selected=pkg+(single?".apk":".apks");
            startActivityForResult(new Intent(Intent.ACTION_CREATE_DOCUMENT)
                .addCategory(Intent.CATEGORY_OPENABLE)
                .setType(single?"application/vnd.android.package-archive":"application/octet-stream")
                .putExtra(Intent.EXTRA_TITLE,selected),SAVE);
        } catch(Exception e) { failed(); }
    }

    private void failed() {
        status.setText(t("Export fehlgeschlagen. Speicherplatz und App prüfen.","Export failed. Check free space and the app."));
    }

    @Override public void onBackPressed() {
        if(!writing) super.onBackPressed();
    }

    @Override protected void onActivityResult(int request,int result,Intent data) {
        super.onActivityResult(request,result,data);
        if(request!=SAVE || result!=RESULT_OK || data==null || data.getData()==null || selected==null) return;
        Uri uri=data.getData();
        String name=selected;
        writing=true;
        list.setEnabled(false);
        status.setText(t("Export läuft …","Exporting …"));
        new Thread(()->{
            try {
                List<String> files=paths(name.substring(0,name.lastIndexOf('.')));
                if ((files.size()==1)!=name.endsWith(".apk")) throw new IOException();
                try(OutputStream out=getContentResolver().openOutputStream(uri,"w")) {
                    if(out==null) throw new IOException();
                    if(files.size()==1) copy(files.get(0),out);
                    else try(ZipOutputStream zip=new ZipOutputStream(new BufferedOutputStream(out))) {
                        zip.setLevel(0);
                        for(int i=0;i<files.size();i++) {
                            zip.putNextEntry(new ZipEntry(i==0?"base.apk":"split"+i+".apk"));
                            copy(files.get(i),zip);
                            zip.closeEntry();
                        }
                    }
                }
                runOnUiThread(()->status.setText(t("Exportiert · ","Exported · ")+name));
            } catch(Exception e) { runOnUiThread(this::failed); }
            finally { runOnUiThread(()->{writing=false;list.setEnabled(true);}); }
        }).start();
    }

    private void copy(String path,OutputStream out) throws IOException {
        try(InputStream in=new FileInputStream(path)) {
            byte[] buf=new byte[131072];
            int n;
            while((n=in.read(buf))!=-1) out.write(buf,0,n);
        }
    }
}
