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
    void clearPicks(){skipped.clear();sections.clear();}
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
        Button about=button(t("关于与开源许可","About & licenses"),false,this::about);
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
        if(state.optBoolean("remember")&&saved.isEmpty()&&!offline)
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
        Runnable send=()->{
            if(link!=client||offline||!anchor.equals(file))return;
            work(()->link.submit(p),id->{resetDraft();jump(anchor,id);});
        };
        if(ai)confirm(t("确认发送给 ","Send to ")+label(tool),fileNames()+"\n\n"+
            context()+"\n\n"+queueHint()+"\n\n"+
            t("将发送全文和任务，使用电脑账号，可能产生费用。","Send files and request with the desktop account. Charges may apply."),
            t("确认发送","Send"),send);
        else if(waiting())confirm(t("加入队列","Queue task"),queueHint(),t("加入队列","Queue task"),send);
        else send.run();
    }
    void history(){
        heading(t("任务记录","Task history"));
        list(state.optJSONArray("processing"),label("running"),true);
        list(state.optJSONArray("queue"),label("queued"),true);
        list(state.optJSONArray("inbox"),t("待确认","For review"),true);
        list(state.optJSONArray("alerts"),t("最近结果","Recent results"),false);
        list(state.optJSONArray("tasks"),name(file),false);
    }
    void list(JSONArray items,String name,boolean important){
        if(items==null||items.length()==0&&important)return;
        put(text(name,16,INK,true),18);
        if(items.length()==0)put(note(t("暂无任务","No tasks yet")),8);
        for(int i=0;i<items.length();i++){
            JSONObject j=items.optJSONObject(i);
            String subject=j.optString("prompt");
            if(subject.isEmpty())subject=j.has("name")?j.optString("name"):label(j.optString("mode"));
            String when=new java.text.SimpleDateFormat("HH:mm",Locale.US).format(new Date(j.optLong("at")*1000L));
            Button b=button(label(j.optString("status"))+"  ·  "+when+"\n"+subject,false,()->jump(j.optString("file"),j.optString("id")));
            b.setTextSize(14);b.setGravity(Gravity.START|Gravity.CENTER_VERTICAL);b.setMaxLines(3);b.setEllipsize(TextUtils.TruncateAt.END);
            put(b,7);
        }
    }
    void files(){
        heading(t("已授权文件","Authorized files"));
        JSONArray items=state.optJSONArray("files");
        for(int i=0;i<items.length();i++){
            JSONObject f=items.optJSONObject(i);
            String id=f.optString("id");
            put(button(f.optString("name"),file.equals(id),()->{
                if(!busy&&!file.equals(id)){resetDraft();file=id;read(true);}
            }),9);
        }
        LinearLayout panel=card();place(panel,text(name(file),16,TEAL,true),0);
        String content=state.optString("text");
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
        if(!group&&state.optBoolean("ai")&&Arrays.asList("codex","claude").contains(job.optString("tool"))&&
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
                else export(data.optString("content").getBytes(java.nio.charset.StandardCharsets.UTF_8),"Jixiang-preview.txt","text/plain");
            }),14);
            AlertDialog.Builder builder=new AlertDialog.Builder(this).setTitle(t("核对结果","Review changes")).setView(scroll)
                .setNegativeButton(t("返回","Back"),null);
            if(state.optBoolean("write"))builder.setPositiveButton(t("写入原件","Save to originals"),(d,w)->{
                if(link==client)change(obj("op","apply","task",ref,"file",anchor,"picks",picks));
            });
            else place(panel,note(t("请在电脑端确认写入。","Approve the save on the computer.")),10);
            sheet=builder.show();
        });
    }
}
