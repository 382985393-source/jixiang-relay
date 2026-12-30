'use strict'
// Shared by both locales. Only local job ids are used for actions.
function extraStates(){
  return {superseded:tr('已替代','Superseded'),queued:tr('排队中','Queued'),resolved:tr('已核对','Resolved'),unsaved:tr('保存失败','Not saved')}
}
function queueButton(){
  const n=S.queue.length+S.processing.length
  return n?entry('queue',tr('执行与排队','Running & queued'),tr('执行中 ','Running ')+S.processing.length+' · '+tr('排队 ','Queued ')+S.queue.length,'history'):''
}
function showQueue(){
  const items=[...S.processing,...S.queue]
  dialog(tr('执行与排队','Running & queued'),items.map(t=>entry('openJob',titleOf(t),t.name+' · '+states[t.status],t.mode,t.id)).join('')||
    '<p class="note">'+tr('没有正在执行或等待的任务。','No running or queued tasks.')+'</p>','queue')
}
function willQueue(files){
  return S.processing.length>=4||S.processing.concat(S.queue).some(t=>(t.members||[t.file]).some(k=>files.includes(k)))
}
function queueHint(){
  return tr('同一文件按顺序执行。原件有变动时暂停，需重新核对。','Tasks on the same file run in order. Changed files require review.')
}
function contextNote(args){
  if(!args.parent)return tr('新对话，不带入其他任务。','New thread. No other tasks are included.')
  const turns=S.details.filter(t=>t.tool!=='local'&&(t.answer||t.status==='running')).slice(-4)
  return tr('引用本分支的提问和回答摘要','This branch will include these turns')+'\n'+
    turns.map(t=>'• '+(t.prompt||'').slice(0,65)+(t.status==='running'?tr('（完成后）',' (when complete)'):'')).join('\n')
}
function issueNotice(){
  return S.pending?'<p class="warn">'+tr('生成新码后，旧码立即失效。','A new code replaces the previous one.')+'</p>':''
}
function memoryGrant(){
  return `<label class="option" hidden id="rememberRow"><input id="rememberGrant" type="checkbox"><span>${tr('允许安卓记住本次配对','Allow Android to remember this session')}<small>${tr('手机需另行同意。最长 12 小时，可随时撤销。','Also requires phone consent. Revoke anytime. Maximum 12 hours.')}</small></span></label>`
}
function actionStatus(t){
  if(t.status==='queued')return `<p class="queueNote">${tr('等待前面的任务完成','Waiting for earlier work')} · ${queueHint()}</p>`
  if(t.status==='unsaved'&&!desk)return `<p class="warn">${tr('请在电脑重存结果，勿重复派活。','Retry saving on the desktop. Do not submit again.')}</p>`
  if(t.status!=='partial')return ''
  const names={unselected:tr('未选择','Skipped'),original:tr('与原件一致','Original'),saved:tr('已写入','Saved'),
    external:tr('文件另有修改','Changed elsewhere'),unreadable:tr('无法读取','Unavailable')}
  return t.parts.map(f=>`<div class="recoveryLine"><div class="grow"><b>${esc(f.name)}</b><small>${names[f.disposition]}</small></div>
    ${t.canRepair&&f.picks.length?button('original',tr('另存原稿','Export original'),'','light',f.key):''}
    ${t.canRepair&&f.disposition==='saved'?button('restorePart',tr('还原此文件','Restore file'),'','light',f.key):''}</div>`).join('')
}
async function repairAction(a,v){
  if(a==='queue')return showQueue()
  if(a==='openJob'){
    const target=S.processing.concat(S.queue).find(x=>x.id===v)
    if(target){resetDraft();return focusTask(target.id,target.file)}
    return showQueue()
  }
  if(a==='alias'){
    const current=S.files.find(x=>x.id===file)
    dialog(tr('文件别名','File alias'),`<p class="note">${esc(current.original)} · ${esc(current.code)}</p>
    <input id="aliasName" maxlength="26" value="${esc(current.alias)}" aria-label="${tr('别名','Alias')}" placeholder="${tr('留空清除别名','Leave empty to remove')}">
    <p class="note">${tr('只用文字、数字、空格、点、短横线和下划线。手机也会看到。','Use letters, numbers, spaces, dots, hyphens or underscores. Visible to paired phones.')}</p>
    <div class="actions">${button('close',tr('取消','Cancel'))}${button('setAlias',tr('保存','Save'),'','solid',file)}</div>`)
    return
  }
  if(a==='setAlias')return change('alias',{file:v,alias:$('aliasName').value})
  const t=S.details.find(x=>x.id===task)
  if(!t?.canRepair)throw 'changed'
  const args={task:t.id,file:t.file}
  if(a==='retrySave'){await change(a,args);notice(tr('已重存，未重新执行。','Saved without running again.'));return}
  if(a==='resolve')return confirmBox(tr('结束核对','Finish review'),tr('保留当前文件和记录，不执行写入。','Keep current files and records without writing.'),tr('已核对','Resolve'),()=>change(a,{...args,confirm:true,versions:t.versions}))
  const part=t.parts.find(f=>f.key===v)
  if(!part)throw 'changed'
  if(a==='restorePart')return confirmBox(tr('还原此文件','Restore file'),part.name+' · '+tr('还原到这次写入前，保留其他文件。','Restore only this file to the original version.'),tr('还原','Restore'),()=>change(a,{...args,part:v}),true)
  const r=await api('original',{...args,part:v})
  const link=document.createElement('a')
  link.download='original-'+v.slice(0,8)+'-'+S.files.find(f=>f.id===v).original
  link.href=URL.createObjectURL(new Blob([r.bom?'\ufeff':'',r.content],{type:'text/plain;charset=utf-8'}))
  link.click();setTimeout(()=>URL.revokeObjectURL(link.href),3000)
}
function resultButtons(t,act){
  if(!t.canRepair)return ''
  return t.status==='partial'?act('resolve',tr('结束核对','Finish review'),'solid'):act('retrySave',tr('仅重存结果','Retry save only'),'solid')
}

async function saveNote(){
  const name=$('noteName').value.trim(),text=$('noteBody').value
  try{
    const r=await api('note',{name,text})
    return focusTask('',r.file)
  }catch(e){
    if(e!=='orphan')throw e
    const warning=tr('磁盘已有这份便笺，重新登记将保留磁盘内容。当前输入不会覆盖原件。','Register the existing note without overwriting its contents. Your current input will not be saved.')
    const label=tr('登记已有便笺','Register existing note')
    return confirmBox(label,name+'.md\n'+warning,label,async()=>{
      const r=await api('note',{name,registerExisting:true})
      return focusTask('',r.file)
    })
  }
}
function trQueue(){return tr('加入队列','Queue task')}
function aliasButton(){return entry('alias',tr('文件别名','File alias'),S.files.find(x=>x.id===file)?.code||'','file')}
function confirmAssistant(args,submit){
  const message=tr('发送全文、任务及所选对话摘要，可能产生费用。请勿包含凭据。','Sends file contents, request and selected context. Charges may apply. Exclude credentials.')
  const note=tool==='dsh'?tr('请核对本机插件权限。','Check local plugin permissions.'):''
  confirmBox(tr('发送给 ','Send to ')+labels[tool],[nameOf(),message,contextNote(args),queueHint(),note].filter(Boolean).join('\n\n'),tr('确认发送','Send'),submit)
}

