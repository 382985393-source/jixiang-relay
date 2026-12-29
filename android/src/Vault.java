package org.jixiang.relay;

import android.content.Context;
import android.content.SharedPreferences;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import java.nio.charset.StandardCharsets;
import java.security.KeyStore;
import java.util.Base64;
import java.util.UUID;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import org.json.JSONObject;

/** The only persistent copy of a session. The desktop is still authoritative. */
final class Vault {
    private static final String KEY="relay.session.v1", PROVIDER="AndroidKeyStore";
    private static SharedPreferences prefs(Context c){return c.getSharedPreferences("session",Context.MODE_PRIVATE);}
    static String id(Context c){return prefs(c).getString("id","");}
    static boolean enabled(Context c){return prefs(c).getBoolean("alerts",false);}
    static long now(){return System.currentTimeMillis()/1000;}
    static boolean current(Context c,String id){return !id.isEmpty()&&id.equals(id(c));}
    private static KeyStore store() throws Exception{
        KeyStore s=KeyStore.getInstance(PROVIDER);s.load(null);return s;
    }
    private static SecretKey key(boolean create) throws Exception{
        if(!create)return (SecretKey)store().getKey(KEY,null);
        KeyGenerator g=KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES,PROVIDER);
        g.init(new KeyGenParameterSpec.Builder(KEY,KeyProperties.PURPOSE_ENCRYPT|KeyProperties.PURPOSE_DECRYPT)
            .setBlockModes(KeyProperties.BLOCK_MODE_GCM).setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
            .setKeySize(256).build());
        return g.generateKey();
    }
    static synchronized String save(Context c,String id,JSONObject snapshot,long until) throws Client.Failure {
        if(until<=now() || (!id.isEmpty()&&!current(c,id)))throw new Client.Failure("expired");
        boolean first=id.isEmpty();
        if(first){
            if(!id(c).isEmpty())throw new Client.Failure("vault");
            id=UUID.randomUUID().toString();
        }
        try{
            Cipher cipher=Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(Cipher.ENCRYPT_MODE,key(first));
            cipher.updateAAD(id.getBytes(StandardCharsets.UTF_8));
            byte[] sealed=cipher.doFinal(Client.obj("until",until,"link",snapshot).toString().getBytes(StandardCharsets.UTF_8));
            if(!prefs(c).edit().putString("id",id).putString("iv",Base64.getEncoder().encodeToString(cipher.getIV()))
                    .putString("sealed",Base64.getEncoder().encodeToString(sealed)).commit())throw new Exception();
            return id;
        }catch(Exception e){if(first)erase(c,id);throw new Client.Failure("vault");}
    }
    static synchronized JSONObject load(Context c,String id) throws Client.Failure {
        if(!current(c,id))throw new Client.Failure("expired");
        try{
            SharedPreferences p=prefs(c);
            Cipher cipher=Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(Cipher.DECRYPT_MODE,key(false),new GCMParameterSpec(128,Base64.getDecoder().decode(p.getString("iv",""))));
            cipher.updateAAD(id.getBytes(StandardCharsets.UTF_8));
            JSONObject data=new JSONObject(new String(cipher.doFinal(Base64.getDecoder().decode(p.getString("sealed",""))),StandardCharsets.UTF_8));
            if(data.optLong("until")<=now())throw new Client.Failure("expired");
            return data;
        }catch(Client.Failure f){throw f;}
        catch(Exception e){throw new Client.Failure("vault");}
    }
    static synchronized void erase(Context c,String id){
        if(!current(c,id))return;
        AlertJob.disable(c);
        prefs(c).edit().clear().commit();
        try{store().deleteEntry(KEY);}catch(Exception ignored){}
    }
    static void setAlerts(Context c,boolean active,String last){
        prefs(c).edit().putBoolean("alerts",active).putString("last",last).apply();
    }
    static String last(Context c){return prefs(c).getString("last","");}
}
