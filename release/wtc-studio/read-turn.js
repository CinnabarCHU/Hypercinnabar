// Playwright calls this on the official Web client after a turn has settled.
// Read geometry only. Only scroll the conversation, never rewrite its contents.
async ({prompt, phase, speed}) => {
  const wait = ms => new Promise(done => setTimeout(done, ms))
  const frame = () => new Promise(requestAnimationFrame)
  const norm = text => text.replace(/[\s\u200b-\u200d\ufeff]+/gu, '')
  const rect = el => el.getBoundingClientRect()
  const box = el => [Math.round(rect(el).top), Math.round(rect(el).bottom)]
  const host = [...document.querySelectorAll('[data-conversation-session] [data-conversation-scroll]')]
    .find(el => el.clientWidth && el.querySelector('[data-chat-flow]'))
  if (!host) return null
  const seat = host.querySelector('[data-composer-seat]')
  const bubble = [...host.querySelectorAll('[data-message-bubble]')].filter(el => rect(el).height > 0).at(-1)
  if (!seat || !bubble || !norm(bubble.textContent).includes(norm(prompt))) return null
  const question = bubble.closest('[data-chat-flow-kind="user"]') || bubble
  const replies = [...host.querySelectorAll('[data-chat-flow-kind="assistant-step"]')]
    .filter(el => rect(el).height && (question.compareDocumentPosition(el) & Node.DOCUMENT_POSITION_FOLLOWING))
  const reply = replies.at(-1)
  if (!reply) return null
  const picture = () => [...host.querySelectorAll('img')].find(el =>
    el.complete && el.naturalHeight && Math.abs(el.naturalWidth / el.naturalHeight - 2.53) < .08 &&
    rect(el).width > 220 && (question.compareDocumentPosition(el) & Node.DOCUMENT_POSITION_FOLLOWING))
  const top = () => rect(host).top
  const limit = () => Math.min(rect(seat).top,rect(host).bottom)
  const end = () => Math.max(0,host.scrollHeight - host.clientHeight)
  const target = () => Math.max(0,Math.min(end(),host.scrollTop + rect(question).top - top() - 16))
  const move = y => host.scrollTo({top:Math.round(y),behavior:'instant'})
  const visible = () => rect(bubble).top >= top()-1 && rect(bubble).bottom <= limit()
  const info = () => {
    const pic=picture()
    return {prompt:box(bubble), reply:box(reply), viewport:[Math.round(top()), Math.round(limit())],
      promptVisible:visible(), tailVisible:rect(reply).bottom <= limit()-3 && rect(reply).bottom > top(),
      scroll: Math.round(host.scrollTop), remaining:Math.max(0,Math.round(end()-host.scrollTop)),
      native:pic ? [Math.round(rect(pic).width), Math.round(rect(pic).height)] : null}
  }
  if (phase === 'position') {
    if (Math.abs(host.scrollTop-target()) > 3) {
      host.scrollTo({top:target(),behavior:'smooth'})
      await wait(1050)
    }
    for (let i=0; i<4; i++) {
      if(Math.abs(host.scrollTop-target())>.8) move(target())
      await wait(125)
      if (visible() && Math.abs(host.scrollTop-target())<1.5) break
    }
    return info()
  }
  if (phase === 'check') return info()
  if (phase !== 'read' || !visible() || !(speed>0)) return null
  let t=await frame(), offset=host.scrollTop, last=offset, maxStep=0, count=0
  let heldPicture=false, stall=0
  const started=t
  // Track the live bottom; opening a late inline preview can change scrollHeight.
  for (;;) {
    const next=await frame()
    if (!host.isConnected || !document.hasFocus() || next-started>360000) return null
    const dt = Math.min(.1,Math.max(0,(next-t)*.001))
    t=next
    const bottom=end()
    if (host.scrollTop >= bottom-.6) {
      await wait(440)
      if (host.scrollTop >= end()-.6) break
      offset=host.scrollTop
      t=await frame()
      continue
    }
    const pic=heldPicture ? null : picture()
    if (pic && rect(pic).top>=top() && rect(pic).bottom<=limit()-6 &&
        (rect(pic).top+rect(pic).bottom)/2 <= (top()+limit())/2 + 3) {
      heldPicture=true
      await wait(2000)
      t=await frame()
    }
    if (Math.abs(host.scrollTop-offset)>2) offset=host.scrollTop
    offset=Math.min(bottom,offset+speed*dt)
    move(offset)
    const y=host.scrollTop
    maxStep=Math.max(maxStep,Math.abs(y-last))
    stall=y===last ? stall+dt : 0
    if (stall>2) return null
    last=y
    count++
  }
  return {...info(), maxStep, count, heldPicture, elapsed:Math.round(performance.now()-started)}
}
