'use strict'
// All URLs and permissions are selected by the desktop owner.
const tr=(zh,en)=>english?en:zh
let stopped=false,loggingIn=false,initializing=false
let failures=0,pollTimer=0,nextTry=0,ticketId='',transport='local',probeSeq=0,creating=false
let pairView=null
let lastDelivery='',loadedChannel='',alertsAtStart=false,openingAlerts=false,notificationMarker=''
const linkActions=['interfaces','transport','diagnose','alerts','openResult','markRead','localOn','localOff','pushOn','pushOff','retry']
function linkError(code){
  return ({
    snapshot:tr('无法读取指定会话。请核对编号及本机程序是否支持。','Cannot read this thread. Check its ID and local program support.'),
    handled:tr('该提案已处理，请查看最新结果。','This proposal has already been handled. Check the latest result.'),
    conflict:tr('无法单独替换这处改动。请检查内容或重新提出修改。','Cannot isolate this edit. Check the text or request a fresh proposal.'),
    orphan:tr('便笺已在磁盘上，可重新登记。','The note is on disk. Register it again.'),
    cleanup:tr('写入未完成。请检查原件目录中的 .relay- 临时文件。','Save incomplete. Check the original folder for a .relay- temporary file.'),
    stored_apply:tr('原件已写入。请在电脑仅重存记录，勿重复写入。','Files saved. Retry saving the record on desktop only.'),
    stored_undo:tr('原件已还原。请在电脑仅重存记录，勿重复撤销。','Files restored. Retry saving the record on desktop only.'),
    stored_partial:tr('部分文件需核对。请先在电脑重存记录。','Partial save. Retry saving the record on desktop before reviewing files.'),
    upgrade:tr('请刷新网页或将两端更新到同一版本。','Reload the page or update both devices to the same version.'),
    storage:tr('结果未保存。请在电脑释放空间后重存，勿重复提交。','Result not saved. Free space and retry saving on the computer.'),
    check_first:tr('请先在电脑核对未完成的任务。','Check unresolved tasks on the computer first.'),
    no_format:tr('无法保证格式整理后含义不变，请改用检查文件。','Formatting skipped to protect content. Choose Inspect instead.'),
    direct:tr('直连启动失败，请重新选择私网或检查本机权限。','Direct connection unavailable. Check the network and permissions.'),
    no_interface:tr('没有可用的私网地址，请确认连接后重试。','No private address available. Check your network and try again.'),
    push_host:tr('此浏览器的推送服务暂不支持。可使用应用内提醒。','Push is unavailable for this browser. Use in-app alerts.'),
    push:tr('推送未启用，请检查浏览器权限或重新配对。','Push unavailable. Check permissions or pair again.'),
    busy_push:tr('操作频繁，稍后再试。','Please wait before trying again.'),
    permission:tr('请先在浏览器中允许通知。','Allow notifications in browser settings first.')
  })[code]
}

async function boundedFetch(url, options){
  const ctl=new AbortController(), timer=setTimeout(()=>ctl.abort(),12000)
  try{
    const r=await fetch(url,{...options, signal:ctl.signal})
    const data=await r.json()
    return {ok:r.ok,json:async()=>data}
  }finally{clearTimeout(timer)}
}
function planPoll(delay){
  clearTimeout(pollTimer)
  if(stopped)return
  nextTry=Date.now()+delay
  pollTimer=setTimeout(()=>{
    if(refreshing||initializing||loggingIn)return planPoll(900)
    if(S)refresh()
    else if(!online)init()
  },delay)
}
function connectionUp(){
  failures=0;nextTry=0
  $('retryStart').hidden=true;$('reconnect').hidden=true
  planPoll(document.hidden?15000:1600)
  if(toVerify)queueMicrotask(checkReceipt)
}
function resetLink(){
  clearTimeout(pollTimer);failures=0;online=true;nextTry=0;loadedChannel='';alertsAtStart=false;notificationMarker=''
  $('retryStart').hidden=true;$('reconnect').hidden=true
  document.title=tr('即象随行 · Jixiang Relay','Jixiang Relay')
  try{sessionStorage.removeItem('place')}catch{}
}
function connectionDown(e='network'){
  if(stopped)return
  online=false
  const delay=Math.min(30000,1000*(2**Math.min(failures++,5))+Math.floor(Math.random()*300))
  planPoll(delay)
  if(S){
    if(!desk){
      document.body.classList.add('disconnected')
      if(ui==='draftVoice')saveVoice()
      closeDialog()
    }
    renderControls()
    $('reconnect').hidden=false
    $('reconnect').innerHTML=`<b class="dot bad"></b><span>${tr('连接中断','Disconnected')} · <span id="countdown"></span></span>${button('retry',tr('立即重连','Retry now'),'','light')}`
    countdown()
  }else{
    $('boot').textContent=msg(e)
    $('retryStart').textContent=tr('立即重连','Retry now')
    $('retryStart').hidden=false
  }
}
function countdown(){
  if($('countdown'))$('countdown').textContent=tr('重试倒计时 ','Retry in ')+Math.max(0,Math.ceil((nextTry-Date.now())/1000))+' s'
  if(ui==='ticket'&&$('ttl')){
    const remaining=Math.max(0,Math.ceil((deadline-Date.now())/1000))
    $('ttl').textContent=remaining
    if(!remaining)ticketClosed(false)
  }
}
function wake(){
  if(stopped||loggingIn||initializing)return
  clearTimeout(pollTimer)
  if(S)refresh(true)
  else init()
}
function startLink(){
  alertsAtStart=new URL(location.href).searchParams.has('alerts')
  notificationMarker='list'
  if(alertsAtStart)history.replaceState(null,'',homeRoute)
  $('retryStart').addEventListener('click',wake)
  window.addEventListener('online',wake)
  window.addEventListener('offline',()=>{if(S){++seq;refreshing=false;connectionDown()}})
  document.addEventListener('visibilitychange',()=>{if(!document.hidden&&(S||!online))wake()})
  window.addEventListener('pageshow',e=>{if(e.persisted)wake()})
  navigator.serviceWorker?.addEventListener('message',e=>{
    if(e.data==='alerts'||e.data?.action==='alerts'){notificationMarker=e.data?.marker||'list';alertsAtStart=true;wake()}
  })
  setInterval(countdown,500)
}

function transportFields(){
  ++probeSeq
  transport=S.url?'private':'local'
  const tabs=[['android',tr('安卓直连','Android')],['private',tr('私网扫码','Private HTTPS')],['ssh',tr('SSH 转发','SSH tunnel')],['local',tr('本机试用','Local trial')]]
  return `<div class="routes">${tabs.map(([k,name])=>button('transport',name,'',transport===k?'picked':'',k)).join('')}</div>
    <div id="routeOptions">${routeOptions()}</div><hr>`
}
function routeOptions(){
  if(transport==='android')return `<div class="discover"><b>${tr('选择可信网络','Trusted network')}</b>${button('interfaces',tr('刷新','Refresh'),'','light')}</div>
    <select id="adapter" aria-label="${tr('私网地址','Private address')}"></select>
    <p class="note" id="directNote" role="status">${tr('正在读取本机地址…','Checking this computer…')}</p>`
  if(transport==='local')return `<p class="note">${tr('仅在这台电脑上试用。手机请选择安卓直连、私网扫码或 SSH 转发。','Try both views on this computer. For a phone, choose Android, Private HTTPS or SSH tunnel.')}</p>`
  if(transport==='ssh')return `<p class="note">${tr('在手机 SSH 客户端开启本地端口转发，两端端口相同。扫码仅在转发已连接时可用。','Set up local forwarding in the phone SSH client with matching ports. Scan after the tunnel connects.')}</p><code>127.0.0.1:${S.guest} → 127.0.0.1:${S.guest}</code>
    <label class="option"><input id="tunnelReady" type="checkbox"><span>${tr('已连接 SSH 转发','My SSH tunnel is connected')}</span></label>`
  return `<div class="discover"><label for="url">${tr('私网 HTTPS 地址','Private HTTPS address')}</label>${button('diagnose',tr('识别私网','Detect'),'','light')}</div>
    <input id="url" type="url" placeholder="https://" value="${esc(S.url)}" autocomplete="off" spellcheck="false">
    <p class="note" id="diagnosis" role="status">${tr('仅使用自己管理的私网。只转发手机端，保留原域名。','Use your private network. Forward only the phone port and keep the original host.')}</p>
    <details><summary>${tr('如何配置转发','Set up forwarding')}</summary><p class="note">${tr('在同一个 Tailscale 私网中，可在电脑临时运行以下命令。用完按 Ctrl+C 停止。请勿转发管理端。','On a shared private Tailscale network, run this on the computer. Press Ctrl+C to stop. Never forward the desktop port.')}</p><code>tailscale serve ${S.guest}</code></details>`
}
async function findAddresses(){
  const element=$('adapter'),hint=$('directNote')
  if(!element)return
  const i=++probeSeq
  const start=$('panel').querySelector('[data-do=issue]')
  start.disabled=true
  element.replaceChildren()
  try{
    const r=await api('interfaces')
    if(i!==probeSeq||!element.isConnected)return
    for(const item of r.items){
      const opt=document.createElement('option')
      opt.value=item.ip
      opt.textContent=(item.kind==='lan'?tr('局域网','Local network'):tr('已连接的私网','Private network'))+' · '+item.ip
      element.append(opt)
    }
    if(!r.items.length){element.hidden=true;hint.textContent=msg('no_interface');return}
    element.hidden=false
    const access=r.items.some(item=>item.kind==='private')
      ?tr('外出时选已连接的私网。两端需在同一网络。','Away from home, select the private network shared by both devices.')
      :tr('当前仅限同一局域网。外出连接请等两端私网上线后点「刷新」。','LAN only. For remote access, connect both devices to the private network and select Refresh.')
    hint.textContent=access+tr('仅临时开放手机端，配对码和设备授权都失效后自动关闭。',' Only the phone port opens. It closes when there is no active code or Android session.')
    start.disabled=false
  }catch{if(element.isConnected)hint.textContent=msg('no_interface')}
}
async function diagnose(){
  const n=++probeSeq,info=$('diagnosis'),url=$('url')
  if(!info)return
  const before=url.value
  const btn=$('routeOptions').querySelector('[data-do=diagnose]')
  btn.disabled=true;info.textContent=tr('正在读取本机转发配置…','Reading local forwarding settings…')
  try{
    const r=await api('diagnose')
    if(n!==probeSeq||!info.isConnected)return
    const copy={
      ready:tr('已找到手机端转发。请让手机接入同一私网后扫码。','Phone forwarding found. Join the same private network on your phone before scanning.'),
      public:tr('检测到公网转发。请先关闭公网访问，再生成二维码。','Public forwarding detected. Disable public access before pairing.'),
      stopped:tr('Tailscale 未连接。请先接入私网，或填写其他私网地址。','Tailscale is offline. Connect it or enter another private address.'),
      offline:tr('私网尚未上线，请稍后再识别。','Still joining the private network. Check again shortly.'),
      certificate:tr('没有可用的 HTTPS 证书域名。请确认私网已启用 Serve 和 HTTPS，或使用 SSH。','No HTTPS certificate domain available. Check Serve and HTTPS settings or use SSH.'),
      forward:tr('未找到匹配的手机端转发，请核对端口。','No matching phone route. Check the forwarding port.'),
      missing:tr('未安装 Tailscale。可填写已有私网地址或使用 SSH。','Tailscale not found. Enter a private address or use SSH.'),
      manual:tr('无法读取配置，请手动核对私网地址。','Could not read settings. Verify your private address manually.')
    }
    info.textContent=copy[r.status]||copy.manual
    info.classList.toggle('caution',r.status!=='ready')
    if(r.status==='ready'&&before===url.value)url.value=r.url
    const issue=$('panel').querySelector('[data-do=issue]')
    if(issue)issue.disabled=r.status==='public'
  }catch{if(info.isConnected)info.textContent=tr('检查失败，请重试。','Check failed. Try again.')}
  finally{btn.disabled=false}
}
function pushGrant(){
  return `<label class="option"><input type="checkbox" id="pushGrant"><span>${tr('允许手机订阅后台通知','Allow background push on this phone')}<small>${tr('手机仍需同意。电脑会联系浏览器推送服务，仅发空消息。','Requires phone approval. This computer contacts the browser push service with empty messages only.')}</small></span></label>`
}
async function createTicket(){
  if(creating||!desk)return
  const native=transport==='android'
  if(native&&!$('adapter')?.value)return notice(msg('no_interface'))
  const url=transport==='private'?$('url').value.trim():''
  if(transport==='private'&&!url)return notice(msg('origin'))
  if(transport==='ssh'&&!$('tunnelReady').checked)return notice(tr('请先确认 SSH 转发已连接。','Confirm the tunnel first.'))
  const view=pairView
  if(!matchesView()||ui!=='devices'||!view||file!==view.file||S.selectionStamp!==view.stamp)throw 'changed'
  const keys=view.ids.length>1?checkedFiles():[view.file]
  if(!keys.includes(view.file)||keys.some(k=>!view.ids.includes(k)))throw 'changed'
  const args={file:view.file,files:keys,selectionStamp:view.stamp,url,ssh:transport==='ssh',
    write:$('writeGrant').checked,ai:$('aiGrant').checked,push:!native&&$('pushGrant').checked}
  args.remember=native&&$('rememberGrant').checked
  if(native)args.address=$('adapter').value
  creating=true
  try{
    const r=await api(native?'direct':'pair',args)
    if(ui!=='devices'||!S||pairView!==view)return
    ticketId=r.ticket;deadline=Date.now()+120000
    if(native){
      dialog(tr('安卓扫码连接','Pair Android'),`<div class="center"><img class="qr nativeQR" src="${r.qr}" alt="${tr('安卓一次性配对码','Android pairing QR')}">
      <p>${tr('用即象随行 App 扫码','Scan in Jixiang Relay')}</p>
      <p class="note">${tr('一次有效，剩余 ','Single use · ')}<span id="ttl">120</span> ${tr('秒','s left')}</p></div>
      <div class="actions">${button('revoke',tr('作废配对码','Revoke code'),'','light','pending')}</div>`,'ticket')
      await refresh(true);return
    }
    const address=r.url||'http://127.0.0.1:'+S.guest
    const phone=esc(address+homeRoute)
    dialog(tr('配对码','Pairing code'),`<div class="center">${r.qr?`<img src="${r.qr}" class="qr" alt="${tr('一次性配对二维码','Single-use pairing QR')}"><p class="note">${args.ssh?tr('通过手机 SSH 转发扫码','Scan through the phone SSH tunnel'):tr('请在同一私网用手机扫码','Scan from the same private network')}<br>${phone}</p>`:`<p class="note">${tr('仅限在这台电脑上输入','Enter the code on this computer only')}</p>`}
      <div class="pairCode">${r.code.slice(0,4)} ${r.code.slice(4)}</div>
      <p class="note">${tr('一次有效，剩余','Single use · ')}<span id="ttl">120</span> ${tr('秒','s left')}</p>
      ${r.qr?'':`<a class="link" href="${phone}" target="_blank" rel="noopener noreferrer">${tr('打开本机手机端','Open local phone view')} ${ic('expand')}</a>`}</div>
      <div class="actions">${button('revoke',tr('作废配对码','Revoke code'),'','light','pending')}</div>`,'ticket')
    await refresh(true)
  }finally{creating=false}
}
function ticketClosed(result){
  ticketId='';deadline=0
  if(result==='paired'){closeDialog();notice(tr('手机已连接','Phone connected'));return}
  if(result==='replaced'||result==='revoked'){closeDialog();notice(result==='replaced'?tr('配对码已被新码替换','Replaced by a newer code'):tr('配对码已作废','Code revoked'));return}
  dialog(tr('配对码已失效','Pairing code expired'),`<p class="note">${tr('请重新核对文件和权限。','Review files and permissions before pairing again.')}</p><div class="actions">${button('pair',tr('重新配对','Pair again'),'phone','solid')}</div>`)
}

function readIds(){return new Set(S.alerts.filter(a=>a.read).map(a=>a.id))}
function stored(key){try{return localStorage.getItem(key)||''}catch{return ''}}
function remember(key,value){try{localStorage.setItem(key,value)}catch{}}
function localEnabled(){return S&&stored('relay-local-'+S.channel)==='1'&&window.Notification?.permission==='granted'}
function canNotify(){
  return !!(isSecureContext&&window.Notification?.requestPermission&&navigator.serviceWorker)
}
async function registration(){
  if(!canNotify())throw 'permission'
  if(Notification.permission!=='granted'&&await Notification.requestPermission()!=='granted')throw 'permission'
  await navigator.serviceWorker.register('/sw.js?lang='+(english?'en':'zh'),{scope:'/',updateViaCache:'none'})
  return await navigator.serviceWorker.ready
}
async function localAlert(marker){
  try{
    const worker=await registration()
    await worker.showNotification(tr('即象随行','Jixiang Relay'),{
      body:tr('任务有更新，打开查看。','Task update available. Open to review.'),
      tag:'relay-result',data:{marker,lang:english?'en':'zh'}
    })
  }catch{if(S)remember('relay-local-'+S.channel,'0')}
}
function syncAlerts(quiet=false){
  if(!S)return
  const list=S.alerts||[],newest=list[0]?.token||'',read=readIds()
  const unread=list.filter(a=>!read.has(a.id)).length
  const label=tr('任务通知','Task alerts')
  $('alerts').setAttribute('aria-label',label+(unread?' · '+unread:''))
  $('alerts').setAttribute('title',label)
  $('unread').hidden=!unread
  $('unread').textContent=unread>9?'9+':unread||''
  document.title=(unread?'('+unread+') ':'')+tr('即象随行 · Jixiang Relay','Jixiang Relay')
  const delivery='relay-latest-'+S.channel
  if(!quiet&&loadedChannel===S.channel&&newest&&newest!==lastDelivery&&stored(delivery)!==newest){
    remember(delivery,newest)
    if(!list[0].read&&document.hidden&&localEnabled()&&!['sending','accepted'].includes(S.signal))localAlert(newest)
  }
  loadedChannel=S.channel;lastDelivery=newest
  if(alertsAtStart){alertsAtStart=false;routeNotification(notificationMarker);notificationMarker=''}
  else if(ui==='alerts'&&!openingAlerts)alertsDialog()
}
function alertsDialog(){
  const list=S.alerts||[]
  const permission=localEnabled()
  const status={
    off:tr('未开启','Off'),sending:tr('正在发送','Sending'),
    accepted:tr('推送服务已接收','Accepted by push service'),
    expired:tr('订阅已失效，请重新开启','Subscription expired. Enable again.'),
    failed:tr('推送未送出，请重新开启','Push failed. Enable again.')
  }
  const enabled=['sending','accepted','failed'].includes(S.signal)
  let content=`<div class="notificationRow"><div><b>${tr('页面提醒','Page notifications')}</b><small>${canNotify()?
      tr('页面在后台运行时提醒','While the page runs in the background'):
      tr('可用应用内记录。iPhone 请添加到主屏幕后打开。','In-app history is available. On iPhone open from the Home Screen.')}</small></div>
    ${canNotify()?button(permission?'localOff':'localOn',permission?tr('关闭','Off'):tr('开启','Enable'),'','light'):''}</div>`
  if(!desk){
    const supported=canNotify()&&!!window.PushManager
    content+=`<div class="notificationRow"><div><b>${tr('后台推送','Background push')}</b>
      <small>${!S.push?tr('电脑配对时未授权','Not granted at pairing'):!supported?tr('当前浏览器不支持','Browser unavailable'):
          (status[S.signal]||status.off)}</small></div>
      ${S.push&&(supported||enabled)?button(enabled?'pushOff':'pushOn',enabled?tr('取消订阅','Unsubscribe'):tr('订阅','Subscribe'),'','light'):''}</div>`
    if(S.push&&supported)content+=`<p class="note pushNote">${tr('订阅会联系浏览器推送服务，先发送一次空消息测试。关闭页面也可接收，配对到期即停。','Contact the browser push service and send an empty test. Alerts can arrive with the page closed until pairing expires.')}</p>`
  }
  const body='<div class="line"><strong class="grow">'+tr('全部文件','All files')+'</strong>'+
    (list.length?button('markRead',tr('全部已读','Mark all read'),'',''):'')+'</div>'+activityBlock()+
    '<details class="notify"><summary>'+tr('提醒设置','Notification settings')+'</summary>'+content+'</details>'
  const pos=ui==='alerts'?$('modal').scrollTop:0
  const expanded=ui==='alerts'&&$('panel').querySelector('.notify')?.open
  dialog(tr('任务中心','Tasks'),body,'alerts')
  if(expanded)$('panel').querySelector('.notify').open=true
  $('modal').scrollTop=pos
}
async function enablePush(){
  const channel=S.channel
  const reg=await registration()
  if(!S||channel!==S.channel||!S.push)throw 'denied'
  const {key}=await api('pushKey')
  const raw=Uint8Array.from(atob(key.replace(/-/g,'+').replace(/_/g,'/')),c=>c.charCodeAt(0))
  let sub=await reg.pushManager.getSubscription()
  if(sub){
    const current=new Uint8Array(sub.options.applicationServerKey||[])
    if(current.length!==raw.length||current.some((v,i)=>v!==raw[i])){
      await sub.unsubscribe()
      sub=null
    }
  }
  if(!sub)sub=await reg.pushManager.subscribe({userVisibleOnly:true,applicationServerKey:raw})
  try{
    if(!S||S.channel!==channel)throw 'denied'
    await api('subscribe',{endpoint:sub.endpoint})
  }catch(e){if(e!=='network')await sub.unsubscribe().catch(()=>{});throw e}
}
async function linkAction(a,v){
  if(a==='retry')return wake()
  if(a==='transport'){
    if(!['android','local','private','ssh'].includes(v))return
    transport=v;++probeSeq
    for(const b of document.querySelectorAll('.routes button'))b.classList.toggle('picked',b.dataset.v===v)
    $('routeOptions').innerHTML=routeOptions()
    $('panel').querySelector('[data-do=issue]').disabled=false
    $('panel').querySelector('.inlineError')?.remove()
    $('pushGrant').closest('label').hidden=v==='android'
    $('rememberRow').hidden=v!=='android'
    const start=$('panel').querySelector('[data-do=issue]')
    start.textContent=v==='android'?tr('开启直连并生成码','Start & show QR'):tr('生成配对码','Get pairing code')
    if(v==='android')return findAddresses()
    return
  }
  if(a==='interfaces')return findAddresses()
  if(a==='diagnose')return diagnose()
  if(a==='alerts')return alertsDialog()
  if(a==='markRead'){
    await readActivity()
    return syncAlerts(true)
  }
  if(a==='openResult')return openActivity(v)
  if(openingAlerts)return
  openingAlerts=true
  const channel=S.channel
  try{
    if(a==='localOff')remember('relay-local-'+channel,'0')
    if(a==='localOn'){
      await registration()
      if(S?.channel===channel)remember('relay-local-'+channel,'1')
    }
    if(a==='pushOn')await enablePush()
    if(a==='pushOff'){
      await api('unsubscribe')
      const registration=await navigator.serviceWorker?.getRegistration()
      const sub=await registration?.pushManager?.getSubscription()
      if(sub)await sub.unsubscribe().catch(()=>{})
    }
  }catch(e){
    throw typeof e==='string'?e:e?.name==='NotAllowedError'?'permission':'push'
  }finally{openingAlerts=false}
  if(S?.channel===channel)await refresh(true)
}
