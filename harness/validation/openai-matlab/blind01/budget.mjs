// One Responses request is reserved for submitting the answer in the active SDK turn.
export const model = 'gpt-6.2-astra', effort = 'max'
export const limits = Object.freeze({lookup:48, science:16, other:32, requests:24})
const lookup = new Set(['acycle_catalog','acycle_menu_catalog','acycle_capabilities','skill'])
const other = new Set(['acycle_get_run','acycle_gui_events','acycle_gui_inspect','acycle_import_attachment','acycle_inspect','working_directory','present','read_image'])
export function countCalls(calls) {
  const counts={lookup:0,science:0,other:0}, seen=new Set()
  for(const x of calls){
    if(typeof x.name!=='string'||(x.id&&seen.has(x.id))) continue
    if(x.id)seen.add(x.id)
    const kind=lookup.has(x.name)?'lookup':other.has(x.name)?'other':x.name.startsWith('acycle_')?'science':'other'
    counts[kind]++
  }
  return counts
}
export function plan(body,state,number) {
  const prior=Array.isArray(body.input)?body.input.filter(x=>x.type==='function_call').map(x=>({id:x.call_id,name:x.name})):[]
  const counts=countCalls(prior)
  for(const k of Object.keys(counts)) counts[k]=Math.max(counts[k],state[k]||0)
  const reason=['lookup','science','other'].find(k=>counts[k]>=limits[k]) || (number>=limits.requests?'requests':null)
  return {body:reason?{...body,tool_choice:'none'}:body,counts,reason}
}
