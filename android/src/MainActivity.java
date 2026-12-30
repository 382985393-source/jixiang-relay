package org.jixiang.relay;

import android.app.AlertDialog;
import android.content.Intent;
import android.content.res.ColorStateList;
import android.graphics.Typeface;
import android.text.*;
import android.view.*;
import android.widget.*;
import java.util.*;
import org.json.*;
import static org.jixiang.relay.Client.obj;

public final class MainActivity extends Tasks {
    String parent="";
    String mode="inspect",tool="local",prompt="",other="";
    final LinkedHashSet<String> chosen=new LinkedHashSet<>();
    final HashSet<String> skipped=new HashSet<>();
    final Map<String,JSONArray> sections=new LinkedHashMap<>();
    void clearPicks(){defaultTask="";skipped.clear();sections.clear();}
    void resetDraft(){parent=prompt=other="";chosen.clear();mode="inspect";tool="local";}
    void tab(int n){
        if(busy)return;
        pane=n;task=parent="";clearPicks();current();read(true);
    }
    void jump(String f,String id){
        if(busy)return;
        if(!file.equals(f))resetDraft();
        parent="";clearPicks();file=f;task=id;pane=id.isEmpty()?0:1;read(true);
    }
    @Override public void onBackPressed(){
        if(client!=null&&!task.isEmpty()){tab(1);return;}
        if(client!=null&&pane!=0){tab(0);return;}
        super.onBackPressed();
    }
    String name(String key){
        JSONArray a=state.optJSONArray("files");
        for(int i=0;i<a.length();i++){
            JSONObject f=a.optJSONObject(i);
            if(key.equals(f.optString("id")))return f.optString("name");
        }
        return "";
    }
    String label(String key){
        switch(key){
            case "inspect":return t("检查文件","Inspect");
            case "format":return t("整理格式","Format");
            case "append":return t("追加内容","Append");
            case "replace":return t("查找替换","Replace");
            case "ask":return t("对话","Chat");
            case "edit":return t("提出修改","Edit");
            case "codex":return "Codex";
            case "claude":return "Claude Code";
            case "local":return t("本机工具","Local tools");
            case "review":return t("待确认","Review");
            case "queued":return t("排队中","Queued");
            case "resolved":return t("已核对","Resolved");
            case "unsaved":return t("需在电脑重存","Retry save on desktop");
            case "original":return t("与原件一致","Original");
            case "unselected":return t("未选择","Skipped");
            case "saved":return t("已写入","Saved");
            case "unreadable":return t("无法读取","Unavailable");
            case "external":return t("另有修改","Changed elsewhere");
            case "running":return t("执行中","Running");
            case "undone":return t("已撤销","Undone");
            case "applied":return t("已写入","Saved");
            case "superseded":return t("已替代","Superseded");
            case "rejected":return t("已放弃","Discarded");
            case "interrupted":return t("已中断","Interrupted");
            case "cancelled":return t("已停止","Stopped");
            case "failed":return t("失败","Failed");
            case "partial":return t("需核对","Check files");
            default:return t("已完成","Done");
        }
    }
    void home(){
        body.setGravity(Gravity.CENTER_VERTICAL);
        body.addView(new Horizon(this),-1,dp(164));
        TextView h=text(t("连接你的电脑","Connect your computer"),25,INK,true);
        h.setGravity(Gravity.CENTER);put(h,14);
        TextView help=note(t("在电脑打开「连接手机 → 安卓直连」\n两端接入同一局域网或私网","On the computer, choose Pair phone → Android.\nJoin the same LAN or private network."));
        help.setGravity(Gravity.CENTER);put(help,10);
        if(!lastError.isEmpty())put(text(lastError,14,RED,false),14);
        put(button(t("扫码连接","Scan QR code"),true,this::scan),26);
        put(button(t("从图片识别","Choose QR image"),false,this::pickImage),10);
        TextView more=text(t("仅扫描自己电脑上的配对码","Only scan a code from your own computer."),13,MUTED,false);
        more.setGravity(Gravity.CENTER);put(more,15);
        Button about=button(t("关于与许可","About & licenses"),false,this::about);
        about.setBackgroundColor(PAPER);about.setTextSize(13);put(about,10);
    }
    void render(){
        primaryEditor=secondaryEditor=null;
        selection=null;excerpt=null;
        page(client!=null,pane);indicate();
        if(client==null){home();return;}
        if(offline){
            put(text(error("network"),14,RED,true),6);
            put(button(t("立即重连","Retry connection"),false,()->read(true)),10);
            put(note(t("已隐藏文件与任务，验证连接后恢复。","Files and tasks stay hidden until the connection is verified.")),12);
            return;
        }
        if(state==null||!file.equals(state.optString("file"))){
            put(note(t("正在同步…","Syncing…")),20);
            return;
        }
        if(pane==0)compose();
        else if(pane==2)files();
        else if(task.isEmpty())history();
        else detail();
    }
    void chooseFiles(){
        JSONArray files=state.optJSONArray("files");
        String[] options=new String[files.length()];boolean[] picks=new boolean[files.length()];
        for(int i=0;i<files.length();i++){
            JSONObject f=files.optJSONObject(i);options[i]=f.optString("name");
            picks[i]=chosen.contains(f.optString("id"));
        }
        popup=new AlertDialog.Builder(this).setTitle(t("选择文件","Select files"))
            .setMultiChoiceItems(options,picks,(d,i,yes)->picks[i]=yes)
            .setNegativeButton(t("取消","Cancel"),null)
            .setPositiveButton(t("确定","Done"),(d,which)->{
                LinkedHashSet<String> updated=new LinkedHashSet<>();
                for(int i=0;i<picks.length;i++)if(picks[i])updated.add(files.optJSONObject(i).optString("id"));
                if(updated.isEmpty()||updated.size()>6){toast(error("selection"));return;}
                if(updated.size()!=1||!updated.contains(file))task=parent="";
                chosen.clear();chosen.addAll(updated);
                if(chosen.size()>1&&mode.equals("append"))mode="inspect";
                if(!chosen.contains(file)){
                    file=chosen.iterator().next();read(true);
                }else current();
            }).show();
    }
    void choices(String heading,List<String> values,boolean tools){
        String[] labels=new String[values.size()];
        for(int i=0;i<labels.length;i++)labels[i]=label(values.get(i));
        popup=new AlertDialog.Builder(this).setTitle(heading).setItems(labels,(d,i)->{
            if(tools){tool=values.get(i);if(tool.equals("local"))task=parent="";mode=tool.equals("local")?"inspect":"ask";}
            else mode=values.get(i);
            current();
        }).show();
    }
    void pickTool(){
        ArrayList<String> list=new ArrayList<>();list.add("local");
        if(state.optBoolean("ai")){
            JSONArray all=state.optJSONArray("tools");
            for(int i=0;i<all.length();i++)if(Arrays.asList("codex","claude").contains(all.optString(i)))list.add(all.optString(i));
        }
        choices(t("选择助手","Choose assistant"),list,true);
    }
    private EditText primaryEditor,secondaryEditor;
    @Override boolean editing(){
        return (primaryEditor!=null&&primaryEditor.hasFocus())||(secondaryEditor!=null&&secondaryEditor.hasFocus());
    }
    EditText field(boolean secondary,String hint){
        EditText edit=new EditText(this);edit.setGravity(Gravity.START|Gravity.TOP);
        edit.setTextSize(16);edit.setTextColor(INK);edit.setHintTextColor(MUTED);
        edit.setMinLines(secondary?2:4);edit.setMaxLines(8);
        edit.setBackground(shape(PAPER,EDGE,12));inset(edit,12,10);
        edit.setInputType(InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_FLAG_MULTI_LINE);
        edit.setFilters(new InputFilter[]{new InputFilter.LengthFilter(3500)});
        if(secondary)secondaryEditor=edit;else primaryEditor=edit;
        edit.setHint(hint);edit.setText(secondary?other:prompt);
        edit.addTextChangedListener(new TextWatcher(){
            public void beforeTextChanged(CharSequence s,int st,int c,int a){}
            public void onTextChanged(CharSequence s,int st,int b,int c){
                if(secondary)other=s.toString();else prompt=s.toString();
            }
            public void afterTextChanged(Editable s){}
        });return edit;
    }
    private Button selection;
    private TextView excerpt;
    @Override void updateWhileTyping(){
        // Keep the actual editor and input connection alive during background updates.
        if(selection!=null)selection.setText(fileNames());
        if(excerpt!=null&&!parent.isEmpty())excerpt.setText(context());
    }
    void compose(){
        if(task.isEmpty())parent="";
        if(standby!=null)put(note(hostName(state)),6);
        heading(parent.isEmpty()?t("新任务","New task"):t("继续对话","Continue chat"));
        if(!parent.isEmpty()){
            excerpt=note(context());put(excerpt,6);
            put(button(t("改为新对话","Start fresh"),false,()->{task=parent="";current();read(true);}),8);
        }
        chosen.add(file);
        LinearLayout panel=card();
        place(panel,note(t("工作文件","Working files")),0);
        selection=button(fileNames(),false,this::chooseFiles);place(panel,selection,7);
        place(panel,note(t("助手与操作","Assistant and action")),16);
        LinearLayout line=row();
        share(line,button(label(tool),false,this::pickTool),0);
        share(line,button(label(mode),false,()->choices(t("选择操作","Choose action"),!tool.equals("local")?
            Arrays.asList("ask","edit"):chosen.size()>1?Arrays.asList("inspect","format","replace"):
            Arrays.asList("inspect","format","replace","append"),false)),8);
        place(panel,line,7);
        boolean simple=mode.equals("inspect")||mode.equals("format");
        if(!simple){
            String hint=mode.equals("replace")?t("要查找的文字","Text to find"):mode.equals("append")?t("要追加的内容","Text to append"):
                mode.equals("edit")?t("描述希望修改的内容","Describe your changes"):t("想问什么？","Ask a question");
            place(panel,field(false,hint),13);
            if(mode.equals("replace"))place(panel,field(true,t("替换内容，留空表示删除","Replacement, empty to delete")),10);
        }else place(panel,note(mode.equals("inspect")?t("检查行数、待办和行末空白。","Check line count, open items and trailing spaces."):
            t("生成格式建议，确认前不改原件。","Preview formatting before saving.")),14);
        if(waiting())place(panel,note(queueHint()),12);
        Button send=button(tool.equals("local")?t("运行任务","Run task"):t("核对并发送","Review and send"),true,this::submit);
        availability(send);place(panel,send,17);
        put(note((state.optBoolean("write")?t("可写入和撤销","Save and undo enabled"):t("需在电脑端确认写入","Desktop approval required"))+" · "+
            (state.optBoolean("ai")?t("已授权 AI","AI allowed"):t("仅限本机工具","Local tools only"))),14);
        if(standby==null&&state.optBoolean("remember")&&saved.isEmpty()&&!offline)
            put(button(t("记住本次配对","Remember session"),false,this::remember),12);
        if(!state.optString("error").isEmpty())put(text(error(state.optString("error")),14,RED,true),10);
        JSONArray inbox=state.optJSONArray("inbox");
        if(inbox.length()>0)put(button(label("review")+" · "+inbox.length(),false,()->tab(1)),15);
    }
    void availability(Button b){b.setEnabled(!offline);b.setAlpha(offline?.48f:1f);}
    String fileNames(){
        ArrayList<String> values=new ArrayList<>();for(String k:chosen)values.add(name(k));
        return TextUtils.join(en?", ":"、",values);
    }
    String queueHint(){
        return t("同一文件按顺序执行。文件变动后需重新核对。","Tasks on the same file run in order. Changes require review.");
    }
    boolean waiting(){
        JSONArray list=state.optJSONArray("tasks");
        for(int i=0;i<list.length();i++){
            String s=list.optJSONObject(i).optString("status");
            if("running".equals(s)||"queued".equals(s))return true;
        }
        return state.optJSONArray("processing")!=null&&state.optJSONArray("processing").length()>=4;
    }
    String context(){
        if(parent.isEmpty())return t("新对话，不附带历史。","New chat without history.");
        JSONArray thread=state.optJSONArray("details");
        List<String> turns=new ArrayList<>();
        for(int i=thread.length()-1;i>=0&&turns.size()<4;i--){
            JSONObject previous=thread.optJSONObject(i);
            boolean running="running".equals(previous.optString("status"));
            if("local".equals(previous.optString("tool"))||(!running&&previous.optString("answer").isEmpty()))continue;
            String q=previous.optString("prompt");
            turns.add(0,"• "+(q.length()>65?q.substring(0,65)+"…":q)+(running?t("（完成后）"," (when complete)"):""));
        }
        return t("将附带以下问答摘要","Included conversation excerpts")+"\n"+String.join("\n",turns);
    }
    void submit(){
        if(busy||offline||client==null||state==null||!file.equals(state.optString("file")))return;
        if(!mode.equals("inspect")&&!mode.equals("format")&&prompt.trim().isEmpty()){
            toast(t("请填写任务内容。","Enter your request."));return;
        }
        final boolean ai=!tool.equals("local");
        if(ai&&!state.optBoolean("ai")){toast(error("denied"));return;}
        final String anchor=file;final Client link=client;
        JSONArray ids=new JSONArray(chosen);
        JSONObject p=obj("file",anchor,"tool",tool,"mode",mode,"consent",ai,
            "prompt",mode.equals("inspect")||mode.equals("format")?"":prompt,"other",mode.equals("replace")?other:"",
            "version",state.optString("version"),"enqueue",true,"parent",ai&&ids.length()==1?parent:"");
        String draft=prompt,replacement=other,branch=parent;
        Runnable review=()->{
            if(link!=client||offline||!anchor.equals(file)||!new JSONArray(chosen).toString().equals(ids.toString())
                    ||!p.optString("mode").equals(mode)||!p.optString("tool").equals(tool)
                    ||!prompt.equals(draft)||!other.equals(replacement)||!branch.equals(parent)){
                toast(error("changed"));return;
            }
            reviewSubmission(link,anchor,p,ai);
        };
        if(ids.length()==1){review.run();return;}
        // Freeze all versions before displaying consent. The desktop validates each again under its lock.
        work(()->{
            JSONObject versions=link.versions(anchor,ids);
            if(!versions.optString(anchor).equals(p.optString("version")))throw new Client.Failure("changed");
            p.put("files",ids);p.put("versions",versions);
            return true;
        },ok->review.run());
    }
    void reviewSubmission(Client link,String anchor,JSONObject p,boolean ai){
        long expires=android.os.SystemClock.elapsedRealtime()+120000;
        Runnable send=()->{
            if(android.os.SystemClock.elapsedRealtime()>expires){toast(error("changed"));return;}
            if(link!=client||offline||!anchor.equals(file))return;
            work(()->link.submit(p),id->{resetDraft();jump(anchor,id);});
        };
        if(p.has("files")){
            String plan=label(mode)+" · "+fileNames()+"\n\n"+p.optString("prompt")+"\n\n"+
                (mode.equals("inspect")||mode.equals("ask")?t("只读，返回结果。","Read only. Return results."):
                t("逐块审阅并检查格式，写入需单独确认。","Review changes and check format. Save separately."))+
                (ai?"\n\n"+label(tool)+t(" 将收到文件全文和任务，可能计费。"," will receive full files and request. Charges may apply."):"");
            confirm(t("核对计划","Review plan"),plan,ai?t("确认发送","Send"):t("运行","Run"),send);
            return;
        }
        if(ai)confirm(t("确认发送给 ","Send to ")+label(tool),fileNames()+"\n\n"+
            context()+"\n\n"+queueHint()+"\n\n"+
            t("将发送全文和任务，使用电脑账号，可能产生费用。","Send files and request with the desktop account. Charges may apply."),
            t("确认发送","Send"),send);
        else if(waiting())confirm(t("加入队列","Queue task"),queueHint(),t("加入队列","Queue task"),send);
        else send.run();
    }
    int pageLimit=30;
    String defaultTask="";
    JSONObject currentJob(){
        JSONArray a=state==null?null:state.optJSONArray("details");
        return a==null||a.length()==0?null:a.optJSONObject(a.length()-1);
    }
    JSONObject readRequest(JSONObject item){
        return obj("op","readActivity","channel",state.optString("channel"),"task",item.optString("id"),"token",item.optString("token"));
    }
    void openItem(JSONObject item){
        if(busy||client==null||offline)return;
        Client link=client;
        String f=item.optString("file"),id=item.optString("id");
        if(!item.has("token")||item.optBoolean("read")){jump(f,id);return;}
        JSONObject request=readRequest(item);
        work(()->link.call(request),r->{if(client==link)jump(f,id);});
    }
    @Override boolean notification(){
        if(!fromAlert)return false;
        fromAlert=false;
        if(!prompt.isEmpty()||!other.isEmpty()||!parent.isEmpty()||sheet!=null&&sheet.isShowing()||popup!=null&&popup.isShowing()){
            toast(t("任务有更新，请查看任务中心。","Updates available in Tasks."));return false;
        }
        JSONArray items=state.optJSONArray("activity");
        JSONObject match=null;
        int count=0;
        for(int i=0;items!=null&&i<items.length();i++){
            JSONObject item=items.optJSONObject(i);
            if(!item.optBoolean("read")){match=item;count++;}
        }
        if(count==1&&Vault.current(this,saved)&&match.optString("token").equals(Vault.last(this))){
            openItem(match);return true;
        }
        pane=1;task="";clearPicks();return false;
    }
    @Override boolean hasDraft(){return !prompt.isEmpty()||!other.isEmpty()||!parent.isEmpty();}
    void computerRow(){
        put(button(t("电脑 · ","Computers · ")+hostName(state),false,this::machines),9);
        put(note(t("设备 ","Device ")+state.optString("channel").substring(0,6)),6);
        JSONObject summary=state.optJSONObject("shared");
        if(summary==null||summary.optLong("until")<=state.optLong("now"))return;
        String value;
        switch(summary.optString("status")){
            case "active":value=t("运行中","Active");break;
            case "idle":value=t("空闲","Idle");break;
            case "notLoaded":value=t("未加载","Not loaded");break;
            case "systemError":value=t("异常","Error");break;
            default:return;
        }
        LinearLayout block=card();
        place(block,text(summary.optString("title")+" · "+value,16,INK,true),0);
        place(block,note(t("读取于 ","Read at ")+stamp(summary.optLong("at"))+
            t("\n有效至 ","\nUntil ")+stamp(summary.optLong("until"))),6);
    }
    void history(){
        heading(t("任务中心","Tasks"));
        computerRow();
        JSONArray fix=new JSONArray(),pending=new JSONArray(),results=new JSONArray();
        JSONArray feed=state.optJSONArray("activity");
        int count=0,unread=0;
        for(int i=0;feed!=null&&i<feed.length();i++){
            JSONObject item=feed.optJSONObject(i);
            if(!item.optBoolean("read"))unread++;
            String status=item.optString("status");
            if(status.equals("partial")||status.equals("unsaved"))fix.put(item);
            else if(status.equals("review"))pending.put(item);
            else if(++count<=pageLimit)results.put(item);
        }
        if(unread>0){
            JSONObject request=obj("op","readActivity","channel",state.optString("channel"),"all",true,"stamp",state.optString("activityStamp"));
            put(button(t("全部已读","Mark all read")+" · "+unread,false,()->change(request)),8);
        }
        list(fix,t("需修复","Needs repair"),true);
        list(pending,t("等你决定","Awaiting a decision"),true);
        list(state.optJSONArray("processing"),label("running"),true);
        list(state.optJSONArray("queue"),label("queued"),true);
        list(results,t("最近结果","Recent results"),false);
        if(count>pageLimit)put(button(t("再看一页","Show more"),false,()->{
            int y=viewport.getScrollY();pageLimit+=30;current();viewport.post(()->viewport.scrollTo(0,y));
        }),12);
    }
    void list(JSONArray items,String heading,boolean important){
        if(items==null||items.length()==0&&important)return;
        put(text(heading+" · "+items.length(),16,INK,true),18);
        if(items.length()==0)put(note(t("暂无任务","No tasks yet")),8);
        for(int i=0;i<items.length();i++){
            JSONObject j=items.optJSONObject(i);
            String subject=name(j.optString("file"));
            int n=j.optInt("count");
            if(n>1)subject+=" +"+(n-1);
            String when=stamp(j.optLong("at"));
            String mode=j.optBoolean("revised")?t("局部修改","Revision"):label(j.optString("mode"));
            String rank=j.has("rank")?"#"+j.optInt("rank")+" · ":"";
            String origin=j.optBoolean("mobile")?t("手机","Phone"):t("电脑","Desktop");
            String dot=j.has("token")&&!j.optBoolean("read")?"● ":"";
            String line=dot+label(j.optString("status"))+" · "+subject+"\n"+rank+mode+" · "+origin+" · "+when;
            Button b=button(line,false,()->openItem(j));
            b.setTextSize(14);b.setGravity(Gravity.START|Gravity.CENTER_VERTICAL);b.setMaxLines(3);b.setEllipsize(TextUtils.TruncateAt.END);
            put(b,7);
        }
    }
    String stamp(long time){
        return new java.text.SimpleDateFormat("MM-dd HH:mm:ss",Locale.US).format(new Date(time*1000L));
    }
    void projects(){
        JSONArray projects=state.optJSONArray("projects");
        if(projects==null||projects.length()==0)return;
        heading(t("常用项目","Projects"));
        for(int i=0;i<projects.length();i++){
            JSONObject p=projects.optJSONObject(i);
            JSONArray keys=p.optJSONArray("files");
            StringBuilder label=new StringBuilder((p.optBoolean("pin")?"★ ":"")+p.optString("name"));
            for(int j=0;j<keys.length();j++)label.append("\n").append(name(keys.optString(j)));
            put(button(label.toString(),false,()->{
                if(busy)return;
                Runnable take=()->{
                    resetDraft();clearPicks();task="";pane=0;file=keys.optString(0);
                    for(int j=0;j<keys.length();j++)chosen.add(keys.optString(j));
                    current();read(true);
                };
                if(prompt.isEmpty()&&other.isEmpty())take.run();
                else confirm(t("切换项目","Switch project"),t("清除当前草稿？","Clear the current draft?"),t("切换","Switch"),take);
            }),12);
            if(!p.optString("last").isEmpty())
                put(button(t("最近任务","Last task"),false,()->jump(p.optString("file"),p.optString("last"))),6);
        }
    }
    void checks(JSONObject job){
        if(!defaultTask.equals(task)){
            skipped.clear();defaultTask=task;
            JSONObject defaults=job.optJSONObject("defaults");
            JSONArray parts=job.optJSONArray("parts");
            if(parts==null)parts=new JSONArray().put(job);
            for(int i=0;defaults!=null&&i<parts.length();i++){
                JSONObject part=parts.optJSONObject(i);
                String key=part.optString("key",file);
                JSONArray diff=part.optJSONArray("changes"),picks=defaults.optJSONArray(key);
                if(diff==null||picks==null)continue;
                for(int j=0;j<diff.length();j++)skipped.add(key+"-"+j);
                for(int j=0;j<picks.length();j++)skipped.remove(key+"-"+picks.optInt(j));
            }
        }
        String status=job.optString("status");
        if(status.equals("review"))put(note(t("仅提案，原件未写入。","Proposal only. Originals unchanged.")),8);
        if(status.equals("done"))put(note(t("原件未修改。","Originals unchanged.")),8);
        if(job.optLong("saved")>0)put(note(t("写入 ","Saved ")+stamp(job.optLong("saved"))),8);
        if(job.optLong("restored")>0)put(note(t("撤销 ","Restored ")+stamp(job.optLong("restored"))),8);
        if(status.equals("applied")||status.equals("undone")){
            JSONObject checks=job.optJSONObject("checks");
            if(checks!=null)for(Iterator<String> it=checks.keys();it.hasNext();){
                String k=it.next(),type=checks.optString(k);
                put(note(name(k)+" · "+("text".equals(type)?t("文本检查","Text check"):type.toUpperCase(Locale.US)+t(" 语法检查"," syntax check"))),6);
            }
        }
        if(job.optLong("saved")>0||status.equals("review"))put(note(t("随行未运行构建或测试。","Relay did not run builds or tests.")),6);
        if(!job.optString("source").isEmpty())put(button(t("对照上版","Previous proposal"),false,()->jump(job.optString("file"),job.optString("source"))),8);
        if(!job.optString("replacedBy").isEmpty())put(button(t("看新提案","New proposal"),false,()->jump(job.optString("file"),job.optString("replacedBy"))),8);
    }
    void revise(String key,int index,JSONObject block){
        if(busy||offline||client==null||!state.optBoolean("write"))return;
        JSONObject old=currentJob();
        if(old==null||!"review".equals(old.optString("status"))||!task.equals(old.optString("id"))||!file.equals(old.optString("file")))return;
        String ref=task,anchor=file;Client link=client;
        JSONObject keep=new JSONObject();
        for(String k:sections.keySet()){
            JSONArray picked=new JSONArray();
            for(int j=0;j<sections.get(k).length();j++)if(!skipped.contains(k+"-"+j))picked.put(j);
            try{keep.put(k,picked);}catch(JSONException bad){toast(error("input"));return;}
        }
        LinearLayout panel=column();inset(panel,16,12);
        ScrollView scroll=new ScrollView(this);scroll.addView(panel,-1,-2);
        place(panel,note(name(key)+" · "+t("行 ","Line ")+block.optInt("n")),0);
        ArrayList<String> engines=new ArrayList<>();engines.add("local");
        JSONArray available=state.optJSONArray("tools");
        for(int i=0;state.optBoolean("ai")&&i<available.length();i++){
            String k=available.optString(i);
            if(k.equals("codex")||k.equals("claude"))engines.add(k);
        }
        Spinner engine=new Spinner(this);
        List<String> labels=new ArrayList<>();for(String k:engines)labels.add(label(k));
        engine.setAdapter(new ArrayAdapter<>(this,android.R.layout.simple_spinner_dropdown_item,labels));
        place(panel,engine,8);
        EditText feedback=new EditText(this);feedback.setHint(t("修改意见（必填）","Feedback (required)"));
        feedback.setFilters(new InputFilter[]{new InputFilter.LengthFilter(1000)});place(panel,feedback,8);
        EditText content=new EditText(this);content.setMinLines(3);content.setGravity(Gravity.TOP);
        StringBuilder current=new StringBuilder();JSONArray lines=block.optJSONArray("new");
        for(int k=0;k<lines.length();k++)current.append(lines.optString(k));
        content.setText(current.toString());place(panel,content,8);
        engine.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener(){
            public void onNothingSelected(AdapterView<?> p){}
            public void onItemSelected(AdapterView<?> p,View v,int i,long id){content.setVisibility(i==0?View.VISIBLE:View.GONE);}
        });
        place(panel,note(t("保留勾选，成功后原提案只读。写入需另行确认。","Keep selections. Previous proposal becomes read-only. Saving requires approval.")),6);
        place(panel,button(t("下一步","Next"),true,()->{
            if(busy||link!=client||!task.equals(ref))return;
            String instruction=feedback.getText().toString().trim(),tool=engines.get(engine.getSelectedItemPosition());
            boolean ai=!tool.equals("local");
            String replacement=ai?"":content.getText().toString();
            if(instruction.isEmpty()||replacement.length()>3500){toast(error("input"));return;}
            JSONObject spec=obj("task",ref,"proposal",old.optString("proposal"),"part",key,"index",index,"keep",keep,"confirm",true);
            JSONObject args=obj("file",anchor,"tool",tool,"mode",ai?"edit":"replace","consent",ai,"prompt",instruction,
                "other",replacement,"version",state.optString("version"),"revise",spec);
            long expiry=android.os.SystemClock.elapsedRealtime()+120000;
            String message=ai?label(tool)+t(" 将收到文件名、此处原文、提案及意见，可能计费。"," will receive the name, original block, proposal and feedback. Charges may apply."):
                t("仅在本机修改提案。空内容会删除这段文字。","Edit locally. Empty text deletes this block.");
            confirm(t("生成新提案","New proposal"),message+"\n\n"+instruction,ai?t("确认发送","Send"):t("生成","Create"),()->{
                if(busy||client!=link||!task.equals(ref)||offline||android.os.SystemClock.elapsedRealtime()>expiry){toast(error("changed"));return;}
                sheet.dismiss();
                work(()->{
                    if(old.has("parts")){
                        JSONArray members=old.optJSONArray("members");
                        args.put("files",members);args.put("versions",link.versions(anchor,members));
                    }
                    return link.submit(args);
                },id->jump(anchor,id));
            });
        }),12);
        sheet=new AlertDialog.Builder(this).setTitle(t("修改此处","Revise block")).setView(scroll).setNegativeButton(t("取消","Cancel"),null).show();
    }
    void files(){
        computerRow();
        put(note(state.optString("server")+" · "+t("有效至 ","Until ")+expiry()),6);
        put(note(t("上次同步 ","Last sync ")+stamp(lastSync)+t(" · 外出连接未验证。切网后再运行只读检查。"," · Remote access unverified. Inspect again after switching networks.")),6);
        put(note(!state.optBoolean("ai")?t("助手未授权","Assistants not authorized"):state.optJSONArray("tools").length()==0?
            t("未检测到助手","No assistants detected"):t("助手登录和额度未验证","Assistant sign-in and quota unverified")),6);
        projects();
        heading(t("已授权文件","Authorized files"));
        JSONArray items=state.optJSONArray("files");
        for(int i=0;i<items.length();i++){
            JSONObject f=items.optJSONObject(i);
            String id=f.optString("id");
            put(button(f.optString("name"),file.equals(id),()->{
                if(!busy&&!file.equals(id)){resetDraft();file=id;current();read(true);}
            }),9);
        }
        LinearLayout panel=card();place(panel,text(name(file),16,TEAL,true),0);
        String content=state.optString("text");
        JSONArray pics=state.optJSONArray("pictures");
        for(int i=0;pics!=null&&i<pics.length();i++){
            JSONObject pic=pics.optJSONObject(i);
            try{
                byte[] raw=Base64.getDecoder().decode(pic.optString("content"));
                android.graphics.BitmapFactory.Options size=new android.graphics.BitmapFactory.Options();
                size.inJustDecodeBounds=true;
                android.graphics.BitmapFactory.decodeByteArray(raw,0,raw.length,size);
                if(size.outWidth<1||size.outHeight<1||size.outWidth>1024||size.outHeight>1024)continue;
                android.graphics.Bitmap img=android.graphics.BitmapFactory.decodeByteArray(raw,0,raw.length);
                if(img==null)continue;
                ImageView v=new ImageView(this);v.setAdjustViewBounds(true);v.setMaxHeight(dp(300));
                v.setContentDescription(pic.optString("alt"));v.setImageBitmap(img);place(panel,v,10);
            }catch(IllegalArgumentException ignored){}
        }
        TextView txt=code(content,INK,WHITE);txt.setTextIsSelectable(true);place(panel,txt,10);
        put(button(t("用此文件派活","Start task with this file"),true,()->{resetDraft();tab(0);}),12);
    }
    TextView code(String value,int color,int fill){
        TextView v=text(value,14,color,false);v.setTypeface(Typeface.MONOSPACE);
        v.setBackground(shape(fill,0,8));inset(v,8,8);return v;
    }
    void detail(){
        JSONArray all=state.optJSONArray("details");
        if(all==null||all.length()==0){history();return;}
        JSONObject job=all.optJSONObject(all.length()-1);
        String status=job.optString("status");
        boolean group=job.has("parts"),review=status.equals("review");
        put(button(t("‹  返回任务","‹  All tasks"),false,()->tab(1)),4);
        heading(label(status));
        put(note(label(job.optString("tool"))+"  ·  "+label(job.optString("mode"))+"  ·  "+name(file)),7);
        if(!job.optString("prompt").isEmpty())put(code(job.optString("prompt"),TEAL,MINT),12);
        if(!job.optString("answer").isEmpty()){
            TextView answer=text(job.optString("answer"),16,INK,false);answer.setTextIsSelectable(true);put(answer,14);
        }
        if(!job.optString("error").isEmpty())put(text(error(job.optString("error")),14,RED,true),10);
        if(status.equals("partial"))put(text(error("partial"),14,RED,true),12);
        checks(job);
        sections.clear();
        if(group){
            JSONArray parts=job.optJSONArray("parts");
            for(int i=0;i<parts.length();i++){
                JSONObject part=parts.optJSONObject(i);
                if(status.equals("partial"))put(note(part.optString("name")+" · "+label(part.optString("disposition"))),8);
                changes(part.optString("key"),part.optString("name"),part,review);
            }
        }else if(job.has("changes"))changes(file,name(file),job,review);
        if(review&&!sections.isEmpty()){
            Button preview=button(t("预览所选改动","Preview selected changes"),true,()->preview(group));
            availability(preview);put(preview,16);
        }
        if(status.equals("applied")&&state.optBoolean("write")&&job.optBoolean("current")){
            Button undo=button(t("撤销本次写入","Undo this save"),false,()->{
                JSONObject args=obj("op","undo","task",task,"file",file);
                confirm(t("撤销写入","Undo save"),t("撤销本次写入的所有文件。中途改过的文件不会被覆盖。","Restore every saved file from this task. Newer edits are protected."),
                    t("确认撤销","Undo"),()->change(args));
            });availability(undo);put(undo,16);
        }
        if(review&&job.optBoolean("canReject")){
            String request=task,anchor=file;
            put(button(t("放弃建议","Discard proposal"),false,()->confirm(t("放弃建议","Discard proposal"),
                t("保留电脑原件。","Keep the originals."),t("放弃","Discard"),
                ()->change(obj("op","reject","file",anchor,"task",request)))),10);
        }
        if(status.equals("queued"))put(note(queueHint()),10);
        if(job.optBoolean("canCancel")){
            put(button(t("停止任务","Stop task"),false,()->change(obj("op","cancel","file",file,"task",task))),12);
        }
        if(!status.equals("superseded")&&!group&&state.optBoolean("ai")&&Arrays.asList("codex","claude").contains(job.optString("tool"))&&
                (status.equals("running")||!job.optString("answer").isEmpty())&&!status.equals("unsaved")){
            put(button(status.equals("running")?t("补充下一轮","Queue follow-up"):t("继续对话","Continue chat"),false,()->{
                if(busy)return;
                resetDraft();clearPicks();parent=task=job.optString("id");pane=0;
                tool=job.optString("tool");mode="ask";current();
            }),12);
        }
        put(button(t("新任务","New task"),false,()->{resetDraft();tab(0);}),12);
    }
    String join(JSONArray lines){
        StringBuilder result=new StringBuilder();
        for(int i=0;i<lines.length();i++){
            String line=lines.optString(i);
            int end=line.endsWith("\r\n")?2:line.endsWith("\n")?1:0;
            String s=line.substring(0,line.length()-end);
            int n=s.length();
            while(n>0&&(s.charAt(n-1)==' '||s.charAt(n-1)=='\t'))n--;
            result.append(s.substring(0,n).replace("\t","⇥")).append(s.substring(n).replace(' ','·').replace("\t","⇥"));
            result.append(end==2?" ↵ CRLF\n":end==1?" ↵\n":" ∎");
        }
        return result.toString();
    }
    void changes(String key,String title,JSONObject item,boolean active){
        JSONArray hunks=item.optJSONArray("changes");if(hunks==null||hunks.length()==0)return;
        boolean current=item.optBoolean("current");
        LinearLayout panel=card();place(panel,text(title,16,INK,true),0);
        if(!current)place(panel,text(t("原件已变化","File changed"),14,RED,true),6);
        if(active&&current)sections.put(key,hunks);
        for(int i=0;i<hunks.length();i++){
            JSONObject h=hunks.optJSONObject(i);
            String code=key+"-"+i;
            String line=t("行 ","Line ")+h.optInt("n");
            if(active&&current){
                CheckBox box=new CheckBox(this);box.setText(line);box.setMinHeight(dp(44));
                box.setTextColor(TEAL);box.setChecked(!skipped.contains(code));
                box.setOnCheckedChangeListener((v,value)->{if(value)skipped.remove(code);else skipped.add(code);});
                place(panel,box,6);
            }else{
                boolean included=false;JSONArray picks=item.optJSONArray("picks");
                if(picks!=null)for(int n=0;n<picks.length();n++)if(picks.optInt(n)==i)included=true;
                place(panel,note(line+(!included?t(" · 未选"," · Skipped"):"")),10);
            }
            if(active&&current&&state.optBoolean("write")&&currentJob().optBoolean("current")&&file.equals(currentJob().optString("file"))){
                final int index=i;
                place(panel,button(t("修改此处","Revise block"),false,()->revise(key,index,h)),5);
            }
            String old=join(h.optJSONArray("old")),next=join(h.optJSONArray("new"));
            if(!old.isEmpty())place(panel,code("− "+old,RED,ROSE),3);
            if(!next.isEmpty())place(panel,code("+ "+next,TEAL,MINT),3);
        }
    }
    void change(JSONObject args){
        if(busy||client==null||offline)return;
        Client link=client;
        work(()->link.call(args),r->{clearPicks();read(true);});
    }
    void preview(boolean group){
        if(client==null||offline||busy)return;
        JSONObject chosenParts=new JSONObject();JSONArray indices=null;
        try{
            for(String key:sections.keySet()){
                indices=new JSONArray();
                for(int i=0;i<sections.get(key).length();i++)if(!skipped.contains(key+"-"+i))indices.put(i);
                if(indices.length()>0)chosenParts.put(key,indices);
            }
        }catch(JSONException e){toast(error("input"));return;}
        if(chosenParts.length()==0){toast(error("selection"));return;}
        Object picks=group?chosenParts:indices;
        String ref=task,anchor=file;Client link=client;
        work(()->link.call(obj("op","preview","file",anchor,"task",ref,"picks",picks)),data->{
            ScrollView scroll=new ScrollView(this);LinearLayout panel=column();inset(panel,16,12);scroll.addView(panel,-1,-2);
            JSONArray files=group?data.optJSONArray("files"):new JSONArray().put(data);
            for(int i=0;i<files.length();i++){
                JSONObject f=files.optJSONObject(i);
                String check=f.optString("check");
                String caption=f.optString("name",name(anchor));
                if(check.equals("python")||check.equals("json"))caption+=" · "+(check.equals("python")?"Python":"JSON")+t(" 语法通过"," syntax OK");
                place(panel,text(caption,15,TEAL,true),8);
                TextView content=code(f.optString("content"),INK,PAPER);content.setTextIsSelectable(true);place(panel,content,8);
            }
            place(panel,button(group?t("下载 ZIP","Download ZIP"):t("导出预览","Export preview"),false,()->{
                if(busy||client!=link)return;
                if(group)work(()->link.call(obj("op","archive","file",anchor,"task",ref,"picks",picks)),res->{
                    export(Base64.getDecoder().decode(res.optString("zip")),"Jixiang-Relay.zip","application/zip");
                });
                else export(((data.optBoolean("bom")?"\ufeff":"")+data.optString("content")).getBytes(java.nio.charset.StandardCharsets.UTF_8),"Jixiang-preview.txt","text/plain");
            }),14);
            AlertDialog.Builder builder=new AlertDialog.Builder(this).setTitle(t("核对结果","Review changes")).setView(scroll)
                .setNegativeButton(t("返回","Back"),null);
            if(state.optBoolean("write"))builder.setPositiveButton(t("写入原件","Save to originals"),(d,w)->{
                if(link==client)change(obj("op","apply","task",ref,"file",anchor,"picks",picks,"approval",data.optString("approval")));
            });
            else place(panel,note(t("请在电脑端确认写入。","Approve the save on the computer.")),10);
            sheet=builder.show();
        });
    }
}
