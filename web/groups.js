'use strict'
let versions={}, zipRequest=null, checking=false
function fileChooser(pair=false,chosen=[]){
  return `<div class="fileChooser">${S.files.map(f=>{
    const current=f.id===file, ready=pair||versions[f.id]
    return `<label class="option"><input class="fileCheck" type="checkbox" value="${f.id}" ${current||chosen.includes(f.id)?'checked':''} ${current||!ready?'disabled':''}>
    <span>${esc(f.name)}</span><small>${current?'当前':!ready?'不可用':''}</small></label>`
  }).join('')}</div>`
}
function checkedFiles(){
  const keys=[...document.querySelectorAll('#panel .fileCheck:checked')].map(n=>n.value)
  if(keys.length>6)throw 'selection'
  return keys
}
async function openGroup(chosen=[]){
  if(S.files.length<2){
    if(!desk)return notice('请在电脑上重新配对，并勾选多个文件。')
    return dialog('多文件任务',`<p class="note">先添加第二个工作文件。</p>${entry('add','添加本机文件','可一次添加 6 个','folder')}${entry('note','新建便笺','','plus')}`)
  }
  const anchor=file,stamp=S.selectionStamp
  const info=await api('versions',{file:anchor})
  if(!matchesView()||file!==anchor||stamp!==S.selectionStamp)throw 'changed'
  versions=info.versions
  const options=tool==='local'?['replace','format','inspect']:['ask','edit']
  const selected=options.includes(mode)?mode:options[0]
  dialog('多文件任务',`<div class="line"><strong>${labels[tool]}</strong><div class="grow"></div>
    <select id="groupMode" aria-label="多文件操作">${options.map(k=>`<option value="${k}" ${k===selected?'selected':''}>${labels[k]}</option>`).join('')}</select></div>
    <p class="note">选择 2 至 6 个文件，包含当前文件。</p>${fileChooser(false,chosen)}
    <div id="groupFields"><textarea rows="2" maxlength="3500" aria-label="任务或查找内容" id="groupPrompt"></textarea>
    <input type="text" maxlength="3500" id="groupOther" aria-label="替换为" placeholder="替换为，留空则删除"></div>
    <div class="actions">${button('close','取消')}${button('groupSubmit',tool==='local'?'运行':'下一步','','solid')}</div>`,'group')
  $('groupPrompt').value=$('prompt').value
  $('groupOther').value=$('other').value
  $('groupMode').onchange=()=>{
    const m=$('groupMode').value
    $('groupPrompt').placeholder=m==='replace'?'查找文字，区分大小写':m==='ask'?'想了解这些文件的什么关系？':'描述对所选文件的修改要求…'
    $('groupFields').hidden=['inspect','format'].includes(m)
    $('groupOther').hidden=m!=='replace'
  }
  $('groupMode').onchange()
}
async function submitGroup(){
  const keys=checkedFiles(), m=$('groupMode').value
  if(keys.length<2)throw 'selection'
  const prompt=$('groupFields').hidden?'':$('groupPrompt').value
  if(!$('groupFields').hidden&&!prompt.trim())throw 'input'
  const args={file,files:keys,versions:Object.fromEntries(keys.map(k=>[k,versions[k]])),
    version:versions[file],tool,mode:m,prompt,other:m==='replace'?$('groupOther').value:'',
    enqueue:true,consent:tool!=='local',request:crypto.randomUUID().replaceAll('-','')}
  const expires=Date.now()+120000
  const send=async()=>{
    if(Date.now()>expires)throw 'changed'
    if(sending||!matchesView()||args.file!==file||!online)return
    closeDialog();sending=true;renderControls()
    try{
      const result=await trackedSubmit(args)
      if(!acceptReceipt(result.id))return
      filter='all';$('search').value=''
      await focusTask(result.id,args.file)
    }finally{sending=false;if(S)renderControls()}
  }
  if(tool==='local')return confirmBox(labels[m],planNote(args)+'\n\n'+queueHint(),willQueue(keys)?trQueue():labels[m],send)
  const names=planNote(args)
  confirmBox('确认发送给 '+labels[tool],`本次会发送 ${keys.length} 个文件的全文和任务说明，可能产生费用。\n${queueHint()}\n\n${names}`,'确认发送',send)
}
function groupBlocks(t,unchecked){
  if(!t.replacedBy&&!['review','applied','undone','partial'].includes(t.status))return ''
  return t.parts.map((f,n)=>{
    const pickable=t.status==='review'&&f.current
    const status=!f.current?'版本已变化':!f.changes.length?'无改动':
       t.status==='review'?f.changes.length+' 处改动':f.picks.length?'已选 '+f.picks.length+' 处':'未选'
    return `<div class="groupBlock"><div class="fileline">${ic('file')}<b>${esc(f.name)}</b><div class="grow"></div><small>${status}</small>
      ${pickable&&f.changes.length?button('togglePart','全选 / 取消','','togglePart',f.key):''}</div>
      ${f.changes.map((c,i)=>{
        const id='pick-'+t.id+'-'+n+'-'+i
        const pick=pickable?`<input type="checkbox" data-job="${t.id}" data-part="${f.key}" id="${id}" value="${i}" ${pickChecked(t,f.key,i,id,unchecked)}>`:''
        const used=pickable||f.picks.includes(i)
        return `<div class="hunk"><label>${pick}第 ${c.n} 行<span class="grow"></span>${used?'':'未选 · '}+${c.new.length}　−${c.old.length}</label>${delta(c.old,'minus')}${delta(c.new,'plus')}${redoBlock(t,f.key,i)}</div>`
      }).join('')}</div>`
  }).join('')
}
async function previewGroup(t){
  const picks={}
  for(const n of document.querySelectorAll(`input[data-job="${t.id}"]:checked`)){
    (picks[n.dataset.part]??=[]).push(Number(n.value))
  }
  if(!Object.keys(picks).length)return notice('请至少选择一处改动。')
  const channel=S.channel,origin=draftKey(),args={file,task:t.id,picks}
  const {files,approval}=await api('preview',args)
  if(!S||channel!==S.channel||draftKey()!==origin||!matchesView()||!S.details.some(x=>x.id===t.id&&x.status==='review'))throw 'changed'
  args.approval=approval
  zipRequest=args
  const names={text:'文本预览',python:'Python 语法检查通过',json:'JSON 检查通过'}
  pending=async()=>{await change('apply',args);notice('已写入 '+files.length+' 个文件')}
  dialog('预览所选 · '+files.length+' 个文件',`<div class="groupPreview">${files.map(f=>`<section><div class="fileline">${ic('file')}${esc(f.name)}</div>
    <p class="note">${names[f.check]}</p><pre class="reviewText">${esc(f.content)}</pre></section>`).join('')}</div>
    <div class="actions stickyActions">${button('archive','下载 ZIP','down','light')}<div class="grow"></div>
    ${button('close','返回')}${S.write?button('confirm','确认写入','','solid'):'<span class="note">需电脑确认</span>'}</div>`,'batchPreview',true)
}
async function exportGroup(){
  if(ui!=='batchPreview'||!zipRequest)return
  const data=await api('archive',zipRequest)
  const link=document.createElement('a')
  link.download='Jixiang-Relay-files.zip'
  link.href=URL.createObjectURL(new Blob([Uint8Array.from(atob(data.zip),x=>x.charCodeAt(0))],{type:'application/zip'}))
  link.click();setTimeout(()=>URL.revokeObjectURL(link.href),3000)
}
let toVerify,sentDraft
try{toVerify=JSON.parse(sessionStorage.getItem('lastSent')||'null')}catch{}
function markReceipt(entry){
  toVerify=entry
  if(!entry)sentDraft=undefined
  try{entry?sessionStorage.setItem('lastSent',JSON.stringify(entry)):sessionStorage.removeItem('lastSent')}catch{}
  $('receipt').hidden=!entry
  $('receipt').textContent=entry?'正在核对电脑是否收到任务，暂不重发。':''
}
// Only the original, unchanged editor can be cleared by a late reply.
// The draft reference stays in memory. The tab stores only opaque IDs and flags.
function acceptReceipt(id){
  const ref=toVerify
  if(!ref||id!==ref.id)return false
  const view=ref.origin||ref.file+'/'
  const unedited=drafts.get(view)===sentDraft
  if(unedited&&!ref.keep)drafts.delete(view)
  if((draftKey()!==view&&!(task===id&&file===ref.file))||!unedited){
    markReceipt(null)
    notice('电脑已收到原任务，未重复提交。')
    return false
  }
  return true
}
async function trackedSubmit(args){
  if(toVerify)throw 'verify'
  const view=draftKey(),channel=S.channel,original=drafts.get(view)
  const ticket=await api('prepare',{file:args.file,request:args.request})
  if(!matchesView()||view!==draftKey()||channel!==S.channel||args.file!==file)throw 'changed'
  args.reservation=ticket.reservation
  sentDraft=original
  const keep=!!args.revise||!args.files&&['format','inspect'].includes(args.mode)
  markReceipt({file:args.file,request:args.request,misses:0,origin:view,keep})
  try{
    const r=await api('submit',args)
    if(toVerify?.request!==args.request)return r
    markReceipt({...toVerify,id:r.id});return r
  }catch(e){
    if(e!=='network'&&toVerify?.request===args.request)markReceipt(null)
    throw e
  }
}
async function checkReceipt(){
  if(!S||!online||!toVerify||checking||sending||document.hidden)return
  checking=true
  try{
    const saved=toVerify
    const finalCheck=(saved.misses||0)>=2
    const r=saved.id?saved:await api(finalCheck?'settle':'receipt',{file:saved.file,request:saved.request})
    if(saved!==toVerify)return
    const target=saved.file
    if(r.id){
      markReceipt({...saved,id:r.id})
      if(!acceptReceipt(r.id))return
      await focusTask(r.id,target)
      if(online&&!toVerify)notice('电脑已收到原任务，未重复提交。')
    }else if(finalCheck){markReceipt(null);notice('没有查到任务，请核对记录后决定是否重发。')}
    else markReceipt({...saved,misses:(saved.misses||0)+1})
  }catch(e){if(e==='denied'||e==='file')markReceipt(null)}
  finally{checking=false;if(S)renderControls()}
}

