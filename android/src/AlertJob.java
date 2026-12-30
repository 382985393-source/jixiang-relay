package org.jixiang.relay;

import android.app.*;
import android.app.job.*;
import android.content.*;
import java.util.concurrent.*;
import org.json.JSONObject;

/** Optional, best-effort local notifications. No messages or file data are fetched. */
public final class AlertJob extends JobService {
    static final String CHANNEL="results", PERMISSION="android.permission.POST_NOTIFICATIONS";
    private static final int ID=602;
    private final ExecutorService worker=Executors.newSingleThreadExecutor();
    private volatile JobParameters active;
    static boolean allowed(Context c){
        NotificationManager m=c.getSystemService(NotificationManager.class);
        NotificationChannel channel=m.getNotificationChannel(CHANNEL);
        return m.areNotificationsEnabled()&&(channel==null||channel.getImportance()!=NotificationManager.IMPORTANCE_NONE);
    }
    static boolean enable(Context c,String last,boolean en){
        try{
            NotificationManager m=c.getSystemService(NotificationManager.class);
            m.createNotificationChannel(new NotificationChannel(CHANNEL,en?"Results":"任务结果",NotificationManager.IMPORTANCE_DEFAULT));
            if(!allowed(c)||Vault.id(c).isEmpty())return false;
            JobInfo j=new JobInfo.Builder(ID,new ComponentName(c,AlertJob.class))
                .setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY).setPeriodic(15*60*1000L).build();
            if(c.getSystemService(JobScheduler.class).schedule(j)!=JobScheduler.RESULT_SUCCESS)return false;
            Vault.setAlerts(c,true,last);
            return true;
        }catch(Exception e){return false;}
    }
    static void disable(Context c){
        Vault.setAlerts(c,false,"");
        c.getSystemService(JobScheduler.class).cancel(ID);
        c.getSystemService(NotificationManager.class).cancel(ID);
    }
    void publish(String latest,boolean en){
        if(latest.isEmpty()||latest.equals(Vault.last(this))||!allowed(this))return;
        Intent open=new Intent(this,MainActivity.class).putExtra("reviewUpdates",true);
        if(en)open.setClassName(this,getPackageName()+".English");
        PendingIntent intent=PendingIntent.getActivity(this,en?1:0,open,PendingIntent.FLAG_IMMUTABLE|PendingIntent.FLAG_UPDATE_CURRENT);
        Notification n=new Notification.Builder(this,CHANNEL).setSmallIcon(R.drawable.elephant)
            .setContentTitle(en?"Jixiang Relay":"即象随行").setContentText(en?"New task result":"有新的任务结果")
            .setContentIntent(intent).setAutoCancel(true).setVisibility(Notification.VISIBILITY_PRIVATE).build();
        getSystemService(NotificationManager.class).notify(ID,n);
        Vault.setAlerts(this,true,latest);
    }
    @Override public boolean onStartJob(JobParameters params){
        String id=Vault.id(this);
        if(id.isEmpty()||!Vault.enabled(this))return false;
        active=params;
        worker.execute(()->{
            try{
                Client link=Client.restore(Vault.load(this,id).getJSONObject("link"));
                String latest=link.call(Client.obj("op","updates","brief",true)).optString("latest");
                synchronized(Vault.class){
                    if(active==params&&Vault.current(this,id)&&Vault.enabled(this))publish(latest,link.english);
                }
            }catch(Client.Failure e){
                if("denied".equals(e.reason)||"expired".equals(e.reason))Vault.erase(this,id);
            }catch(Exception ignored){}
            finally{postCompletion(()->{if(active==params){active=null;jobFinished(params,false);}});}
        });
        return true;
    }
    private void postCompletion(Runnable r){new android.os.Handler(getMainLooper()).post(r);}
    @Override public boolean onStopJob(JobParameters params){if(active==params)active=null;return false;}
    @Override public void onDestroy(){active=null;worker.shutdownNow();super.onDestroy();}
}
