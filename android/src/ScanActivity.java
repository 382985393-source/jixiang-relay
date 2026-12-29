package org.jixiang.relay;

import android.app.Activity;
import android.content.Intent;
import android.graphics.Color;
import android.hardware.Camera;
import android.os.Bundle;
import android.view.Gravity;
import android.view.SurfaceHolder;
import android.view.SurfaceView;
import android.view.WindowManager;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.TextView;

@SuppressWarnings("deprecation")
public final class ScanActivity extends Activity implements SurfaceHolder.Callback {
    private Camera camera;
    private SurfaceView surface;
    private boolean en;
    private boolean ready;
    private boolean accepting;
    private final java.util.concurrent.ExecutorService scan=java.util.concurrent.Executors.newSingleThreadExecutor();
    private int dp(int x){return (int)(x*getResources().getDisplayMetrics().density+.5f);}
    @Override public void onCreate(Bundle b){
        super.onCreate(b);
        en=getIntent().getBooleanExtra("en",false);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE|WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        LinearLayout root=new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(Color.rgb(11,39,37));
        root.setPadding(dp(16),dp(44),dp(16),dp(38));
        TextView title=new TextView(this);
        title.setText(en?"Scan the Android QR on your computer":"扫描电脑上的安卓直连码");
        title.setTextColor(Color.WHITE);title.setTextSize(18);title.setGravity(Gravity.CENTER);
        root.addView(title,-1,dp(80));
        surface=new SurfaceView(this);
        surface.getHolder().addCallback(this);
        root.addView(surface,new LinearLayout.LayoutParams(-1,0,1));
        TextView hint=new TextView(this);
        hint.setText(en?"Keep all four corners in view":"让二维码四角都在画面内");
        hint.setTextColor(Color.WHITE);hint.setGravity(Gravity.CENTER);
        root.addView(hint,-1,dp(64));
        Button back=new Button(this);back.setText(en?"Cancel":"取消");back.setAllCaps(false);
        back.setOnClickListener(v->finish());root.addView(back,-1,dp(50));
        setContentView(root);
    }
    public void surfaceCreated(SurfaceHolder holder){ready=true;start();}
    public void surfaceChanged(SurfaceHolder holder,int f,int w,int h){}
    public void surfaceDestroyed(SurfaceHolder holder){ready=false;release();}
    @Override protected void onResume(){super.onResume();if(ready)start();}
    @Override protected void onPause(){release();super.onPause();}
    @Override protected void onDestroy(){scan.shutdownNow();super.onDestroy();}
    private void release(){
        accepting=false;
        Camera previous=camera;camera=null;
        if(previous!=null){
            try{previous.setOneShotPreviewCallback(null);previous.stopPreview();}catch(RuntimeException ignored){}
            previous.release();
        }
    }
    private void error(){release();setResult(RESULT_FIRST_USER);finish();}
    private void start(){
        if(camera!=null||!ready||isFinishing())return;
        try{
            camera=Camera.open();
            Camera.Parameters p=camera.getParameters();
            Camera.Size best=null;
            for(Camera.Size size:p.getSupportedPreviewSizes()){
                if(size.width<=1600 && (best==null||best.width<size.width))best=size;
            }
            if(best!=null)p.setPreviewSize(best.width,best.height);
            if(p.getSupportedFocusModes().contains(Camera.Parameters.FOCUS_MODE_CONTINUOUS_PICTURE))
                p.setFocusMode(Camera.Parameters.FOCUS_MODE_CONTINUOUS_PICTURE);
            camera.setParameters(p);
            camera.setDisplayOrientation(90);
            camera.setPreviewDisplay(surface.getHolder());
            camera.startPreview();accepting=true;next();
        }catch(Exception e){error();}
    }
    private void next(){
        if(!accepting||camera==null)return;
        try{
            camera.setOneShotPreviewCallback((bytes,current)->{
                if(camera!=current||!accepting)return;
                if(bytes==null){error();return;}
                Camera.Size size;
                try{size=current.getParameters().getPreviewSize();}
                catch(RuntimeException unavailable){error();return;}
                if(size==null){error();return;}
                scan.execute(()->{
                    String result=null;
                    try{result=Reader.camera(bytes,size.width,size.height);}catch(RuntimeException ignored){}
                    final String value=result;
                    runOnUiThread(()->{
                        if(!accepting||camera!=current||isFinishing())return;
                        if(value!=null){
                            accepting=false;setResult(RESULT_OK,new Intent().putExtra("packet",value));finish();
                        }else surface.postDelayed(this::next,120);
                    });
                });
            });
        }catch(RuntimeException e){error();}
    }
}
