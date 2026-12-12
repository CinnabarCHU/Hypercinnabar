/* Desktop client module loaded by Harness. Use the public per-session input
   facade. The DOM only identifies the visible composer and its focus. */
window.__ModuleLoader__.load({id:'dsh-acycle-wtc-live',factory:()=>{
  const pkg='dsh-acycle-wtc-live'
  const service='wtcLiveKeyboard'
  const descriptor={
    id:pkg+'#'+service+'/exchange',service,namespace:service,method:'exchange',
    invocation:{kind:'direct'},parameters:['sessionId','clientId','operation','nonce'].map(name=>({
      name,wire:name,source:'json',codec:{mode:'strict',typeSymbol:pkg+'#'+name,
        create:()=>({parse(v){if(typeof v!=='string')throw Error('String expected');return v}})}
    })),result:{mode:'src-json'}
  }
  const sleep=ms=>new Promise(ok=>setTimeout(ok,ms))
  const isVisible=el=>!!el&&el.isConnected&&el.getClientRects().length>0&&
    !el.closest('[inert],[aria-hidden=true]')&&getComputedStyle(el).visibility==='visible'
  function selected(ctx){
    if(!document.hasFocus()||document.visibilityState!=='visible'||document.querySelector('[aria-modal=true]'))return
    const matches=[]
    for(const pane of document.querySelectorAll('[data-conversation-session]')){
      const sid=pane.dataset.conversationSession
      const seat=pane.querySelector('[data-composer-seat]')
      if(!sid||!isVisible(seat)||!isVisible(seat.querySelector('[contenteditable=true]')))continue
      const binding=ctx.sessions.binding(sid)
      if(!binding||binding.session.projections.faceOf('agentPreset').getSnapshot()!=='acycle-wtc-live')continue
      const state=binding.session.getSnapshot()
      if(state.running||state.removed||state.subagent!=null)continue
      matches.push({sid,seat,binding})
    }
    if(matches.length===1)return matches[0]
  }
  function clean(input,expect,rev){
    const snap=input.state.getSnapshot()
    return snap.draft===expect&&snap.phase==='plain'&&!snap.attachmentIds?.length&&
      !snap.occurrences?.length&&!snap.queue?.length&&(rev===undefined||snap.draftRev===rev)
  }
  function units(text){
    if(globalThis.Intl?.Segmenter)return Array.from(new Intl.Segmenter('zh',{granularity:'grapheme'}).segment(text),x=>x.segment)
    return Array.from(text)
  }
  function delay(c,ms){
    return ms*(/[，。？！、；,.?!]/u.test(c)?2.55:/[a-z0-9]/i.test(c)?.69:1)*(.83+Math.random()*.34)
  }
  async function apply(ctx){
    const client=crypto.randomUUID()
    const off=await ctx.remote.$mount({package:pkg,descriptors:[descriptor]})
    const child=ctx.inject(['remote.wtcLiveKeyboard'],scope=>watch(scope,client))
    await child
    ctx.on('dispose',async()=>{ await child.dispose();await off() })
  }
  function watch(ctx,client){
    let live=true,active=false,timer,reported=false
    async function rpc(sid,op,nonce=''){
      const reply=await ctx.remote.wtcLiveKeyboard.exchange(sid,client,op,nonce)
      if(!reply?.ok)throw Error('WTC editor link unavailable '+JSON.stringify(reply?.error||reply?.code||reply?.message||'no response'))
      return reply.value
    }
    async function typeOne(view,input,job){
      const {sid,binding,seat}=view
      const nonce=job.nonce
      let dirty=false,expect='',rev=input.state.getSnapshot().draftRev,last=performance.now()
      const edit=e=>{if(e.isTrusted)dirty=true}
      const events=['keydown','pointerdown','beforeinput','compositionstart','paste','drop']
      for(const key of events)document.addEventListener(key,edit,true)
      function guard(focus=true){
        const current=live&&selected(ctx)
        if(dirty||!current||current.binding!==binding||current.seat!==seat||
           !clean(input,expect,rev)||(focus&&!seat.contains(document.activeElement)))throw Error('WTC typing interrupted')
      }
      try{
        if(!job.text||/^\s*\//.test(job.text)||job.text!==job.text.trim()||job.text.length>1500)throw Error('Invalid prompt')
        guard(false)
        input.focus()
        await sleep(150)
        for(const c of units(job.text)){
          guard()
          if(performance.now()-last>350){
            if((await rpc(sid,'keep',nonce)).type!=='ok')throw Error('WTC typing stopped')
            last=performance.now()
            guard()
          }
          expect+=c
          input.setDraft(expect)
          rev=input.state.getSnapshot().draftRev
          await sleep(delay(c,job.ms))
        }
        await sleep(530)
        guard()
        if((await rpc(sid,'submit',nonce)).type!=='ok')throw Error('Submission cancelled')
        guard()
        input.submit('queue','enter')
      }catch(err){
        await rpc(sid,'cancel',nonce).catch(()=>{})
        throw err
      }finally{
        for(const key of events)document.removeEventListener(key,edit,true)
      }
    }
    async function tick(){
      if(!live||active)return
      active=true
      try{
        const view=selected(ctx)
        if(!view)return
        const input=ctx.conversation.input.for(view.binding.ctx)
        const op=clean(input,'')?'poll':'occupied'
        const job=await rpc(view.sid,op)
        if(live&&job?.type==='type'&&op==='poll')await typeOne(view,input,job)
      }catch(err){
        if(!reported){console.warn('[Acycle WTC] Composer paused',err.message);reported=true}
      }finally{
        active=false
        if(live)timer=setTimeout(tick,400)
      }
    }
    ctx.on('dispose',()=>{live=false;clearTimeout(timer)})
    void tick()
  }
  return {inject:['remote','conversation','sessions'],apply}
}})
