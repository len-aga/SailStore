package org.lenaga.sailstore.removal;

import android.app.Activity;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.widget.Toast;

public final class RemovalActivity extends Activity {
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        Uri data = getIntent().getData();
        if (Intent.ACTION_VIEW.equals(getIntent().getAction()) && data != null
                && "sailstore-remove".equals(data.getScheme())) {
            String id = data.getSchemeSpecificPart();
            if (id.matches("[A-Za-z][A-Za-z0-9_]*(\\.[A-Za-z][A-Za-z0-9_]*)+")) {
                try {
                    startActivity(new Intent(Intent.ACTION_DELETE, Uri.fromParts("package", id, null)));
                } catch (RuntimeException error) {
                    Toast.makeText(this, "Android: "+error.getClass().getSimpleName(), Toast.LENGTH_LONG).show();
                }
            }
        }
        finish();
    }
}
