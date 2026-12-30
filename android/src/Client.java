package org.jixiang.relay;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.Proxy;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.security.KeyStore;
import java.security.cert.CertificateFactory;
import java.security.cert.X509Certificate;
import java.util.Base64;
import java.util.UUID;
import javax.net.ssl.HttpsURLConnection;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLSocketFactory;
import javax.net.ssl.TrustManagerFactory;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

/** One in-memory connection to the endpoint and the certificate on the same QR. */
public final class Client {
    public static final class Failure extends Exception {
        public final String reason;
        Failure(String code) { super(code); reason=code; }
    }
    final String address;
    private final SSLSocketFactory tls;
    private String proof, cookie;
    private JSONObject pending;
    private final String resumePacket;
    interface Checkpoint { void save() throws Failure; }
    volatile Checkpoint checkpoint;
    private void persist() throws Failure { if(checkpoint!=null)checkpoint.save(); }

    synchronized boolean hasPending(){return pending!=null;}
    synchronized JSONObject snapshot(){
        return obj("packet",resumePacket,"cookie",cookie,"pending",pending,"english",english);
    }
    static Client restore(JSONObject data) throws Failure {
        Client link=new Client(data.optString("packet"),data.optBoolean("english"));
        String value=data.optString("cookie");
        if(!value.matches("__Host-relay=[a-zA-Z0-9_-]{43}"))throw new Failure("expired");
        link.cookie=value;
        link.proof=null;
        link.pending=data.optJSONObject("pending");
        return link;
    }
    volatile boolean english;

    public static JSONObject obj(Object... pairs) {
        JSONObject out=new JSONObject();
        try {
            for (int n=0;n<pairs.length;n+=2) out.put((String)pairs[n],pairs[n+1]);
            return out;
        } catch (JSONException e) { throw new IllegalArgumentException(); }
    }

    static boolean local(String host) {
        String[] pieces=host.split("\\.",-1);
        if(pieces.length!=4) return false;
        int[] v=new int[4];
        for(int i=0;i<4;i++){
            if(!pieces[i].matches("0|[1-9][0-9]{0,2}"))return false;
            v[i]=Integer.parseInt(pieces[i]);
            if(v[i]>255)return false;
        }
        return v[0]==10 || (v[0]==172&&v[1]>=16&&v[1]<=31) || (v[0]==192&&v[1]==168)
            || (v[0]==100&&v[1]>=64&&v[1]<128) || host.equals("127.0.0.1");
    }

    public Client(String packet,boolean en) throws Failure {
        english=en;
        try {
            if(packet==null||packet.length()>2500)throw new IllegalArgumentException();
            String[] f=packet.split("\\|",-1);
            if(f.length!=5||!"JXR1".equals(f[0])||!local(f[1])||!f[2].matches("[1-9][0-9]{3,4}")
                    ||!f[3].matches("[a-zA-Z0-9_-]{34}")) throw new IllegalArgumentException();
            int port=Integer.parseInt(f[2]);
            if(port<1024||port>65535)throw new IllegalArgumentException();
            address="https://"+f[1]+":"+port;
            byte[] der=Base64.getDecoder().decode(f[4]);
            X509Certificate cert=(X509Certificate)CertificateFactory.getInstance("X.509")
                .generateCertificate(new ByteArrayInputStream(der));
            cert.checkValidity();
            cert.verify(cert.getPublicKey());
            if(cert.getBasicConstraints()>=0 || !java.util.Arrays.equals(der,cert.getEncoded()))throw new IllegalArgumentException();
            boolean addressMatches=false;
            for(java.util.List<?> part:cert.getSubjectAlternativeNames()){
                if(Integer.valueOf(7).equals(part.get(0))&&f[1].equals(part.get(1)))addressMatches=true;
            }
            if(!addressMatches)throw new IllegalArgumentException();
            KeyStore trust=KeyStore.getInstance(KeyStore.getDefaultType());
            trust.load(null,null);
            trust.setCertificateEntry("desktop",cert);
            TrustManagerFactory factory=TrustManagerFactory.getInstance(TrustManagerFactory.getDefaultAlgorithm());
            factory.init(trust);
            SSLContext ctx=SSLContext.getInstance("TLS");
            ctx.init(null,factory.getTrustManagers(),null);
            tls=ctx.getSocketFactory();
            proof=f[3];
            resumePacket="JXR1|"+f[1]+"|"+f[2]+"|AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA|"+f[4];
        } catch(Exception e){throw new Failure("qr");}
    }
    public synchronized void connect() throws Failure {
        if(proof==null)throw new Failure("expired");
        String key=proof;
        proof=null;
        call(obj("op","login","code",key));
        if(cookie==null)throw new Failure("denied");
    }
    public synchronized JSONObject call(JSONObject body) throws Failure {
        HttpsURLConnection c=null;
        try{
            boolean login="login".equals(body.optString("op"));
            if(!login && cookie==null)throw new Failure("denied");
            body.put("client","0.9.0");body.put("lang",english?"en":"zh");
            byte[] bytes=body.toString().getBytes(StandardCharsets.UTF_8);
            if(bytes.length>24000)throw new Failure("size");
            c=(HttpsURLConnection)new URL(address+"/api").openConnection(Proxy.NO_PROXY);
            c.setSSLSocketFactory(tls);
            c.setInstanceFollowRedirects(false);
            c.setConnectTimeout(6500); c.setReadTimeout(12000);
            c.setRequestMethod("POST"); c.setDoOutput(true); c.setUseCaches(false);
            c.setRequestProperty("Content-Type","application/json");
            c.setRequestProperty("X-Relay-Origin",address);
            c.setRequestProperty("X-Relay","1");
            if(cookie!=null)c.setRequestProperty("Cookie",cookie);
            c.setFixedLengthStreamingMode(bytes.length);
            try(OutputStream out=c.getOutputStream()){out.write(bytes);}
            int status=c.getResponseCode();
            if(status!=200&&status!=400&&status!=403)throw new Failure("network");
            ByteArrayOutputStream buf=new ByteArrayOutputStream();
            try(InputStream in=status==200?c.getInputStream():c.getErrorStream()){
                byte[] block=new byte[8192]; int count;
                while((count=in.read(block))!=-1){
                    if(buf.size()+count>4*1024*1024)throw new Failure("size");
                    buf.write(block,0,count);
                }
            }
            JSONObject result=new JSONObject(new String(buf.toByteArray(),StandardCharsets.UTF_8));
            if(status!=200)throw new Failure(result.optString("error","input"));
            if(login){
                String set=c.getHeaderField("Set-Cookie");
                if(set==null||!set.contains("Secure")||!set.contains("HttpOnly"))throw new Failure("denied");
                String value=set.split(";",2)[0];
                if(!value.matches("__Host-relay=[a-zA-Z0-9_-]{43}"))throw new Failure("denied");
                cookie=value;
            }
            if("logout".equals(body.optString("op"))){cookie=null;pending=null;}
            return result;
        }catch(Failure e){throw e;}
        catch(javax.net.ssl.SSLException e){throw new Failure("trust");}
        catch(Exception e){throw new Failure("network");}
        finally{if(c!=null)c.disconnect();}
    }
    public JSONObject state(String file,String task,String tag) throws Failure{
        return call(obj("op","state","file",file,"task",task,"tag",tag));
    }
    public synchronized String submit(JSONObject body) throws Failure{
        if(pending!=null)throw new Failure("pending");
        String ref=UUID.randomUUID().toString().replace("-","");
        String file=body.optString("file");
        JSONObject permit=call(obj("op","prepare","file",file,"request",ref));
        String reservation=permit.optString("reservation");
        if(reservation.isEmpty())throw new Failure("upgrade");
        pending=obj("op","receipt","request",ref,"file",file);
        try{
            body.put("op","submit");body.put("request",ref);body.put("reservation",reservation);
            persist(); // Record the lookup key before sending. Never persist the prompt.
            JSONObject ack=call(body);
            String id=ack.optString("id");
            if(id.isEmpty())throw new Failure("network");
            if(checkpoint==null)pending=null;
            return id;
        }catch(JSONException e){pending=null;throw new Failure("input");}
        catch(Failure e){
            if(!"network".equals(e.reason)&&!"trust".equals(e.reason)){
                pending=null;
                if(!"vault".equals(e.reason))persist();
            }
            throw e;
        }
    }
    public synchronized JSONObject receipt() throws Failure{
        if(pending==null)return null;
        JSONObject request=pending;
        JSONObject result=call(request);
        if(result.optString("id").isEmpty()){
            try{Thread.sleep(350);}catch(InterruptedException e){Thread.currentThread().interrupt();throw new Failure("network");}
            result=call(request);
        }
        if(result.optString("id").isEmpty()){
            result=call(obj("op","settle","request",request.optString("request"),"file",request.optString("file")));
        }
        return obj("id",result.optString("id"),"file",request.optString("file"));
    }
    synchronized void acknowledge() throws Failure {
        pending=null;
        persist();
    }
    public JSONObject versions(String file, JSONArray selected) throws Failure{
        JSONObject all=call(obj("op","versions","file",file)).optJSONObject("versions");
        if(all==null)throw new Failure("file");
        JSONObject versions=new JSONObject();
        try{
            for(int i=0;i<selected.length();i++){
                String k=selected.getString(i);
                if(all.optString(k,"").isEmpty())throw new Failure("file");
                versions.put(k,all.getString(k));
            }
        }catch(JSONException e){throw new Failure("file");}
        return versions;
    }
}
