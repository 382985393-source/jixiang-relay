package org.jixiang.relay;

import com.google.zxing.BinaryBitmap;
import com.google.zxing.DecodeHintType;
import java.util.Collections;
import com.google.zxing.LuminanceSource;
import com.google.zxing.PlanarYUVLuminanceSource;
import com.google.zxing.RGBLuminanceSource;
import com.google.zxing.common.HybridBinarizer;
import com.google.zxing.qrcode.QRCodeReader;

final class Reader {
    private static String find(LuminanceSource image) {
        BinaryBitmap bitmap=new BinaryBitmap(new HybridBinarizer(image));
        // A clean, square screenshot can have dense alignment patterns that confuse the detector.
        // Pure mode samples the grid directly. TLS, certificate and address checks stay in Client.
        for(DecodeHintType hint:new DecodeHintType[]{DecodeHintType.TRY_HARDER,DecodeHintType.PURE_BARCODE}){
            try{
                String result=new QRCodeReader().decode(bitmap,Collections.singletonMap(hint,Boolean.TRUE)).getText();
                if(result.length()<=2500&&result.startsWith("JXR1|"))return result;
            }catch(Exception ignored){}
        }
        return null;
    }
    static String pixels(int w,int h,int[] rgb){return find(new RGBLuminanceSource(w,h,rgb));}
    static String camera(byte[] y,int w,int h){
        return find(new PlanarYUVLuminanceSource(y,w,h,0,0,w,h,false));
    }
}
