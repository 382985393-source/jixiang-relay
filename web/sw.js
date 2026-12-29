'use strict'
// No offline caching, task payloads, push URLs or authentication data are stored here.
const en=new URL(self.location.href).searchParams.get('lang')==='en'
self.addEventListener('install',e=>e.waitUntil(self.skipWaiting()))
self.addEventListener('activate',e=>e.waitUntil(self.clients.claim()))
self.addEventListener('push',e=>{
  e.waitUntil(self.registration.showNotification(en?'Jixiang Relay':'即象随行',{
    body:en?'Check your task alerts.':'请查看任务通知。',
    data:{lang:en?'en':'zh'},tag:'relay-result'
  }))
})
self.addEventListener('notificationclick',e=>{
  e.notification.close()
  e.waitUntil((async()=>{
    const windows=await self.clients.matchAll({type:'window',includeUncontrolled:true})
    const page=windows.find(c=>new URL(c.url).origin===self.location.origin)
    if(page){
      page.postMessage('alerts')
      return page.focus()
    }
    return self.clients.openWindow(e.notification.data?.lang==='en'?'/en/?alerts=1':'/?alerts=1')
  })())
})
