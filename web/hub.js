'use strict'
// The full authorized metadata snapshot is authoritative. Page it in memory.
let activityLimit=30,lastSync=0
const hubActions=['hub','moreResults','projectList','projectSave','projectAdd','projectOpen','projectLast','projectPin',
 'projectForget','projectGit','statusCheck','sampleCheck','revise','reviseSend','readSource']
const resultTime=t=>new Date(t*1000).toLocaleString(english?'en-GB':'zh-CN',{month:'short',day:'numeric',hour:'2-digit',minute:'2-digit',second:'2-digit',hour12:false})
function syncActivity(r,previous){
  if(r.server!=='0.9.0'||!Array.isArray(r.activity))throw 'upgrade'
  if(!previous||previous.channel!==r.channel)activityLimit=30
  const names=new Map(r.files.map(f=>[f.id,f.name]))
  r.alerts=r.activity.map(a=>({...a,name:names.get(a.file)}))
}
function workspaceLinks(){
  const outstanding=S.inbox.length,running=S.processing.length+S.queue.length
  const start=outstanding?tr('待我处理','Needs review')+' · '+outstanding:running?tr('进行中','Active')+' · '+running:tr('任务中心','Tasks')
  return '<div class="hubLinks">'+button('hub',start,'history',outstanding?'attend':'')+
    button('projectList',tr('项目','Projects'),'folder')+button('statusCheck',tr('连接检查','Connection'),'monitor')+companionLink()+'</div>'
}
function activityBlock(){
  const fix=[],pending=[],done=[]
  const byId=new Map(S.alerts.map(x=>[x.id,x]))
  const waiting=new Set(S.inbox.map(t=>t.id))
  for(const item of S.inbox){
    const a={...item,...byId.get(item.id)}
    ;(a.status==='review'?pending:fix).push(a)
  }
  for(const a of S.alerts)if(!waiting.has(a.id))done.push(a)
  const caption=a=>{
    const mode=a.revised?tr('局部修改','Revision'):labels[a.mode]
    const source=a.mobile?tr('手机','Phone'):tr('电脑','Desktop')
    const label=a.prompt?String(a.prompt).replace(/\s+/g,' ').slice(0,35):''
    return [a.rank?'#'+a.rank:'',mode,label,source,resultTime(a.at),a.token&&!a.read?tr('未读','Unread'):''].filter(Boolean).join(' · ')
  }
  const group=(heading,items,tone,limit=items.length)=>!items.length?'':'<section class="activitySection '+tone+'"><h3>'+heading+'<span>'+items.length+'</span></h3>'+
    items.slice(0,limit).map(a=>entry('openResult',states[a.status]+' · '+a.name+(a.count>1?' +'+(a.count-1):''),
      caption(a),
      a.status==='partial'||a.status==='unsaved'?'shield':'file',a.id)).join('')+'</section>'
  const running=S.processing.concat(S.queue)
  return '<div class="resultList">'+group(tr('需修复','Needs repair'),fix,'repair')+
    group(tr('等你决定','Awaiting a decision'),pending,'decide')+group(tr('执行与排队','In progress'),running,'')+
    group(tr('最近结果','Results'),done,'',activityLimit)+
    (done.length>activityLimit?button('moreResults',tr('再看一页','Show more'),'','light'):'')+
    (S.alerts.length||running.length||waiting.size?'':'<p class="note">'+tr('暂无任务','No tasks yet')+'</p>')+'</div>'
}
async function readActivity(item){
  const s=S
  if(!s)return
  await api('readActivity',item?{task:item.id,token:item.token,channel:s.channel}:
    {all:true,stamp:s.activityStamp,channel:s.channel})
  if(S?.channel!==s.channel)throw 'changed'
  for(const a of S.alerts)if(!item||a.token===item.token)a.read=true
}
async function openActivity(id){
  const target=[...S.alerts,...S.inbox,...S.processing,...S.queue].find(a=>a.id===id)
  if(!target)throw 'changed'
  if(target.token&&!target.read)await readActivity(target)
  if(target.id===task&&target.file===file){closeDialog();return refresh(true)}
  keepDraft()
  return focusTask(target.id,target.file)
}
function routeNotification(marker){
  if(!S||!online)return
  if($('modal').open&&!['alerts','history'].includes(ui)){
    notice(tr('任务有更新，请稍后打开任务中心。','Updates available in Tasks.'));return
  }
  const unread=S.alerts.filter(a=>!a.read)
  if(unread.length===1&&unread[0].token===marker&&!voiceCache&&!sending&&!toVerify&&!$('prompt').value&&!$('other').value){
    const id=unread[0].id
    queueMicrotask(()=>openActivity(id).catch(e=>{if(S){alertsDialog();notice(msg(e))}}))
  }else alertsDialog()
}
function statusPanel(){
  const test=S.file===file&&!S.error&&online
  const checks=[
    [tr('电脑服务','Desktop service'),online?tr('在线','Online')+' · '+hostLabel()+' · '+S.server:tr('正在重连','Reconnecting')],
    [tr('已配对','Paired'),desk?String(S.devices.length):tr('有效至 ','Until ')+resultTime(S.until)],
    [tr('最近同步','Last sync'),lastSync?resultTime(lastSync):'—'],
    [tr('外出连接','Away from home'),tr('未验证。手机切到移动网络，保持私网连接，再执行一次检查。','Unverified. Switch the phone to cellular, keep the private network connected and inspect again.')],
    [tr('当前文件','Current file'),test?nameOf():tr('请核对电脑和原件','Check the computer and file')],
    [tr('编程助手','Assistants'),!S.ai?tr('未授权','Not authorized'):S.tools.length?
      S.tools.map(x=>labels[x]).join(' · ')+tr('，登录和额度未验证',' · Sign-in and quota unverified'):tr('未找到程序','No programs detected')]
  ]
  dialog(tr('连接检查','Connection check'),'<div class="statusGrid">'+checks.map(([title,body])=>
    '<div><strong>'+esc(title)+'</strong><span>'+esc(body)+'</span></div>').join('')+'</div>'+
    '<p class="note">'+tr('只读检查使用本机工具，不调用 AI。','The read-only check uses local tools without AI.')+'</p>'+
    '<div class="actions">'+button('pair',desk?tr('连接手机','Pair phone'):tr('授权详情','Permissions'),'','light')+
    (test?button('sampleCheck',tr('检查此文件','Inspect file'),'check','solid'):button('retry',tr('重试','Retry'),'','solid'))+'</div>','status')
}
function projectDialog(){
  const list=S.projects.map(p=>'<section class="project"><h3>'+(p.pin?'★ ':'')+esc(p.name)+'</h3>'+
    '<p class="note">'+esc(p.files.map(k=>S.files.find(x=>x.id===k).name).join(' · '))+'</p><div class="actions">'+
    (p.last?button('projectLast',tr('最近任务','Last task'),'','light',p.id):'')+
    button('projectOpen',tr('使用','Use'),'folder','solid',p.id)+'</div>'+
    (desk?'<div class="projectTools">'+button('projectPin',p.pin?tr('取消置顶','Unpin'):tr('置顶','Pin'),'','',p.id)+
    button('projectGit',tr('查看 Git','View Git'),'','',p.id)+button('projectForget',tr('移除项目','Remove'),'','danger',p.id)+'</div>':'')+'</section>').join('')
  dialog(tr('常用项目','Projects'),(desk?button('projectAdd',tr('保存文件组','Save file group'),'plus','light'):'')+
    (list||'<p class="note">'+tr('在电脑保存常用文件组。手机须获准访问组内所有文件。','Save a file group on desktop. A phone needs access to every member.')+'</p>'),'projects')
}
function saveProjectPanel(){
  dialog(tr('保存文件组','Save file group'),'<input id="projectTitle" maxlength="30" placeholder="'+tr('项目名称','Project name')+'">'+
    '<p class="note">'+tr('包含当前文件，最多 6 个。项目名对获准访问全部文件的设备可见。','Include this file and up to five others. Devices with access to every file can see the name.')+'</p>'+
    fileChooser(true)+'<div class="actions">'+button('projectList',tr('返回','Back'))+button('projectSave',tr('保存','Save'),'','solid')+'</div>','projectEdit')
}
async function projectAction(action,v){
  if(action==='projectList')return projectDialog()
  if(action==='projectAdd')return saveProjectPanel()
  const args={file,selectionStamp:S.selectionStamp,project:v}
  const sync=async(op,extra={})=>{await change(op,{...args,...extra});if(S)projectDialog()}
  if(action==='projectSave')return sync('saveProject',{files:checkedFiles(),name:$('projectTitle').value})
  const p=S.projects.find(x=>x.id===v)
  if(!p)throw 'changed'
  if(action==='projectPin')return sync('pinProject',{pin:!p.pin})
  if(action==='projectForget')return confirmBox(tr('移除项目','Remove project'),p.name+' · '+
    tr('保留文件和任务。','Files and tasks will stay.'),tr('移除','Remove'),()=>sync('forgetProject'),true)
  if(action==='projectLast')return focusTask(p.last,p.file)
  if(action==='projectOpen'){
    if(task||file!==p.files[0])await focusTask('',p.files[0])
    else closeDialog()
    if(!S||!online||!S.projects.some(x=>x.id===p.id)||file!==p.files[0])throw 'changed'
    if(p.files.length>1)return openGroup(p.files)
    return
  }
  if(action==='projectGit')return confirmBox(tr('读取 Git 状态','Read Git status'),
    p.name+' · '+tr('仅检查可信项目中的所选文件。按原始字节比较，换行可能产生差异。','Inspect selected files in a trusted project. Raw bytes include line endings.'),tr('查看','View'),async()=>{
      const {rows}=await api('gitInfo',{...args,confirm:true})
      if(!S?.projects.some(x=>x.id===v))throw 'changed'
      const names={clean:tr('未变化','Unchanged'),changed:tr('工作区变化','Working copy changed'),staged:tr('已暂存','Staged'),
        both:tr('已暂存，另有变化','Staged and changed'),conflict:tr('冲突','Conflict'),untracked:tr('未跟踪','Untracked'),
        missing:tr('未检测到 Git','Git unavailable'),outside:tr('未找到普通仓库','No standard repository'),unknown:tr('未能核对','Unverified')}
      dialog(p.name+' · Git','<div class="statusGrid">'+rows.map(r=>'<div><strong>'+esc(S.files.find(f=>f.id===r.file)?.name)+'</strong><span>'+
        esc([r.branch,names[r.status]].filter(Boolean).join(' · '))+'</span></div>').join('')+'</div>'+button('projectList',tr('返回','Back'),'','light'))
    })
}
function resultCard(t){
  if(!t.answer&&!t.error&&!t.replacedBy)return ''
  const notes=[]
  if(t.saved)notes.push(tr('写入 ','Saved ')+resultTime(t.saved))
  if(t.restored)notes.push(tr('撤销 ','Restored ')+resultTime(t.restored))
  if(t.status==='review')notes.push(tr('仅提案，未写入','Proposed only. Originals unchanged.'))
  if(t.status==='done')notes.push(tr('原件未修改','Originals unchanged'))
  if(t.status==='applied')notes.push(t.current?tr('版本一致，可按权限撤销','Version matches. Undo requires write access.'):tr('版本已变化，不能直接撤销','Newer changes prevent undo.'))
  if(t.status==='applied'||t.status==='undone'){
    const kinds={python:tr('Python 语法','Python syntax'),json:tr('JSON 格式','JSON validity'),text:tr('文本检查','Text check')}
    for(const [k,c] of Object.entries(t.checks))notes.push(S.files.find(f=>f.id===k)?.name+' · '+kinds[c])
  }
  if(t.replacedBy)notes.push(tr('已被新提案替代，保留对照。','Superseded. Retained for comparison.'))
  if(t.status==='review'||t.saved)notes.push(tr('随行未运行构建或测试。','Relay did not run builds or tests.'))
  if(!notes.length&&!t.source)return ''
  return '<div class="checkReport">'+notes.map(s=>'<div>'+esc(s)+'</div>').join('')+
    (t.source?button('readSource',tr('对照上版','Previous proposal'),'history','',t.source):'')+
    (t.replacedBy?button('readSource',tr('看新提案','New proposal'),'history','',t.replacedBy):'')+'</div>'
}
function redoBlock(t,key,index){
  return S.write&&t.id===task&&t.status==='review'&&t.current&&file===t.file?
    button('revise',tr('修改此处','Revise block'),'','reviseBlock',key+':'+index):''
}
function pickChecked(t,key,i,id,unchecked){
  const prev=$(id)
  if(prev)return prev.checked?'checked':''
  const initial=t.defaults?.[key]
  return (initial?initial.includes(i):!unchecked.has(id))?'checked':''
}
function reviseDialog(v){
  const [key,n]=v.split(':'),t=S.details.at(-1)
  if(!t||t.status!=='review'||!S.write||!t.current)throw 'changed'
  const part=t.parts?t.parts.find(f=>f.key===key):t
  const c=part.changes[+n]
  const tools=['local',...S.tools.filter(k=>S.ai&&['codex','claude'].includes(k))]
  dialog(tr('修改此处','Revise block'),'<p class="fileline">'+esc(part.name||nameOf())+' · '+tr('第 ','Line ')+c.n+'</p>'+
    '<div class="hunk">'+delta(c.old,'minus')+delta(c.new,'plus')+'</div>'+
    '<select aria-label="'+tr('处理方式','Method')+'" id="revisionTool">'+tools.map(k=>'<option value="'+k+'">'+(k==='local'?tr('自己修改','Edit manually'):labels[k])+'</option>').join('')+'</select>'+
    '<textarea id="opinion" rows="2" maxlength="1000" placeholder="'+tr('修改意见（必填）','Feedback (required)')+'"></textarea>'+
    '<textarea id="blockText" rows="5" maxlength="3500" aria-label="'+tr('替换内容','Replacement')+'">'+esc(c.new.join(''))+'</textarea>'+
    '<p class="note" id="revisionHint"></p><div class="actions">'+button('close',tr('取消','Cancel'))+
    button('reviseSend',tr('下一步','Next'),'','solid',v)+'</div>','revision')
  $('revisionTool').onchange=()=>{
    const ai=$('revisionTool').value!=='local'
    $('blockText').hidden=ai
    $('revisionHint').textContent=ai?tr('仅发送文件名、这处原文、提案和意见，可能计费。','Only the file name, this original block, proposal and feedback are sent. Charges may apply.'):
      tr('本机生成新提案。保留其他勾选，空内容会删除这处文字。','Local proposal. Other selections stay. Empty text deletes this block.')
  }
  $('revisionTool').onchange()
}
async function sendRevision(v){
  const [key,n]=v.split(':'),t=S.details.at(-1),engine=$('revisionTool').value,ai=engine!=='local'
  if(!t||t.status!=='review'||!S.write||!t.current||t.file!==file||!online||sending)throw 'changed'
  const prompt=$('opinion').value.trim(),other=ai?'':$('blockText').value
  if(!prompt)throw 'input'
  const keep=Object.fromEntries(t.members.map(k=>[k,[]]))
  for(const node of $('thread').querySelectorAll('input:checked')){
    if(node.dataset.job===task||node.dataset.for===task)keep[node.dataset.part||file].push(+node.value)
  }
  const args={file,version:S.version,tool:engine,consent:ai,mode:ai?'edit':'replace',prompt,other,enqueue:false,
    request:crypto.randomUUID().replaceAll('-',''),revise:{task,part:key,index:+n,keep,proposal:t.proposal,confirm:true}}
  const channel=S.channel
  if(t.parts){
    const {versions}=await api('versions',{file})
    args.files=t.members;args.versions=Object.fromEntries(t.members.map(k=>[k,versions[k]]))
  }
  if(channel!==S?.channel||ui!=='revision'||task!==args.revise.task)throw 'changed'
  const expires=Date.now()+120000
  confirmBox(tr('生成新提案','New proposal'),(ai?labels[engine]+tr(' 将收到文件名、这一处原文、提案和意见，可能计费。',' will receive the file name, this block, its proposal and feedback. Charges may apply.'):
    tr('仅在本机修改提案。','Edit this proposal locally.'))+'\n\n'+prompt+'\n\n'+
    tr('成功后旧提案只读，写回原件需要另行确认。','The previous proposal becomes read-only on success. Saving requires separate approval.'),
    ai?tr('确认发送','Send'):tr('生成提案','Create'),async()=>{
      if(Date.now()>expires||sending||!online)throw 'changed'
      sending=true
      try{
        const r=await trackedSubmit(args)
        if(acceptReceipt(r.id))await focusTask(r.id,args.file)
      }finally{sending=false;if(S)renderControls()}
    })
}
function planNote(args){
  return [tr('目标','Goal')+' · '+labels[args.mode]+(args.prompt?' — '+args.prompt:''),
    tr('文件','Files')+' · '+args.files.map(k=>S.files.find(x=>x.id===k).name).join(' · '),
    tr('验收','Check')+' · '+(['ask','inspect'].includes(args.mode)?tr('只读，返回结果。','Read only. Return results.'):
    tr('逐块审阅并检查格式。写入需另行确认。','Review each change and check format. Saving requires separate approval.'))].join('\n\n')
}
function hubAction(a,v){
  if(a==='hub')return alertsDialog()
  if(a==='moreResults'){activityLimit+=30;return alertsDialog()}
  if(a==='statusCheck')return statusPanel()
  if(a==='sampleCheck'){keepDraft();closeDialog();tool='local';mode='append';renderControls();return runTask('inspect')}
  if(a==='revise')return reviseDialog(v)
  if(a==='reviseSend')return sendRevision(v)
  if(a==='readSource')return focusTask(v,S.details.at(-1).file)
  return projectAction(a,v)
}

function embeddedPicture(i){
  const p=S.pictures?.find(p=>p.line===i)
  if(!p||!/^[A-Za-z0-9+/=]+$/.test(p.content))return ''
  return '<figure class="embedded"><img loading="lazy" alt="'+esc(p.alt)+'" src="data:image/png;base64,'+p.content+'"></figure>'
}

function stopWarning(){
  const busy=S.processing.concat(S.queue,S.inbox.filter(t=>t.status==='unsaved'))
  if(!busy.length)return false
  dialog(tr('先处理这些任务','Resolve these tasks first'),busy.map(t=>entry('openResult',
    t.name,states[t.status],'history',t.id)).join('')+
    '<p class="note">'+tr('停止前需等任务结束，并重存所有未保存记录。','Wait for work to finish and retry unsaved records before stopping.')+'</p>','shutdownBusy')
  return true
}
