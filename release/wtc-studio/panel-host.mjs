/* Root service for the desktop composer. No network listener. Only the bound
   LIVE agent can request a draft, and only its focused client can claim it. */
export const name='wtc-live-composer'
export const inject=['typert']
const pkg='dsh-acycle-wtc-live'
const service='wtcLiveKeyboard'
const arg=(name,re)=>({name,wire:name,source:'json',codec:{mode:'strict',
  typeSymbol:pkg+'#'+name,create:()=>({parse(v){
    if(typeof v!=='string'||!re.test(v))throw Error('Invalid WTC editor request')
    return v
  }})}})
const exchange={
  id:pkg+'#'+service+'/exchange',service,namespace:service,method:'exchange',
  invocation:{kind:'direct'},parameters:[
    arg('sessionId',/^[^\s\x00-\x1f]{1,320}$/),
    arg('clientId',/^[0-9a-f-]{36}$/),
    arg('operation',/^(poll|keep|submit|cancel|occupied)$/),
    arg('nonce',/^(?:[0-9a-f-]{36})?$/)
  ],result:{mode:'src-json'}
}
export function apply(ctx){
  const sessions=new Map()
  ctx.provide(service,{
    get typertRemote(){return {service:this,serviceKey:service,namespace:service}},
    bind(id,handler){
      sessions.set(id,handler)
      return ()=>{if(sessions.get(id)===handler)sessions.delete(id)}
    },
    exchange(sessionId,clientId,operation,nonce){
      const handler=sessions.get(sessionId)
      if(handler)return handler(clientId,operation,nonce)
      return {type:'idle'}
    }
  })
  ctx.typert.register({package:pkg,face:'host',model:{},schemas:[],invocations:[exchange]})
  ctx.on('dispose',()=>sessions.clear())
}
