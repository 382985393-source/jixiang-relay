'use strict'
const companionActions=['companion','renameHost','setHost','threadForm','readThread','sendCard','removeCard','draftVoice','useVoice','discardVoice']
let voiceCache=null,cardTimer
function hostLabel(){return [S.machine,S.host].filter(Boolean).join(' · ')}
function deviceLabel(d){return tr('设备 ','Device ')+d.id.slice(0,6)}
function companionLink(){
  return button('companion',desk?tr('电脑与会话','Computer'):tr('会话','Status')+' · '+S.host,'monitor',S.shared?'attend':'')
}
function clearCompanion(){
  clearTimeout(cardTimer);voiceCache=null
  $('sharedCard').hidden=true;$('sharedCard').replaceChildren();$('dictate').replaceChildren()
}
function cardMarkup(c){
  const state={active:tr('运行中','Active'),idle:tr('空闲','Idle'),notLoaded:tr('未加载','Not loaded'),systemError:tr('异常','Error')}
  return '<div class="snapshot"><strong>'+esc(c.title)+'</strong><span>'+esc(state[c.status])+' · '+tr('读取于 ','Read at ')+esc(resultTime(c.at))+'</span>'+
    (c.until?'<small>'+tr('有效至 ','Until ')+esc(resultTime(c.until))+'</small>':'')+'</div>'
}
function syncCompanion(prev){
  if(voiceCache&&(prev?.selectionStamp!==S.selectionStamp||voiceCache.key!==draftKey()||voiceCache.channel!==S.channel||!S.files.some(x=>x.id===file)))voiceCache=null
  if(ui==='companion'&&JSON.stringify([prev?.devices,prev?.shared,prev?.machine])!==JSON.stringify([S.devices,S.shared,S.machine]))companionPanel()
  clearTimeout(cardTimer)
  if(S.shared){
    const channel=S.channel,card=S.shared
    cardTimer=setTimeout(()=>{
      if(S?.channel!==channel||S.shared!==card)return
      S.shared=null;renderCompanion()
      if(ui==='companion')companionPanel()
      if(online)wake()
    },Math.max(0,(card.until-S.now)*1000))
  }
}
function renderCompanion(){
  const show=!desk&&online&&S.shared
  $('sharedCard').hidden=!show
  $('sharedCard').innerHTML=show?cardMarkup(S.shared):''
  const active=!desk&&online&&!S.error&&!toVerify&&!sending&&matchesView()
  $('dictate').innerHTML=active?button('draftVoice',voiceCache?tr('继续听写草稿','Resume dictation draft'):tr('听写草稿','Dictation draft')):''
}
function companionPanel(){
  const controls=button('renameHost',tr('电脑名称','Name computer'),'monitor','light')
  const devices=S.devices.filter(d=>d.card).map(d=>'<p>'+esc(deviceLabel(d))+'</p>'+cardMarkup(d.card)+
    button('removeCard',tr('撤回','Withdraw'),'','danger',d.id)).join('')
  const info=desk?'<div class="actions">'+controls+'</div><h3>'+tr('会话状态','Session status')+'</h3>'+
    (S.tools.includes('codex')?entry('threadForm',tr('读取指定会话','Read a session'),tr('仅查看 Codex 状态','Codex status only'),'history'):
      '<p class="note">'+tr('未检测到 Codex。','Codex unavailable.')+'</p>')+devices:
    '<p>'+esc(deviceLabel({id:S.channel}))+'</p>'+(S.shared?cardMarkup(S.shared):'<p class="note">'+tr('暂无共享状态。','No shared status.')+'</p>')
  dialog(hostLabel(),info,'companion')
}
function lineInput(id,name,limit,value=''){
  return '<label class="proofLine">'+esc(name)+'<input id="'+id+'" autocomplete="off" autocapitalize="none" spellcheck="false" maxlength="'+limit+'" value="'+esc(value)+'"></label>'
}
function saveVoice(){
  if(ui==='draftVoice'&&$('voiceText'))voiceCache={key:draftKey(),channel:S.channel,text:$('voiceText').value}
}
async function companionAction(a,v){
  if(!online)throw 'network'
  if(a==='companion')return companionPanel()
  if(!desk){
    if(a==='draftVoice'&&!sending&&!toVerify){
      if(voiceCache&&(voiceCache.channel!==S.channel||voiceCache.key!==draftKey()))voiceCache=null
      const help=tr('用系统键盘的麦克风听写。核对后放入输入框，仍需手动发送。','Use the microphone on your keyboard. Review the text and insert it before sending manually.')
      dialog(tr('听写草稿','Dictation draft'),'<p class="note">'+help+'</p><textarea id="voiceText" aria-label="'+tr('草稿','Draft')+'" rows="5" maxlength="3500" dir="auto"></textarea>'+
        '<div class="actions">'+button('discardVoice',tr('取消','Cancel'))+button('useVoice',tr('放入输入框','Insert draft'),'','solid')+'</div>','draftVoice')
      const box=$('voiceText');box.value=voiceCache?.text??$('prompt').value;box.focus();box.setSelectionRange(box.value.length,box.value.length)
      return
    }
    if(ui!=='draftVoice')throw 'changed'
    if(a==='useVoice'){
      if(toVerify||sending||!matchesView())throw 'changed'
      const box=$('voiceText')
      if(!box.value.trim()||box.value.length>3500)throw 'input'
      $('prompt').value=box.value;$('prompt').dispatchEvent(new Event('input',{bubbles:true}))
    }
    voiceCache=null;closeDialog();renderCompanion();return
  }
  if(a==='renameHost')return dialog(tr('电脑名称','Computer name'),lineInput('hostName',tr('所有已配对设备可见，留空清除','Visible to paired devices. Leave blank to clear.'),28,S.machine)+
    '<div class="actions">'+button('setHost',tr('保存','Save'),'','solid')+'</div>','renameHost')
  if(a==='setHost')return change('machine',{title:$('hostName').value.trim(),previous:S.machine})
  if(a==='threadForm')return dialog(tr('读取指定会话','Read a session'),
    lineInput('threadRef',tr('Codex 会话编号','Codex thread ID'),84)+lineInput('threadTitle',tr('显示标题，最多 28 字','Display title, up to 28 characters'),28)+
    '<label class="consent"><input type="checkbox" id="consentRead">'+tr('允许本机查询一次状态，不发送消息。先预览，再决定是否共享。','Allow one local status check. No message will be sent. Preview before sharing.')+'</label>'+
    '<div class="actions">'+button('readThread',tr('预览状态','Preview status'),'','solid')+'</div>','threadForm')
  if(a==='readThread'){
    if(!$('consentRead').checked)throw 'denied'
    const field=$('threadRef'),reference=field.value.trim(),title=$('threadTitle').value.trim()
    if(!reference||!title)throw 'input'
    field.value='';$('consentRead').checked=false
    const submit=$('panel').querySelector('[data-do="readThread"]')
    submit.disabled=field.disabled=true
    let response
    try{response=await api('previewThread',{reference,title,consent:true})}
    finally{submit.disabled=field.disabled=false}
    if(ui!=='threadForm'||field!==$('threadRef')||!online)return
    const options=S.devices.map(d=>'<option value="'+esc(d.id)+'" data-rev="'+esc(d.card?.revision)+'">'+esc(deviceLabel(d))+(d.card?tr(' · 替换',' · Replace'):'')+'</option>').join('')
    return dialog(tr('状态预览','Status preview'),cardMarkup(response.card)+(options?
      '<label class="proofLine">'+tr('90 秒内核对手机显示的设备编号','Match the device code shown on the phone within 90 seconds')+
      '<select id="shareTarget"><option value="">'+tr('选择设备','Select device')+'</option>'+options+'</select></label>'+
      '<div class="actions">'+button('sendCard',tr('共享 15 分钟','Share for 15 min'),'','solid',response.ticket)+'</div>':
      '<p class="note">'+tr('还没有配对设备。','No paired devices.')+'</p>'),'snapshot')
  }
  if(a==='sendCard'){
    const pick=$('shareTarget').selectedOptions[0],device=pick.value,previous=pick.dataset.rev
    if(!device)throw 'input'
    return confirmBox(tr('确认共享','Confirm sharing'),pick.textContent+' · '+tr('仅共享标题、读取时的状态和时间。','Share only the title, status at reading and time.'),tr('共享','Share'),
      ()=>change('shareCard',{ticket:v,device,previous,confirm:true}))
  }
  if(a==='removeCard'){
    const revision=S.devices.find(d=>d.id===v)?.card?.revision
    if(!revision)throw 'changed'
    return change('withdrawCard',{device:v,revision})
  }
}
