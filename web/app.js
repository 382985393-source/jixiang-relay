'use strict'
const $ = id => document.getElementById(id)
const english=document.documentElement.lang==='en'
const homeRoute=english?'/en/':'/'
const esc = x => String(x ?? '').replace(/[&<>"']/g, c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
const icons = {
  plus:'M12 5v14M5 12h14',x:'M6 6l12 12M6 18 18 6',up:'M12 20V4m-7 7 7-7 7 7',
  menu:'M3 6h18M3 12h14M3 18h18',chev:'m6 9 6 6 6-6',search:'M17 17l5 5M18 10a8 8 0 1 0-16 0 8 8 0 0 0 16 0Z',
  folder:'M2 8V5q0-2 2-2h5l3 3h8q2 0 2 2v10q0 2-2 2H4q-2 0-2-2zm0 1h20',
  file:'M5 3q0-1 1-1h8l5 5v14q0 1-1 1H6q-1 0-1-1zM14 2v6h5M8 12h8M8 16h6',
  down:'M12 3v12m-5-5 5 5 5-5M3 15v5h18v-5',expand:'M9 4H4v5m11-5h5v5M4 15v5h5m6 0h5v-5',
  phone:'M7 2h10q2 0 2 2v16q0 2-2 2H7q-2 0-2-2V4q0-2 2-2zm4 17h2M10 5h4',
  monitor:'M4 3h16q2 0 2 2v10q0 2-2 2H4q-2 0-2-2V5q0-2 2-2zM12 17v4m-5 0h10',
  local:'M4 4h16q2 0 2 2v12q0 2-2 2H4q-2 0-2-2V6q0-2 2-2zM6 9l3 3-3 3m6 0h5',
  bot:'M5 7h14q2 0 2 2v9q0 2-2 2H5q-2 0-2-2V9q0-2 2-2zM12 3v4M10 3h4M8 12v3m8-3v3',
  ask:'M4 4h16q2 0 2 2v10q0 2-2 2H9l-6 4V6q0-2 1-2zm4 6h8m-8 4h5',
  inspect:'M13 21H5q-1 0-1-1V4q0-2 2-2h11q1 0 1 1v5M8 7h6m-6 4h2m10 4a4 4 0 1 1-8 0 4 4 0 1 1 8 0zm-1 3 3 3',
  format:'m4 19 12-12 3 3L7 22l-3-3zm9-9 3 3M6 2v6M3 5h6m10 9v5m-2.5-2.5h5M19 2v3m-1.5-1.5h3',
  replace:'M3 7h17m-5-5 5 5-5 5m6 5H4m5-5-5 5 5 5',
  append:'M4 5h15M4 11h9m-9 6h6m7-4v8m-4-4h8',edit:'M3 21l5-1L21 7l-4-4L4 16l-1 5zm11-15 4 4',
  clock:'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0zM12 6v6l4 2',
  more:'M5 12h.1m6.9 0h.1m6.9 0h.1',check:'m4 13 5 5L20 6',logout:'M9 4H4v16h5m0-8h12m-5-5 5 5-5 5',
  copy:'M9 8h12v13H9zM5 15H3V3h12v2',history:'M3 4v6h6M3 10a9 9 0 1 1 2 8m7-11v6l3 2',
  shield:'M12 2l9 4v5q0 7-9 11-9-4-9-11V6zM8 12l3 3 5-6'
}
const ic = key=>`<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="${key==='more'?4:1.7}" stroke-linejoin="round" stroke-linecap="round"><path d="${icons[key]||icons.bot}"/></svg>`
document.querySelectorAll('[data-i]').forEach(n=>n.innerHTML=ic(n.dataset.i))
const labels={local:'本机工具',codex:'Codex',claude:'Claude Code',dsh:'DeepSeek Harness',append:'追加内容',replace:'查找替换',format:'整理格式',inspect:'检查文件',edit:'改文件',ask:'对话'}
const states={...extraStates(),partial:'需核对',running:'执行中',failed:'失败',cancelled:'已停止',interrupted:'已中断',done:'已完成',review:'待确认',rejected:'已放弃',applied:'已写入',undone:'已撤销'}
const errors={
  selection:'请选择 2 至 6 个不同文件。',group_size:'所选内容过多，请减少文件或改动。',verify:'正在核对上次提交，请稍等。',
  partial:'部分文件已在其他位置变更，请逐个核对原件。',
  file:'文件不可用，请在电脑上检查原文件。',encoding:'请使用 UTF-8 文本文件。',input:'内容或格式有误，请检查后重试。',
  sensitive:'检测到可能含凭据、路径或诊断信息的内容，已拦截。',size:'内容过大。文件最多 32 KB、1600 行，改动最多 150 块。',
  reply:'助手没有返回可用的结果。可以缩小任务范围后重新提交。',missing:'未找到助手程序，请在电脑上安装后重启即象随行。',
  assistant:'助手调用未完成。请在电脑上核对登录、版本、网络和额度。',timeout:'助手响应超时，已停止等待。',
  path:'请选择本机普通文本文件。请避开隐藏目录、链接、程序目录和敏感配置。',write:'未能写入，请检查权限与文件占用。',
  invalid_json:'JSON 格式无效或有重复键，请检查内容。',invalid_python:'所选改动未通过 Python 语法检查，请调整选择或重新生成。',nomatch:'没有找到这段文字，请核对大小写和换行。',
  origin:'请输入完整的私网 HTTPS 域名，不带路径。',limit:'已达上限，请先清理不需要的任务或移除文件。',
  exists:'这个文件已经添加。',expired:'配对码已失效，请在电脑上重新生成。',wrong:'配对码不正确，请核对。',
  denied:'当前设备没有操作权限，或配对已失效。',changed:'文件或任务已经变化。请核对最新版本，再发起任务。',
  busy:'当前文件有任务执行中，稍后再试。',last:'至少保留一个工作文件。',disconnect:'请先断开已配对设备再更换地址。',
  network:'电脑连接中断，正在重连。',cancelled:'任务已停止。'
}
const msg = code=>errors[code]||linkError(code)||errors.input
let S, desk=true, task='', file='', tool='local', mode='append', filter='all'
let ui='', sending=false, online=true, pending, noticeTimer, refreshing=false, seq=0, loaded='', deadline=0, loginKey=location.hash.slice(1)
let showCode=false
if(loginKey) history.replaceState(null,'',homeRoute)
const date = t=> new Date(t*1000).toLocaleTimeString(english?'en-GB':'zh-CN',{hour:'2-digit',minute:'2-digit',hour12:false})
const button = (act,text,icon='',cls='',v='')=>`<button type="button" data-do="${act}" data-v="${esc(v)}" class="${cls}">${icon?ic(icon):''}${esc(text)}</button>`
const entry=(act,text,sub,icon,v='',active=false,disabled=false)=>`<button type="button" data-do="${act}" data-v="${esc(v)}" class="entry ${active?'active':''}" ${disabled?'disabled':''}>${ic(icon)}<span>${esc(text)}${sub?`<small>${esc(sub)}</small>`:''}</span>${active?ic('check'):''}</button>`
function notice(message){
  if($('modal').open){
    let n=$('panel').querySelector('.inlineError')
    if(!n){ n=document.createElement('p');n.className='inlineError';n.setAttribute('role','alert');$('panel').append(n) }
    n.textContent=message;n.scrollIntoView({block:'nearest'});return
  }
  clearTimeout(noticeTimer);$('notice').textContent=message;$('notice').hidden=false
  noticeTimer=setTimeout(()=>$('notice').hidden=true,3900)
}
function dialog(title,html,kind='',wide=false){
  ui=kind;$('modalTitle').textContent=title;$('panel').innerHTML=html;$('notice').hidden=true
  $('modal').classList.toggle('wide',wide)
  if(!$('modal').open)$('modal').showModal()
  $('modal').scrollTop=0
}
function closeDialog(){ui='';pending=undefined;$('modal').close();$('panel').replaceChildren()}
function confirmBox(title,body,yes,action,danger=false){
  const anchor=file,selected=task,channel=S.channel
  pending=async()=>{
    if(!matchesView()||anchor!==file||selected!==task||channel!==S.channel)throw 'changed'
    return action()
  }
  dialog(title,`<p>${esc(body)}</p><div class="actions">${button('close','取消')}${button('confirm',yes,'',danger?'light danger':'solid')}</div>`,'confirm')
}
async function api(op,data={}){
  let res
  try{
    res=await boundedFetch('/api',{method:'POST',headers:{'Content-Type':'application/json','X-Relay':'1'},body:JSON.stringify({op,...data,client:'0.9.0',lang:english?'en':'zh'})})
    const value=await res.json()
    if(!res.ok)throw value.error||'input'
    return value
  }catch(e){throw typeof e==='string'?e:'network'}
}
function gate(note=''){
  document.body.classList.remove('disconnected');drafts.clear();restoreKey='';resetLink();closeDialog();S=null;task=file='';loaded='';$('app').hidden=true;$('gate').hidden=false
  $('code').value='';$('boot').textContent=note;$('login').hidden=desk
  pending=undefined;deadline=0;zipRequest=null;markReceipt(null);$('choices').replaceChildren();$('assistants').replaceChildren()
  $('prompt').value=$('other').value='';$('thread').replaceChildren();$('preview').replaceChildren()
  clearCompanion();$('hubLinks').replaceChildren();$('foot').replaceChildren();$('meta').replaceChildren();$('connect').replaceChildren();$('count').textContent='';$('unread').hidden=true
  $('recent').replaceChildren();$('reviewBar').replaceChildren();$('filename').textContent='';$('search').value='';tool='local';mode='append'
}
async function refresh(force=false){
  if(refreshing&&!force)return
  const epoch=++seq
  refreshing=true
  try{
    const r=await api('state',{file,task,tag:force?'':S?.tag})
    if(epoch!==seq)return
    if(!r.same)syncActivity(r,S)
    lastSync=Math.floor(Date.now()/1000)
    const reconnect=!online
    online=true;connectionUp();document.body.classList.remove('disconnected')
    if(r.same){if(reconnect){renderControls();syncAlerts(true)}return}
    const prev=S,changed=prev?.file!==r.file
    const lostTarget=!!file&&file!==r.file
    const lostThread=!!task&&!r.details.length
    const lostSession=prev&&prev.channel!==r.channel
    const changedSet=prev&&prev.selectionStamp!==r.selectionStamp
    if(lostTarget||lostThread||lostSession){
      clearCompanion();closeDialog()
      if(lostSession)drafts.clear()
      else drafts.delete(draftKey())
      restoreKey='';resetDraft()
      notice(msg('changed'))
    }else if(changedSet&&$('modal').open&&!['ticket','queue','alerts'].includes(ui)){
      closeDialog();notice(msg('changed'))
    }
    S=r;desk=r.desk;file=r.file
    syncCompanion(prev)
    if(ui==='status')statusPanel()
    if(ui==='projects'&&JSON.stringify(prev?.projects)!==JSON.stringify(r.projects))projectDialog()
    if(['revision','preflight','batchPreview'].includes(ui)&&prev?.details.at(-1)?.status==='review'&&r.details.at(-1)?.status!=='review'){
      closeDialog();notice(msg('handled'))
    }
    for(const [key,d] of drafts)if(!r.files.some(x=>x.id===d.file))drafts.delete(key)
    if(task&&toVerify?.id===task&&toVerify.file===file){
      if(!S.details.length)notice('没有查到任务，请核对记录后决定是否重发。')
      markReceipt(null)
    }
    if(task && !S.details.length)task=''
    if(lostTarget||lostThread||lostSession)saveLocation()
    if(restoreKey&&restoreKey===draftKey()){
      const draft=drafts.get(restoreKey)
      if(draft){
        $('prompt').value=draft.prompt;$('other').value=draft.other
        mode=draft.mode;tool=draft.tool
      }
    }
    restoreKey=''
    if(task&&r.details.length&&prev?.details?.slice(-1)[0]?.id!==task&&!$('prompt').value){
      const last=r.details[r.details.length-1]
      tool=last.tool
      mode=tool==='local'?'append':last.mode
    }
    $('gate').hidden=true;$('app').hidden=false
    if(changed){showCode=false;filter='all';$('search').value=''}
    if(tool!=='local' && (!S.tools.includes(tool)||!S.ai)){tool='local';mode='append'}
    renderControls();renderList();renderThread()
    if(changed||prev?.version!==r.version||prev?.error!==r.error||prev?.files.find(f=>f.id===file)?.name!==nameOf())renderPreview()
    syncAlerts()
    if(ui==='ticket' && ticketId!==S.ticket) ticketClosed(S.tickets[ticketId])
    if(ui==='queue')showQueue()
    if(ui==='devices'&&JSON.stringify(prev?.devices)!==JSON.stringify(S.devices))deviceDialog()
  }catch(e){
    if(epoch!==seq)return
    if(e==='upgrade'){gate(msg(e));return}
    if(e==='denied'&&!desk){gate(S?'请重新配对':'');return}
    connectionDown(e)
  }finally{if(epoch===seq)refreshing=false}
}
const titleOf=t=>t.revised?t.prompt:t.mode==='replace'?`替换「${t.prompt}」`:(t.prompt||labels[t.mode])
function renderList(){
  const q=$('search').value.trim().toLowerCase()
  const list=(filter==='all'?S.tasks:S.inbox).filter(t=>(titleOf(t)+labels[t.tool]+(t.name||'')).toLowerCase().includes(q))
  const html=list.map(t=>entry('task',titleOf(t),`${states[t.status]} · ${t.count>1?t.count+' 文件':t.name||labels[t.tool]} · ${date(t.at)}`,t.mode,t.id,t.id===task)).join('')||
    `<div class="zero">${ic('history')}${q?'没有匹配的任务':filter==='all'?'暂无任务':'没有待确认的改动'}</div>`
  $('recent').innerHTML=html
  $('count').textContent=S.inbox.length||''
  for(const key of ['all','reviews'])$(key).classList.toggle('active',key===filter)
  if(ui==='history')$('mobileList').innerHTML=html
}
function renderControls(){
  const busy=willQueue([file])
  $('send').title=busy?trQueue():labels[mode]
  const names=S.ai?S.tools:[]
  const shortcuts=names.map(k=>button('tool',labels[k],'',`assistant ${k===tool?'chosen':''}`,k)).join('')
  $('assistants').innerHTML=names.length?'<small>本机助手</small>'+shortcuts:''
  $('hubLinks').innerHTML=workspaceLinks()
  renderCompanion()
  $('choices').innerHTML=shortcuts
  $('filename').textContent=nameOf()
  $('multi').disabled=!matchesView()||sending||!online||!!S.error||!!toVerify
  $('multi').hidden=!desk&&S.files.length<2
  if(toVerify)markReceipt(toVerify)
  const nav=document.querySelector('header .mobile')
  nav.classList.toggle('hasReviews',!!S.inbox.length)
  nav.setAttribute('aria-label','任务记录，待确认 '+S.inbox.length+' 项')
  $('connect').innerHTML=ic(desk?'phone':'monitor')+(desk?(S.devices.length?`已连接 ${S.devices.length}`:'连接手机'):'已配对')
  $('foot').innerHTML=`<button data-do="tools"><b class="dot ${online?'':'bad'}"></b><span>${online?(desk?'本机在线':'电脑在线'):'正在重连'}<small>${desk?'电脑端':'手机端'} · v0.9.0</small></span></button>${button('settings','','more','icon')}`
  $('foot').lastElementChild.setAttribute('aria-label','设置')
  $('stage').classList.toggle('fresh',!task)
  $('engine').innerHTML=ic(tool==='local'?'local':'bot')+labels[tool]+ic('chev')
  $('mode').innerHTML=labels[mode]+ic('chev')
  $('other').hidden=mode!=='replace'
  $('prompt').placeholder=({append:'写点什么，追加到文件末尾…',replace:'查找文字，区分大小写',ask:task?'继续追问或换个助手…':'向助手提问，可结合当前文件…',edit:'描述你想修改的内容…'})[mode]
  $('quick').innerHTML=tool==='local'?['inspect','format','replace'].map(x=>button('quick',labels[x],x,'',x)).join(''):
    ['解释这份文件','检查潜在问题','给出修改建议'].map(x=>button('preset',x,'','',''+x)).join('')
  $('safety').textContent=!online?'':S.error?msg(S.error):busy?queueHint():!S.write?'写入需要在电脑上确认。':''
  $('quick').querySelectorAll('button').forEach(b=>b.disabled=!matchesView()||!!toVerify||sending||!!S.error||!online)
  updateSend()
}
function updateSend(){
  const stale=!matchesView()
  $('prompt').disabled=$('other').disabled=stale
  $('send').disabled=stale||!S||sending||!online||!!toVerify||!!S.error||!$('prompt').value.trim()
}
const nameOf=()=>S.files.find(x=>x.id===file)?.name||''
function filePreview(){
  if(S.error)return `<p class="warn">${esc(msg(S.error))}</p>`
  const md=/\.md$/i.test(S.files.find(f=>f.id===file)?.original||nameOf())
  const lines=S.text.split(/\r?\n/)
  if(lines[lines.length-1]==='')lines.pop()
  const code=`<div class="code">${lines.map((l,i)=>`<div><b>${i+1}</b><span>${esc(l)}</span></div>`).join('')}</div>`
  const prose=md&&!showCode?`<div class="prose">${lines.map((l,i)=>{
    const image=embeddedPicture(i)
    if(image)return image
    const item=l.match(/^\s*[-*] \[([ xX])\] (.*)$/)
    if(item)return `<p class="todo"><b>${item[1]===' '?'□':'☑'}</b>${esc(item[2])}</p>`
    if(l.startsWith('# '))return `<h2>${esc(l.slice(2))}</h2>`
    if(/^#{2,6} /.test(l))return `<h3>${esc(l.replace(/^#+ /,''))}</h3>`
    return `<p>${esc(l)}</p>`
  }).join('')}</div>`:code
  return `<div class="fileline">${ic('file')}${esc(nameOf())}</div>${md?`<div class="previewHead">${button('pretty','阅读','',showCode?'':'active')}${button('raw','源码','',showCode?'active':'')}</div>`:''}${S.text?prose:'<p class="note">空文件</p>'}`
}
function renderPreview(){
  $('preview').innerHTML=filePreview()
  $('meta').innerHTML=`UTF-8 <span>·</span> ${S.text.length} 字符 <span class="grow"></span>${S.text.includes('\r\n')?'CRLF':'LF'}`
  if(ui==='preview')previewDialog()
}
function previewDialog(){
  dialog('文件预览',filePreview()+`<div class="actions">${button('download','下载文件','down','light')}</div>`,'preview',true)
}
function delta(lines,cls){
  return lines.map(l=>`<div class="delta ${cls}"><b>${cls==='plus'?'+':'−'}</b><span>${esc(l.replace(/\r?\n$/,'')).replace(/[ \t]+$/,s=>'<u>'+s.replace(/ /g,'·').replace(/\t/g,'→')+'</u>')}${l.endsWith('\r\n')?'<u> CRLF</u>':l.endsWith('\n')?'':'<u> ∅</u>'}</span></div>`).join('')
}
function renderThread(){
  const snap=JSON.stringify(S.details)
  if(snap===loaded)return
  const unchecked=new Set([...$('thread').querySelectorAll('input:not(:checked)')].map(n=>n.id))
  loaded=snap
  const batchReview=S.details.some(t=>t.parts&&t.status==='review')
  $('stage').classList.toggle('batchReview',batchReview)
  $('reviewBar').hidden=!batchReview
  $('reviewBar').replaceChildren()
  $('thread').innerHTML=S.details.map(t=>{
    const canPick=t.status==='review'&&(t.parts?t.parts.some(f=>f.changes.length&&f.current):t.current)
    const change=t.parts?groupBlocks(t,unchecked):(t.changes||[]).map((c,i)=>{
      const id='pick-'+t.id+'-'+i
      const used=!t.picks?.length||t.picks.includes(i)
      const marks=canPick?`<input type="checkbox" data-for="${t.id}" id="${id}" value="${i}" ${pickChecked(t,t.file,i,id,unchecked)}>`:''
      return `<div class="hunk"><label>${marks}第 ${c.n} 行 <span class="grow"></span>${used?'':'未选 · '}+${c.new.length}　−${c.old.length}</label>${delta(c.old,'minus')}${delta(c.new,'plus')}${redoBlock(t,t.file,i)}</div>`
    }).join('')
    const act=(a,b,cl='light')=>button(a,b,'',cl,t.id)
    const stale=t.status==='partial'||(['review','applied'].includes(t.status)&&!t.current)
    const actions=[
      batchReview?button('new','新任务','plus',''):t.answer?act('copy','复制回复',''):'',
      t.canCancel?act('cancel','停止任务'):'',
      resultButtons(t,act),
      t.canReject?act('reject','放弃'):'',
      canPick?act('apply',S.write?'预览并写入':'预览所选','solid'):'',
      S.write&&t.status==='applied'&&t.current?act('undo','撤销写入'):'',
      !t.parts&&(['failed','interrupted','cancelled'].includes(t.status)||stale)?act('redo','重填任务'):''
    ].join('')
    return `<section class="turn" id="turn-${t.id}"><div class="bubble">${t.count>1?t.count+' 个文件 · ':''}${esc(titleOf(t))}${!t.revised&&t.mode==='replace'?esc(' → '+(t.other||'删除')):''}</div>
    <div class="by"><img src="/icon.svg" alt=""><strong>${labels[t.tool]}</strong>${t.mobile?'手机':'电脑'} · ${date(t.at)}<span class="state ${t.status}">${states[t.status]}</span></div>
    <div class="reply">${esc(t.error?msg(t.error):t.answer)}</div>${resultCard(t)}${actionStatus(t)}${change}
    ${stale?'<p class="warn">'+(t.status==='partial'?msg('partial'):'文件已有其他改动，不能覆盖当前版本。')+'</p>':''}
    ${actions?`<div class="actions">${actions}</div>`:''}</section>`
  }).join('')
  if(batchReview){
    const actions=$('thread').querySelector('.actions')
    if(actions)$('reviewBar').append(actions)
  }
  if(task)requestAnimationFrame(()=>{const n=$('turn-'+task);if(n)$('scroll').scrollTop=batchReview?0:n.offsetTop-$('thread').offsetTop})
}

function modeDialog(){
  const defs=tool==='local'?[['append','直接输入要追加的文字'],['replace','替换所有匹配项，可逐块选择'],['inspect','统计行数、待办和行末空白'],['format','整理 JSON 或安全清理空白']]:
    [['ask','仅回答，不生成文件改动'],['edit','先看改动，再决定是否写入']]
  dialog('任务类型',defs.map(([k,v])=>entry('quick',labels[k],v,k,k,k===mode)).join(''))
}
function toolsDialog(){
  let html=entry('tool',labels.local,'离线运行，不调用模型','local','local',tool==='local')
  for(const k of ['codex','claude','dsh']){
    const info=!desk&&k==='dsh'?'仅电脑端可用':!S.tools.includes(k)?'未检测到本机程序':!S.ai?'本次配对未授权调用':'已检测到程序，登录与额度需单独确认'
    html+=entry('tool',labels[k],info,'bot',k,k===tool,!S.ai||!S.tools.includes(k))
  }
  dialog('选择助手',html+'<hr><p class="note">AI 助手沿用电脑上的登录。文件与任务会交给所选助手，可能产生费用。</p>')
}
function filesDialog(){
  const files=S.files.map(f=>entry('choose',f.name,'','file',f.id,f.id===file)).join('')
  dialog('工作文件',workspaceLinks()+files+(desk?'<hr>'+entry('add','添加本机文件','支持多选，单个文件最多 32 KB','folder')+entry('note','新建便笺','','plus')+entry('settings','管理当前文件','','more'):'<hr><p class="note">仅显示已授权的文件和关联记录。</p>'))
}
function settingsDialog(){
  dialog('设置',`<p class="fileline">${ic('file')}${esc(nameOf())}</p>`+entry('tools','选择助手','','bot')+
    workspaceLinks()+queueButton()+(desk?aliasButton()+entry('pair','设备与配对','已连接 '+S.devices.length+' 台手机','phone')+
      entry('clear','清空本文件的历史','移除任务、差异和撤销记录，断开相关手机','history')+
      (S.files.length>1?entry('remove','移除当前文件','保留磁盘原件，清空此文件历史','x'):'')+
      '<hr>'+entry('shutdown','停止本机服务','手机将断开，下次可重新启动','logout'):
      entry('logout','断开配对','','logout'))+'<hr><p class="note">即象随行 · Jixiang Relay　0.9.0<br>© 2026 Jixiang Relay Contributors · 社区许可 1.0</p>')
}
function historyDialog(){
  dialog('任务记录',`<div class="line">${button('new','新任务','plus','solid')}${button('all','当前文件')}${button('reviews','待确认 '+(S.inbox.length||''))}</div>${workspaceLinks()}<nav id="mobileList"></nav><hr>${entry('settings','设置','','more')}`,'history')
  renderList()
}
function deviceDialog(){
  if(!desk){
    dialog('已配对',`<p>${esc(nameOf())}</p><p class="note">${S.write?'可写入所选改动':'写入需在电脑确认'} · ${S.ai?'可调用 AI':'仅本机工具'}<br>有效至 ${date(S.until)}</p><div class="actions">${button('logout','断开配对','','light danger')}</div>`)
    return
  }
  const devices=S.devices.map((d,i)=>`<div class="line"><p class="grow">${d.direct?`Android`:`手机`} ${i+1} · ${esc(d.file)}<br><span class="note">${date(d.since)} 已连接 · ${d.write?'可确认写入':'仅派活'}${d.ai?' · AI':''}</span></p>${button('revoke','断开','','light danger',d.id)}</div>`).join('')
  pairView={file,stamp:S.selectionStamp,ids:S.files.map(x=>x.id)}
  dialog('连接手机',`${devices?devices+'<hr>':''}${transportFields()}<p class="fileline">${ic('file')}${esc(nameOf())}</p>
  <p class="note">可查看所选文件和对应历史，最多 6 个文件，12 小时后到期。</p>
  ${S.files.length>1?fileChooser(true):''}
  <label class="option"><input id="writeGrant" type="checkbox"><span>允许手机确认写入和撤销</span></label>
  <label class="option"><input id="aiGrant" type="checkbox"><span>允许手机调用 AI<small>使用电脑上的登录和额度，可能计费。</small></span></label>
  ${memoryGrant()}${pushGrant()}${issueNotice()}
  <div class="actions">${S.pending?button('revoke','作废旧码','','light','pending'):''}${button('issue','生成配对码','phone','solid')}</div>`,'devices')
}
function issue(){return createTicket()}
function compose(next){
  mode=next;renderControls();$('prompt').focus()
}
// Drafts never leave this live page. A removed target cannot donate its text to the fallback file.
const drafts=new Map()
let restoreKey=''
function draftKey(){return file+'/'+task}
function matchesView(){
  return !!S&&file===S.file&&task===(S.details.at(-1)?.id||'')
}
function keepDraft(){
  if(!matchesView())return
  const prompt=$('prompt').value,other=$('other').value
  if(prompt||other){
    if(drafts.size>=24&&!drafts.has(draftKey()))drafts.delete(drafts.keys().next().value)
    drafts.set(draftKey(),{file,prompt,other,mode,tool})
  }else drafts.delete(draftKey())
}
function resetDraft(){
  for(const id of ['prompt','other']){$(id).value='';$(id).style.height=''}
  mode=tool==='local'?'append':'ask'
}
function saveLocation(){
  try{sessionStorage.setItem('place',JSON.stringify({file,task}))}catch{}
}
async function focusTask(id='',target=file){
  const from=draftKey()
  closeDialog();task=id;file=target;saveLocation()
  restoreKey=from!==draftKey()?draftKey():''
  if(!restoreKey&&!id)drafts.delete(draftKey())
  resetDraft();loaded=''
  if(S)renderControls()
  await refresh(true)
  if(!id&&innerWidth>790)$('prompt').focus()
}
function runTask(which=mode){
  if(sending||!online||!matchesView()||S.error||toVerify)return
  const simple=['format','inspect'].includes(which)
  const prompt=simple?'':$('prompt').value.trim()
  if(!simple&&!prompt)return
  const args={file,mode:which,tool,request:crypto.randomUUID().replaceAll('-',''),version:S.version,
    enqueue:true,parent:!simple&&tool!=='local'&&task&&!S.details.some(t=>t.parts)&&!['failed','queued','cancelled','interrupted','unsaved'].includes(S.details.at(-1)?.status)?task:'',prompt:which==='replace'?$('prompt').value:prompt,
    other:which==='replace'?$('other').value:'',consent:tool!=='local'}
  const origin=draftKey()
  const submit=async()=>{
    if(sending||!matchesView()||origin!==draftKey()||!online)return
    sending=true;renderControls()
    try{
      const r=await trackedSubmit(args)
      if(!acceptReceipt(r.id))return
      filter='all';$('search').value=''
      await focusTask(r.id,args.file)
    }catch(e){notice(msg(e));await refresh(true)}
    finally{sending=false;if(S)renderControls()}
  }
  if(tool==='local')return willQueue([file])?confirmBox(trQueue(),queueHint(),trQueue(),submit):submit()
  confirmAssistant(args,submit)
}
async function change(op,data={}){
  await api(op,{file,...data})
  closeDialog();await refresh(true)
}

async function action(a,v){
  if(!S&&a!=='close')return
  if(a==='close')return closeDialog()
  if(S&&!matchesView()&&!['retry','logout','task','choose','new','history'].includes(a))return notice(msg('changed'))
  if(['queue','openJob','alias','setAlias','restorePart','original','resolve','retrySave'].includes(a))return repairAction(a,v)
  if(companionActions.includes(a))return companionAction(a,v)
  if(hubActions.includes(a))return hubAction(a,v)
  if(linkActions.includes(a))return linkAction(a,v)
  if(a==='confirm'){const fn=pending;closeDialog();if(fn)return fn();return}
  if(a==='group')return openGroup()
  if(a==='groupSubmit')return submitGroup()
  if(a==='archive')return exportGroup()
  if(a==='togglePart'){
    const boxes=[...document.querySelectorAll(`input[data-part="${v}"]`)]
    const value=boxes.some(n=>!n.checked)
    boxes.forEach(n=>n.checked=value);return
  }
  if(a==='note')return dialog('新建便笺',`<input id="noteName" placeholder="名称，不含扩展名" aria-label="便笺名称" maxlength="60">
    <textarea id="noteBody" rows="5" placeholder="便笺内容" aria-label="便笺内容" maxlength="8000"></textarea>
    <div class="actions">${button('close','取消')}${button('saveNote','创建','','solid')}</div>`)
  if(a==='saveNote')return saveNote()
  if(a==='tools')return toolsDialog()
  if(a==='modes')return modeDialog()
  if(a==='history')return historyDialog()
  if(a==='files')return filesDialog()
  if(a==='settings')return settingsDialog()
  if(a==='pair')return deviceDialog()
  if(a==='issue')return issue()
  if(a==='revoke'){await change('revoke',{device:v,ticket:v==='pending'?(ui==='ticket'?ticketId:S.ticket):''});return deviceDialog()}
  if(a==='logout'){await api('logout');gate('已断开配对');return}
  if(a==='shutdown'&&stopWarning())return
  if(a==='shutdown')return confirmBox('停止服务','所有手机将断开，文件和任务记录会保留。','停止',async()=>{
    await api('shutdown');stopped=true;gate('服务已停止，可以关闭此页面。')
  })
  if(a==='new')return focusTask()
  if(a==='task'){resetDraft();return focusTask(v,filter==='reviews'?S.inbox.find(t=>t.id===v)?.file||file:file)}
  if(a==='choose')return focusTask('',v)
  if(a==='add'){
    dialog('添加工作文件',`<p class="note">每行粘贴一个本机文件路径，最多 6 个。确认修改后会写回原件。</p>
    <textarea rows="4" id="path" aria-label="完整路径" placeholder="粘贴文件路径" maxlength="2300" autocomplete="off"></textarea>
    <p class="note">支持 Markdown、TXT、JSON 和常见代码文件。UTF-8，最多 32 KB、1600 行。请使用可信文件。</p>
    <div class="actions">${button('close','取消')}${button('addFile','添加','','solid')}</div>`)
    $('path').focus();return
  }
  if(a==='addFile'){
    const paths=$('path').value.split(/\r?\n/).map(x=>x.trim()).filter(Boolean)
    if(!paths.length||paths.length>6)return notice('请填写 1 至 6 个文件路径。')
    const r=await api('add',{paths})
    await focusTask('',r.file);if(r.files.length>1)return openGroup(r.files);return
  }
  if(a==='remove'||a==='clear'){
    const target=file,revision=S.revision
    return confirmBox(a==='remove'?'移除文件':'清空历史',`「${nameOf()}」的任务和撤销记录将清空，包括涉及此文件的多文件任务，相关手机会断开。磁盘文件保留。`,'确认',async()=>{
      if(target!==file||S.revision!==revision)throw 'changed'
      await api(a,{file:target,revision})
      drafts.clear()
      await focusTask('')
    },true)
  }
  if(a==='preview'||a==='expand')return previewDialog()
  if(a==='raw'||a==='pretty'){showCode=a==='raw';return renderPreview()}
  if(a==='download'){
    if(S.error)throw S.error
    const link=document.createElement('a'),item=S.files.find(f=>f.id===file)
    link.download=(item.name===item.original?'':item.code+'-')+item.original
    link.href=URL.createObjectURL(new Blob([S.bom?'\ufeff':'',S.text],{type:'text/plain;charset=utf-8'}))
    link.click();setTimeout(()=>URL.revokeObjectURL(link.href),3000);return
  }
  if(a==='all'||a==='reviews'){filter=a;return renderList()}
  if(a==='search'){$('search').hidden=!$('search').hidden;$('search').value='';$('search').focus();return renderList()}
  if(a==='tool'){tool=v;closeDialog();return compose(tool==='local'?'append':'ask')}
  if(a==='quick'){
    closeDialog()
    if(['inspect','format'].includes(v))return runTask(v)
    return compose(v)
  }
  if(a==='preset'){$('prompt').value=v;return compose('ask')}
  const t=S.details.find(x=>x.id===v)
  if(!t)return
  if(t.parts&&a==='apply')return previewGroup(t)
  if(t.parts&&a==='undo'){
    const list=t.parts.filter(p=>p.picks.length).map(p=>p.name).join('、')
    return confirmBox('整组撤销','还原本次写入的文件：'+list,'确认撤销',async()=>{
      await change('undo',{task:v});notice('已还原所选文件')
    })
  }
  if(a==='apply'||a==='undo'){
    const picks=[...document.querySelectorAll(`input[data-for="${v}"]:checked`)].map(n=>+n.value)
    if(a==='apply'&&!picks.length)return notice('请至少选择一处改动。')
    const name=nameOf(),channel=S.channel,origin=draftKey()
    if(a==='undo')return confirmBox('撤销写入',`将「${name}」还原到本次写入前。`,'确认撤销',
      async()=>{await change(a,{task:v});notice('已还原文件')})
    const r=await api('preview',{task:v,file,picks})
    if(!S||channel!==S.channel||draftKey()!==origin||!matchesView()||!S.details.some(x=>x.id===v&&x.status==='review'))throw 'changed'
    const check={python:'Python 语法检查通过',json:'JSON 检查通过',text:'文本预览'}[r.check]
    pending=async()=>{await change('apply',{task:v,picks,approval:r.approval});notice('已写入文件')}
    return dialog('写入前预览',`<p class="fileline">${ic('file')}${esc(name)}</p><p class="note">${picks.length} 处改动 · ${check}</p>
      <pre class="reviewText">${esc(r.content)}</pre>
      <div class="actions">${button('close','返回')}${S.write?button('confirm','写入文件','','solid'):'<span class="note">请在电脑上确认写入</span>'}</div>`,'preflight',true)
  }
  if(a==='reject')return confirmBox('放弃改动','原文件会保留。','放弃',()=>change(a,{task:v}),true)
  if(a==='cancel')return change(a,{task:v})
  if(a==='copy'){await navigator.clipboard.writeText(t.answer);notice('已复制');return}
  if(a==='redo'){
    if(t.tool!=='local'&&(!S.ai||!S.tools.includes(t.tool)))throw 'denied'
    tool=t.tool
    if(['format','inspect'].includes(t.mode))return runTask(t.mode)
    $('prompt').value=t.prompt;$('other').value=t.other;compose(t.mode)
  }
}
document.addEventListener('click',async e=>{
  const el=e.target.closest('[data-do]')
  if(!el||el.disabled)return
  try{await action(el.dataset.do,el.dataset.v)}
  catch(err){if(S)await refresh(true);notice(msg(err))}
})
$('modal').addEventListener('cancel',()=>{ui='';pending=undefined;$('panel').replaceChildren()})
$('search').addEventListener('input',renderList)
for(const id of ['prompt','other']){
  $(id).addEventListener('input',e=>{
    const n=e.target;keepDraft();n.style.height='auto';n.style.height=n.scrollHeight+'px';updateSend()
  })
  $(id).addEventListener('keydown',e=>{
    if(e.key==='Enter'&&!e.isComposing&&(e.ctrlKey||e.metaKey)){e.preventDefault();if(!$('send').disabled)runTask()}
  })
}
$('composer').addEventListener('submit',e=>{e.preventDefault();runTask()})
async function login(code){
  if(loggingIn)return
  loggingIn=true
  try{await api('login',{code});$('code').value='';await refresh(true)}
  catch(e){if(e==='network')connectionDown(e);else gate(msg(e))}
  finally{loggingIn=false}
}
$('login').addEventListener('submit',e=>{e.preventDefault();login($('code').value.trim())})
async function init(){
  if(initializing||stopped||loggingIn)return
  initializing=true
  try{
    const r=await (await boundedFetch('/health',{cache:'no-store'})).json()
    if(r.version!=='0.9.0')throw 'upgrade'
    if(r.relay!==1||typeof r.desk!=='boolean')throw 'network'
    desk=r.desk
    if(!desk&&loginKey){const key=loginKey;loginKey='';return await login(key)}
    try{
      const last=JSON.parse(sessionStorage.getItem('place')||'{}')
      file=last.file||'';task=last.task||''
    }catch{}
    await refresh(true)
  }catch(e){connectionDown(e==='upgrade'?e:'network')}
  finally{initializing=false}
}
startLink()
init()
