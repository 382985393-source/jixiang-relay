package org.jixiang.relay;

import android.Manifest;
import android.app.AlertDialog;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.net.Uri;
import android.os.*;
import android.widget.*;
import android.view.*;
import java.io.*;
import java.util.concurrent.*;
import java.util.Base64;
import org.json.*;

abstract class Tasks extends Shell {
    final Handler timer=new Handler(Looper.getMainLooper());
    final ExecutorService worker=Executors.newSingleThreadExecutor();
    Client client;
    volatile String saved="";
    volatile long deadline;
    String expiry(){
        return new java.text.SimpleDateFormat("MM-dd HH:mm",java.util.Locale.US).format(new java.util.Date(deadline*1000L));
    }
    void bind(Client link){
        client=link;link.english=en;
        link.checkpoint=()->{
            String id=saved;
            if(!id.isEmpty())Vault.save(this,id,link.snapshot(),deadline);
        };
    }
    void attach(Client link){
        bind(link);lastError="";read(true);
    }
    // The second direct connection is scoped to this activity. No vault, polling or alerts.
    Client standby;
    JSONObject standbyInfo;
    abstract boolean hasDraft();
    String hostName(JSONObject data){
        String label=data.optString("machine");
        return (label.isEmpty()?"":label+" · ")+data.optString("host");
    }
    boolean canChangeHost(){
        if(busy||offline||client==null||state==null)return false;
        if(!saved.isEmpty()){
            toast(t("先在菜单中选择「不再记住本次配对」。","Choose Forget saved session in the menu first."));return false;
        }
        if(client.hasPending()||hasDraft()){
            toast(t("请先处理草稿或核对提交结果。","Finish your draft or verify the submission first."));return false;
        }
        return true;
    }
    String totals(JSONObject info){
        return t("未读 ","Unread ")+info.optInt("unread")+t(" · 待确认 "," · Review ")+info.optInt("waiting")+
            t(" · 需修复 "," · Repairs ")+info.optInt("repairs")+t(" · 运行或排队 "," · Active or queued ")+info.optInt("running");
    }
    void machines(){
        if(busy||state==null||offline)return;
        if(standby==null){
            if(!canChangeHost())return;
            String[] opts={t("扫码添加第二台","Scan another computer"),t("从图片添加","Add from image")};
            popup=new AlertDialog.Builder(this).setTitle(hostName(state)+t(" · 仅本次"," · Temporary"))
                .setItems(opts,(d,i)->{if(i==0)scan();else pickImage();}).show();
            return;
        }
        Client next=standby;
        String channel=standbyInfo.optString("channel");
        work(()->{
            try{return next.call(Client.obj("op","overview","channel",channel));}
            catch(Client.Failure e){return null;}
        },info->{
            if(standby!=next||state==null)return;
            boolean live=info!=null&&channel.equals(info.optString("channel"))&&standbyInfo.optString("host").equals(info.optString("host"));
            if(live)standbyInfo=info;
            AlertDialog.Builder panel=new AlertDialog.Builder(this).setTitle(t("当前 ","Current ")+hostName(state))
                .setMessage(t("另一台 ","Other ")+hostName(standbyInfo)+"\n"+(live?totals(info):t("连接不可用，请重试。","Unavailable. Try again.")))
                .setNegativeButton(t("关闭","Close"),null)
                .setNeutralButton(t("移除另一台","Remove other"),(d,i)->removeOther(next));
            if(live)panel.setPositiveButton(t("切换","Switch"),(d,i)->switchTo(next));
            popup=panel.show();
        });
    }
    void removeOther(Client next){
        if(next==null||standby!=next)return;
        confirm(t("移除另一台电脑","Remove other computer"),hostName(standbyInfo)+t("\n会中止该配对提交的运行中任务。","\nStops in-flight tasks from that pairing."),t("移除","Remove"),()->{
            if(standby!=next||busy)return;
            work(()->{
                try{next.call(Client.obj("op","logout"));return true;}
                catch(Client.Failure ex){return "denied".equals(ex.reason);}
            },ok->{
                if(standby!=next)return;
                standby=null;standbyInfo=null;current();
                if(!ok)toast(t("已从手机移除，请在另一台电脑撤销配对。","Removed locally. Revoke the pairing on the other computer."));
            });
        });
    }
    void switchTo(Client next){
        if(next==null||standby!=next||!canChangeHost())return;
        Client active=client;
        String expected=standbyInfo.optString("channel");
        confirm(t("切换电脑","Switch computer"),hostName(state)+" → "+hostName(standbyInfo)+
            t("\n将重新核对授权。两台配对都只保留在内存中。","\nRecheck access. Both connections stay in memory only."),
            t("确认切换","Confirm switch"),()->{
                if(standby!=next||active!=client||!canChangeHost())return;
                next.english=en;
                work(()->{
                    try{return next.state("","","");}catch(Client.Failure ex){return null;}
                },data->{
                    if(client!=active||standby!=next||!canChangeHost())return;
                    if(data==null||!"0.9.0".equals(data.optString("server"))||!expected.equals(data.optString("channel"))||
                       !standbyInfo.optString("host").equals(data.optString("host"))||data.optString("file").isEmpty()){
                        toast(t("未切换，请重新检查另一台电脑。","Switch failed. Check the other computer."));return;
                    }
                    hidePrivateViews();resetDraft();clearPicks();
                    standbyInfo=Client.obj("host",state.optString("host"),"channel",state.optString("channel"),"machine",state.optString("machine"));
                    standby=active;active.checkpoint=null;bind(next);state=data;fromAlert=false;
                    task=lastError="";file=data.optString("file");deadline=data.optLong("until");lastSync=Vault.now();
                    pane=1;current();
                });
            });
    }
    void addOther(String code,Uri uri){
        if(standby!=null||!canChangeHost())return;
        Client active=client;
        String first=state.optString("host");
        work(()->{
            Client link=null;
            try{
                link=new Client(uri==null?code:image(uri),en);
                if(link.address.equals(active.address))throw new Client.Failure("duplicate");
                link.connect();
                JSONObject info=link.call(Client.obj("op","overview","initial",true));
                if(!"0.9.0".equals(info.optString("server"))||info.optString("channel").isEmpty()||
                   info.optString("host").isEmpty()||first.equals(info.optString("host")))throw new Client.Failure("duplicate");
                return new Object[]{link,info};
            }catch(Client.Failure ex){
                if(link!=null)try{link.call(Client.obj("op","logout"));}catch(Client.Failure ignored){}
                throw new Client.Failure("otherHost");
            }
        },result->{
            if(client!=active||standby!=null)return;
            standby=(Client)result[0];standbyInfo=(JSONObject)result[1];current();machines();
        });
    }
    void remember(){
        if(standby!=null||client==null||state==null||offline||busy||!state.optBoolean("remember"))return;
        Client link=client;
        confirm(t("记住本次配对","Remember this session"),
            t("仅在自己的手机上使用。加密保存至 ","Use only on your own phone. Encrypted until ")+expiry()+
            t("。电脑撤销或重启服务后失效。"," or until the desktop revokes access or restarts."),
            t("记住","Remember"),()->{
                if(client!=link||busy||standby!=null)return;
                work(()->Vault.save(this,"",link.snapshot(),deadline),id->{
                    saved=id;toast(t("已记住本次配对","Session saved"));current();
                });
            });
    }
    void turnOn(){
        if(!Vault.current(this,saved)||state==null||offline)return;
        if(Build.VERSION.SDK_INT>=33&&checkSelfPermission(AlertJob.PERMISSION)!=PackageManager.PERMISSION_GRANTED){
            requestPermissions(new String[]{AlertJob.PERMISSION},14);return;
        }
        JSONArray alerts=state.optJSONArray("activity");
        String latest="";
        for(int i=0;alerts!=null&&i<alerts.length();i++){
            JSONObject update=alerts.optJSONObject(i);
            if(!update.optBoolean("read")){latest=update.optString("token");break;}
        }
        toast(AlertJob.enable(this,latest,en)?t("已开启结果提醒","Result alerts enabled"):error("alerts"));
    }
    JSONObject state;
    String file="", task="", lastError="";
    int pane, failures;
    boolean busy,foreground,offline,fromAlert;
    long lastSync;
    abstract boolean notification();
    byte[] download;
    AlertDialog sheet;
    abstract void resetDraft();
    abstract boolean editing();
    abstract void updateWhileTyping();
    abstract void clearPicks();
    abstract void home();
    void current(){if(!isFinishing()&&!isDestroyed())render();}
    interface Job<T>{T run() throws Exception;}
    interface Done<T>{void take(T value);}
    <T> void work(Job<T> job,Done<T> then){
        if(busy){toast(t("请稍候","Please wait"));return;}
        busy=true;timer.removeCallbacks(poll);indicate();
        worker.execute(()->{
            try{
                T result=job.run();
                runOnUiThread(()->{
                    if(isFinishing()||isDestroyed())return;
                    busy=false;indicate();then.take(result);schedule();
                });
            }catch(Exception ex){
                String code=ex instanceof Client.Failure?((Client.Failure)ex).reason:"input";
                runOnUiThread(()->{
                    if(isFinishing()||isDestroyed())return;
                    busy=false;handleError(code);indicate();schedule();
                });
            }
        });
    }
    String error(String why){
        switch(why){
            case "otherHost":return t("添加失败，请核对另一台电脑的配对码和版本。","Could not add computer. Check its pairing code and version.");
            case "handled":return t("提案已处理，请查看最新结果。","Proposal handled. Check the latest result.");
            case "conflict":return t("无法单独修改这一处，请重新核对。","Cannot isolate this edit. Review the proposal.");
            case "revoked":return t("电脑已断开本次配对，请重新扫码。","Session ended. Pair again.");
            case "storage":return t("请在电脑重存记录，勿重复提交。","Retry saving the record on desktop. Do not submit again.");
            case "stored_apply":return t("原件已写入，请在电脑仅重存记录。","Files saved. Retry only the record on desktop.");
            case "stored_undo":return t("原件已还原，请在电脑仅重存记录。","Files restored. Retry only the record on desktop.");
            case "stored_partial":return t("请先在电脑重存记录，再核对部分写入。","Save the record on desktop before checking partial writes.");
            case "cleanup":return t("请在电脑检查原件目录的临时文件。","Check the original folder for temporary files on desktop.");
            case "upgrade":return t("请将电脑端和手机端更新到同一版本。","Update both devices to the same version.");
            case "vault":return t("无法保存或恢复配对，请检查设备安全设置。","Cannot save or restore pairing. Check device security.");
            case "alerts":return t("无法开启提醒，请检查系统通知设置。","Cannot enable alerts. Check system notification settings.");
            case "check_first":return t("请先核对前一项任务。","Check the previous task first.");
            case "queue_full":return t("队列已满，稍后再试。","Queue full. Try later.");
            case "no_format":return t("此文件无法安全整理。","Cannot safely format this file.");
            case "qr":return t("请扫描有效的安卓直连码，并检查手机时间。","Scan a valid Android QR and check the device clock.");
            case "trust":return t("电脑证书验证失败，请重新扫码。","Certificate check failed. Scan again.");
            case "network":return t("连接中断，请检查两端网络和电脑防火墙。","Disconnected. Check both networks and the desktop firewall.");
            case "expired":case "wrong":return t("配对码已失效，请在电脑重新生成。","Pairing code expired. Issue another on the computer.");
            case "denied":return t("授权已失效或操作未获批准。","Pairing expired or action not allowed.");
            case "changed":return t("原件已改变，请先刷新再核对。","The original changed. Refresh and review.");
            case "busy":return t("任务执行中，请稍候。","A task is running. Please wait.");
            case "selection":return t("请选择有效的文件和改动。","Choose valid files and changes.");
            case "nomatch":return t("没有匹配的文字。","No matching text.");
            case "invalid_json":return t("JSON 有语法错误或重复键。","Invalid JSON or duplicate keys.");
            case "invalid_python":return t("Python 语法检查未通过。","Python syntax check failed.");
            case "limit":return t("请在电脑上清理旧任务。","Clear older tasks on the computer.");
            case "sensitive":return t("内容可能包含隐私或凭据，已拦截。","Possible credentials or private data blocked.");
            case "size":case "group_size":return t("内容太长，请减少文件或字数。","Reduce the file count or text length.");
            case "write":case "save":return t("保存失败，请检查文件及权限。","Save failed. Check files and permissions.");
            case "file":case "encoding":case "path":return t("请检查电脑上的原文件与编码。","Check the file and its encoding on the computer.");
            case "partial":return t("可能仅部分写入，请在电脑逐项核对。","Check originals on the computer for a partial write.");
            case "missing":case "assistant":case "timeout":case "reply":return t("请检查助手、登录、额度或网络。","Check the assistant, sign-in, quota and network.");
            case "pending":return t("正在核对原任务，请勿重发。","Checking the original request. Do not resubmit.");
            case "camera":return t("相机不可用，请从图片识别。","Camera unavailable. Choose a QR image.");
            default:return t("操作未完成，请检查内容后重试。","Action failed. Check your input and try again.");
        }
    }
    void hidePrivateViews(){
        download=null;
        if(popup!=null)popup.dismiss();
        if(sheet!=null)sheet.dismiss();
        popup=sheet=null;
    }
    void handleError(String code){
        if(client!=null && (code.equals("revoked")||code.equals("trust")||code.equals("expired"))){
            forget();
        }
        lastError=error(code);
        if(client!=null&&code.equals("network")){
            offline=true;state=null;hidePrivateViews();failures=Math.min(5,failures+1);
        }
        if(client==null||offline){current();return;}
        toast(lastError);
        if(code.equals("handled")||code.equals("changed")||code.equals("denied")||code.equals("pending")||code.startsWith("stored_"))read(true);
    }
    void indicate(){
        if(progress!=null)progress.setVisibility(busy?View.VISIBLE:View.INVISIBLE);
        if(status!=null)status.setText(client==null?(busy?t("连接中…","Connecting…"):"0.9.0"):
            offline?t("正在重连","Reconnecting"):t("电脑在线","Connected"));
    }
    void schedule(){
        timer.removeCallbacks(poll);
        if(!busy&&foreground&&client!=null)timer.postDelayed(poll,offline?Math.min(30000,1000L<<failures):3200);
    }
    final Runnable poll=()->{
        if(!busy&&foreground&&client!=null){
            read(false);
        }
    };
    void read(boolean full){
        if(busy||client==null)return;
        Client link=client;
        String currentFile=file,currentTask=task;
        String tag=state==null||full||offline||fromAlert?"":state.optString("tag");
        work(()->{
            if(deadline>0&&deadline<=Vault.now())throw new Client.Failure("revoked");
            try{
            JSONObject receipt=link.receipt();
            String activeFile=receipt!=null?receipt.optString("file"):currentFile;
            String activeTask=receipt!=null?receipt.optString("id"):currentTask;
            JSONObject data=link.state(activeFile,activeTask,receipt==null?tag:"");
            return Client.obj("data",data,"receipt",receipt);
            }catch(Client.Failure e){
                if("denied".equals(e.reason))throw new Client.Failure("revoked");
                throw e;
            }
        },answer->{
            if(client!=link || !file.equals(currentFile)||!task.equals(currentTask))return;
            JSONObject data=answer.optJSONObject("data"),receipt=answer.optJSONObject("receipt");
            offline=false;failures=0;lastError="";indicate();
            if(receipt!=null){
                task=receipt.optString("id");pane=1;clearPicks();
                try{link.acknowledge();}catch(Client.Failure e){
                    Vault.erase(this,saved);saved="";toast(error("vault"));
                }
                if(!task.isEmpty())resetDraft();
                if(task.isEmpty()||data.optJSONArray("details").length()==0)
                    toast(t("请先查看电脑历史，未自动重发。","Check desktop history. Nothing was resent."));
                else if(!task.equals(currentTask))toast(t("已找到原任务","Original task found"));
            }
            lastSync=Vault.now();
            if(data.optBoolean("same"))return;
            if(!"0.9.0".equals(data.optString("server"))){forget();current();toast(error("upgrade"));return;}
            int y=viewport==null?0:viewport.getScrollY();
            boolean typing=!full&&receipt==null&&state!=null&&pane==0&&editing()
                &&file.equals(data.optString("file"))&&state.optBoolean("ai")==data.optBoolean("ai")
                &&(task.isEmpty()||data.optJSONArray("details").length()>0);
            if(sheet!=null&&sheet.isShowing()&&state!=null&&!task.isEmpty()){
                JSONArray before=state.optJSONArray("details"),after=data.optJSONArray("details");
                if(before!=null&&before.length()>0&&"review".equals(before.optJSONObject(before.length()-1).optString("status"))
                        &&(after==null||after.length()==0||!"review".equals(after.optJSONObject(after.length()-1).optString("status")))){
                    hidePrivateViews();toast(error("handled"));
                }
            }
            state=data;file=data.optString("file");deadline=data.optLong("until");
            if(!saved.isEmpty()&&(!state.optBoolean("remember")||!Vault.current(this,saved))){
                Vault.erase(this,saved);saved="";
            }
            if(!task.isEmpty()&&data.optJSONArray("details").length()==0)task="";
            if(receipt!=null)fromAlert=false;
            if(notification())return;
            if(typing){updateWhileTyping();return;}
            current();
            if(!full&&pane!=0&&receipt==null)viewport.post(()->viewport.scrollTo(0,y));
        });
    }
    void forget(){
        timer.removeCallbacks(poll);
        Vault.erase(this,saved);saved="";deadline=0;
        if(standby!=null)toast(t("另一台连接已从手机移除，请在该电脑撤销配对。","Other connection cleared locally. Revoke it on that computer."));
        standby=null;standbyInfo=null;
        client=null;state=null;fromAlert=false;file=task=lastError="";pane=0;offline=false;failures=0;
        hidePrivateViews();resetDraft();clearPicks();
    }
    void changeLanguage(){
        en=!en;setTitle(title());if(client!=null)client.english=en;
        lastError="";current();if(client!=null&&!busy)read(true);
    }
    void actions(){
        if(client==null)return;
        boolean canSave=standby==null&&state!=null&&state.optBoolean("remember")&&!offline;
        boolean kept=!saved.isEmpty(),alerts=Vault.enabled(this);
        java.util.List<String> items=new java.util.ArrayList<>();
        items.add(t("刷新","Refresh"));items.add(standby!=null&&!offline?t("移除另一台电脑","Remove other computer"):t("断开配对","Disconnect"));items.add(t("关于与许可","About & licenses"));
        if(kept||canSave)items.add(kept?t("不再记住本次配对","Forget saved session"):t("记住本次配对","Remember session"));
        if(kept)items.add(alerts?t("关闭结果提醒","Disable alerts"):t("开启结果提醒","Enable alerts"));
        String[] opts=items.toArray(new String[0]);
        String info=deadline==0?"":t("\n有效至 ","\nExpires ")+expiry();
        popup=new AlertDialog.Builder(this).setTitle(title()+" 0.9.0"+info).setItems(opts,(d,i)->{
            if(i==0)read(true);
            if(i==1&&standby!=null&&!offline){removeOther(standby);return;}
            if(i==1)confirm(opts[i],t("断开后需重新扫码。","Scan a new code to reconnect."),opts[i],()->{
                if(offline){forget();current();toast(t("请在电脑撤销设备","Also revoke the phone on your computer"));return;}
                Client link=client;
                work(()->link.call(Client.obj("op","logout")),x->{forget();current();});
            });
            if(i==2)about();
            if(i==3){
                if(!kept)remember();
                else {Vault.erase(this,saved);saved="";toast(t("配对仅保留在内存","Session kept in memory only"));current();}
            }
            if(i==4){
                if(alerts){AlertJob.disable(this);toast(t("已关闭提醒","Alerts disabled"));}
                else confirm(opts[i],t("系统约每 15 分钟或更久检查一次。只提醒有新结果，不显示内容。","Android checks about every 15 minutes or later. Alerts hide task content."),opts[i],this::turnOn);
            }
        }).show();
    }
    void license(StringBuilder s,String asset){
        try(BufferedReader in=new BufferedReader(new InputStreamReader(getAssets().open(asset),"UTF-8"))){
            String line;while((line=in.readLine())!=null)s.append(line).append('\n');
        }catch(IOException e){s.append(t("许可文件暂不可用。","License file unavailable.")).append('\n');}
    }
    void about(){
        StringBuilder s=new StringBuilder();
        s.append(t("即象随行 · 社区许可 1.0","Jixiang Relay · Community License 1.0"));
        s.append("\n© 2026 Jixiang Relay Contributors\n\n");
        license(s,"Jixiang-LICENSE.txt");
        s.append("\n");
        license(s,"Jixiang-NOTICE.md");
        s.append("\n").append(t("扫码组件","QR reader")).append(" · ZXing Core 3.5.4\nCopyright ZXing authors\n");
        license(s,"ZXing-LICENSE.txt");
        new AlertDialog.Builder(this).setTitle(title()+" 0.9.0").setMessage(s.toString()).setPositiveButton(t("关闭","Close"),null).show();
    }
    void scan(){
        if(checkSelfPermission(Manifest.permission.CAMERA)!=PackageManager.PERMISSION_GRANTED)
            requestPermissions(new String[]{Manifest.permission.CAMERA},10);
        else startActivityForResult(new Intent(this,ScanActivity.class).putExtra("en",en),11);
    }
    @Override public void onRequestPermissionsResult(int r,String[] p,int[] granted){
        super.onRequestPermissionsResult(r,p,granted);
        if(r==14){
            if(granted.length>0&&granted[0]==PackageManager.PERMISSION_GRANTED)turnOn();
            else toast(error("alerts"));
            return;
        }
        if(r==10 && granted.length>0 && granted[0]==PackageManager.PERMISSION_GRANTED)scan();
        else handleError("camera");
    }
    void pickImage(){
        try{startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("image/*"),12);}
        catch(Exception e){handleError("qr");}
    }
    String image(Uri uri) throws Client.Failure{
        try{
            if(!"content".equals(uri.getScheme()))throw new IOException();
            BitmapFactory.Options opt=new BitmapFactory.Options();opt.inJustDecodeBounds=true;
            try(InputStream in=getContentResolver().openInputStream(uri)){BitmapFactory.decodeStream(in,null,opt);}
            if(opt.outWidth<=0||opt.outHeight<=0||Math.max(opt.outWidth,opt.outHeight)>24000)throw new IOException();
            opt.inJustDecodeBounds=false;opt.inSampleSize=1;
            while(Math.max(opt.outWidth,opt.outHeight)/opt.inSampleSize>1900)opt.inSampleSize*=2;
            try(InputStream in=getContentResolver().openInputStream(uri)){
                Bitmap b=BitmapFactory.decodeStream(in,null,opt);
                int w=b.getWidth(),h=b.getHeight();int[] pixels=new int[w*h];
                b.getPixels(pixels,0,w,0,0,w,h);b.recycle();
                return Reader.pixels(w,h,pixels);
            }
        }catch(Exception e){throw new Client.Failure("qr");}
    }
    void connect(String code,Uri uri){
        if(client!=null){addOther(code,uri);return;}
        work(()->{
            Client link=new Client(uri==null?code:image(uri),en);
            link.connect();return link;
        },this::attach);
    }
    void export(byte[] bytes,String filename,String mime){
        download=bytes;
        try{startActivityForResult(new Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
            .setType(mime).putExtra(Intent.EXTRA_TITLE,filename),13);}
        catch(Exception e){download=null;handleError("save");}
    }
    @Override protected void onActivityResult(int req,int result,Intent data){
        super.onActivityResult(req,result,data);
        byte[] payload=download;download=null;
        if(result==RESULT_FIRST_USER&&req==11){handleError("camera");return;}
        if(result!=RESULT_OK||data==null)return;
        if(req==11)connect(data.getStringExtra("packet"),null);
        if(req==12&&data.getData()!=null)connect(null,data.getData());
        if(req==13&&payload!=null&&data.getData()!=null&&"content".equals(data.getData().getScheme())){
            work(()->{
                try(OutputStream stream=getContentResolver().openOutputStream(data.getData(),"wt")){
                    stream.write(payload);return Boolean.TRUE;
                }catch(Exception e){throw new Client.Failure("save");}
            },v->toast(t("已保存","Saved")));
        }
    }
    void entry(Intent intent){
        fromAlert=intent.getBooleanExtra("reviewUpdates",false);
        en=intent.getComponent()!=null&&intent.getComponent().getClassName().endsWith(".English");
        setTitle(title());
        if(client!=null)client.english=en;
    }
    @Override public void onCreate(Bundle b){
        super.onCreate(b);entry(getIntent());render();
        String id=Vault.id(this);
        if(!id.isEmpty())work(()->{
            try{
                JSONObject data=Vault.load(this,id);
                Client link=Client.restore(data.getJSONObject("link"));
                deadline=data.getLong("until");return link;
            }catch(Exception e){
                Vault.erase(this,id);
                throw e instanceof Client.Failure?(Client.Failure)e:new Client.Failure("vault");
            }
        },link->{saved=id;attach(link);});
    }
    @Override protected void onNewIntent(Intent intent){super.onNewIntent(intent);setIntent(intent);entry(intent);render();if(!busy)read(true);}
    @Override protected void onResume(){super.onResume();foreground=true;if(!busy&&client!=null)read(true);}
    @Override protected void onPause(){foreground=false;timer.removeCallbacks(poll);super.onPause();}
    @Override protected void onDestroy(){timer.removeCallbacks(poll);worker.shutdownNow();super.onDestroy();}
}
