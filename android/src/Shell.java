package org.jixiang.relay;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Context;
import android.graphics.*;
import android.graphics.drawable.*;
import android.os.Bundle;
import android.view.*;
import android.widget.*;

/** Simple platform views, with a persistent toolbar and accessible touch targets. */
abstract class Shell extends Activity {
    static final int PAPER=0xfff4f8f6,WHITE=0xffffffff,INK=0xff112f2d,TEAL=0xff0e685e,
        MUTED=0xff526e69,EDGE=0xffd3e2dc,MINT=0xffdbf2e8,RED=0xff993f2b,ROSE=0xffffede7;
    boolean en;
    LinearLayout root,body,bar,tabs;
    ScrollView viewport;
    TextView status;
    ProgressBar progress;
    int dp(int n){return Math.round(getResources().getDisplayMetrics().density*n);}
    String t(String zh,String english){return en?english:zh;}
    abstract void changeLanguage();
    abstract void actions();
    abstract void render();
    abstract void tab(int number);
    String title(){return t("即象随行","Jixiang Relay");}
    @Override public void onCreate(Bundle b){
        super.onCreate(b);
        getWindow().setFlags(WindowManager.LayoutParams.FLAG_SECURE,WindowManager.LayoutParams.FLAG_SECURE);
        getWindow().getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_LAYOUT_STABLE|View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN
            |View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION|View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR|View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR);
        getWindow().setStatusBarColor(Color.TRANSPARENT);getWindow().setNavigationBarColor(Color.TRANSPARENT);
        root=column();root.setBackgroundColor(PAPER);
        root.setOnApplyWindowInsetsListener((v,w)->{
            v.setPadding(w.getSystemWindowInsetLeft(),w.getSystemWindowInsetTop(),w.getSystemWindowInsetRight(),w.getSystemWindowInsetBottom());
            return w.consumeSystemWindowInsets();
        });
        setContentView(root);
        root.requestApplyInsets();
    }
    LinearLayout column(){
        LinearLayout l=new LinearLayout(this);l.setOrientation(LinearLayout.VERTICAL);return l;
    }
    LinearLayout row(){
        LinearLayout l=new LinearLayout(this);l.setOrientation(LinearLayout.HORIZONTAL);
        l.setGravity(Gravity.CENTER_VERTICAL);return l;
    }
    GradientDrawable shape(int fill,int stroke,int radius){
        GradientDrawable d=new GradientDrawable();d.setColor(fill);d.setCornerRadius(dp(radius));
        if(stroke!=0)d.setStroke(dp(1),stroke);
        return d;
    }
    void inset(View v,int x,int y){v.setPadding(dp(x),dp(y),dp(x),dp(y));}
    TextView text(String value,int sp,int color,boolean strong){
        TextView v=new TextView(this);v.setText(value);v.setTextColor(color);v.setTextSize(sp);
        if(strong)v.setTypeface(Typeface.create("sans-serif-medium",Typeface.NORMAL));
        v.setIncludeFontPadding(true);v.setLineSpacing(dp(2),1.03f);return v;
    }
    TextView note(String s){return text(s,14,MUTED,false);}
    Button button(String value,boolean primary,Runnable fn){
        Button b=new Button(this);b.setAllCaps(false);b.setTextSize(15);b.setText(value);
        b.setTypeface(Typeface.create("sans-serif-medium",Typeface.NORMAL));
        b.setTextColor(primary?WHITE:TEAL);b.setMinHeight(dp(50));b.setMinimumHeight(dp(50));
        b.setMinWidth(0);b.setMinimumWidth(0);inset(b,12,8);
        b.setStateListAnimator(null);
        b.setBackground(new RippleDrawable(android.content.res.ColorStateList.valueOf(0x28066759),
            shape(primary?TEAL:WHITE,primary?0:EDGE,14),null));
        b.setOnClickListener(v->fn.run());return b;
    }
    void place(LinearLayout parent,View v,int top){
        LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(-1,-2);
        p.topMargin=dp(top);parent.addView(v,p);
    }
    void share(LinearLayout parent,View v,int before){
        LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(0,-2,1);p.leftMargin=dp(before);parent.addView(v,p);
    }
    void put(View v,int gap){place(body,v,gap);}
    LinearLayout card(){
        LinearLayout l=column();l.setBackground(shape(WHITE,EDGE,18));inset(l,16,15);put(l,14);return l;
    }
    void heading(String s){put(text(s,24,INK,true),8);}
    void toast(String s){Toast.makeText(this,s,Toast.LENGTH_SHORT).show();}
    AlertDialog popup;
    void confirm(String title,String msg,String action,Runnable fn){
        popup=new AlertDialog.Builder(this).setTitle(title).setMessage(msg).setNegativeButton(t("取消","Cancel"),null)
            .setPositiveButton(action,(d,w)->fn.run()).show();
    }
    void page(boolean connected,int page){
        root.removeAllViews();bar=row();inset(bar,16,6);bar.setBackgroundColor(WHITE);
        ImageView icon=new ImageView(this);icon.setImageResource(R.drawable.elephant);
        bar.addView(icon,dp(38),dp(38));
        LinearLayout id=column();
        id.addView(text(title(),17,INK,true));status=text("0.9.0",12,MUTED,false);id.addView(status);
        share(bar,id,10);
        Button language=button(en?"中文":"EN",false,this::changeLanguage);
        language.setBackgroundResource(android.R.drawable.list_selector_background);
        bar.addView(language,dp(62),dp(48));
        if(connected){
            Button more=button("•••",false,this::actions);
            more.setContentDescription(t("连接设置","Connection settings"));more.setTextSize(15);inset(more,2,0);
            more.setBackgroundResource(android.R.drawable.list_selector_background);
            bar.addView(more,dp(44),dp(48));
        }
        root.addView(bar,-1,-2);
        progress=new ProgressBar(this,null,android.R.attr.progressBarStyleHorizontal);progress.setIndeterminate(true);
        root.addView(progress,-1,dp(3));
        viewport=new ScrollView(this);
        viewport.setFillViewport(true);
        body=column();body.setPadding(dp(18),dp(10),dp(18),dp(26));viewport.addView(body,-1,-2);
        root.addView(viewport,new LinearLayout.LayoutParams(-1,0,1));
        if(connected){
            tabs=row();inset(tabs,10,8);tabs.setBackgroundColor(WHITE);
            String[] names={t("派活","New task"),t("任务","Tasks"),t("文件","Files")};
            for(int i=0;i<3;i++){
                final int n=i;Button b=button(names[i],false,()->tab(n));
                b.setTextSize(14);b.setTextColor(page==i?TEAL:MUTED);
                b.setBackground(new RippleDrawable(android.content.res.ColorStateList.valueOf(0x23086760),
                    shape(page==i?MINT:WHITE,0,13),null));
                b.setSelected(i==page);
                share(tabs,b,i==0?0:5);
            }
            root.addView(tabs,-1,-2);
        }
    }
    static class Horizon extends View {
        private final Paint p=new Paint(Paint.ANTI_ALIAS_FLAG);
        Horizon(Context c){super(c);}
        void poly(Canvas c,int color,float... v){
            Path x=new Path();x.moveTo(v[0],v[1]);for(int i=2;i<v.length;i+=2)x.lineTo(v[i],v[i+1]);
            x.close();p.setColor(color);c.drawPath(x,p);
        }
        @Override protected void onDraw(Canvas c){
            float scale=Math.min(getWidth()/320f,getHeight()/174f);
            c.translate((getWidth()-320*scale)/2f,(getHeight()-174*scale)/2f);c.scale(scale,scale);
            p.setColor(0xffffb47b);c.drawCircle(201,73,39,p);
            Path hills=new Path();hills.moveTo(10,99);hills.cubicTo(70,40,140,132,211,98);
            hills.cubicTo(262,69,290,79,310,98);hills.lineTo(310,114);hills.lineTo(10,114);
            p.setColor(0xffc6e5d9);c.drawPath(hills,p);
            p.setColor(0xff8abfb3);p.setStrokeWidth(1.5f);
            for(int i=0;i<9;i++){int l=20+i*10+i%3*11;c.drawLine(l,115+i*5,336-l,115+i*5,p);}
            poly(c,TEAL,112,113,206,113,191,127,128,127);
            poly(c,0xff16756d,156,39,156,107,98,107);
            poly(c,0xff49a897,151,75,151,107,116,107);
            poly(c,0xffeffcf9,164,46,164,107,206,107);
            poly(c,0xffdd7851,161,25,161,39,129,25);
            p.setColor(INK);p.setStrokeWidth(2.3f);c.drawLine(160,24,160,117,p);
            p.setColor(0xff6ca795);p.setStrokeWidth(1.4f);
            c.drawLine(78,49,85,53,p);c.drawLine(85,53,92,48,p);
            c.drawLine(99,34,104,37,p);c.drawLine(104,37,109,33,p);
        }
    }
}
