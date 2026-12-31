package org.lenaga.sailstore.removal;

import android.content.*;
import android.content.pm.PackageInstaller;

public final class InstallResult extends BroadcastReceiver {
    @Override public void onReceive(Context context, Intent intent) {
        String token=intent.getAction();
        if(token==null || !token.matches("[a-f0-9]{32}")) return;
        int status=intent.getIntExtra(PackageInstaller.EXTRA_STATUS,PackageInstaller.STATUS_FAILURE);
        if(status==PackageInstaller.STATUS_PENDING_USER_ACTION) {
            Intent confirm=intent.getParcelableExtra(Intent.EXTRA_INTENT);
            if(confirm!=null) {
                try {
                    context.startActivity(confirm.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
                    InstallActivity.close(token);
                    return;
                } catch(RuntimeException ignored) {}
            }
        }
        InstallActivity.report(context,token,status==PackageInstaller.STATUS_SUCCESS?"success":
                status==PackageInstaller.STATUS_FAILURE_ABORTED?"cancelled":"error");
        InstallActivity.close(token);
    }
}
