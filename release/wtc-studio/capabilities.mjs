// The camera controller owns timing and text. The assistant sees only the
// capability of the current workspace, fixed for the duration of a request.
export function workspaceAction(t) {
  if (!t.native) return 'examples'
  if (!t.checked) return 'check'
  if (!t.job) return 'configure'
  if (!t.figure) return 'analysis'
  if (t.selection && !t.picked) return 'points'
  if (t.picked && !t.finalFigure) return 'restyle'
  if (t.finalFigure) return 'literature'
  throw Error('No active Acycle operation')
}

const entries = [
  ['examples', 'acycle_examples', '读取 Acycle 自带样例，在指定年龄范围内返回原始采样数据的摘要和可嵌入聊天的曲线图。'],
  ['check', 'acycle_methods', '查找适合比较当前两条序列的 Acycle 方法，检查采样和数据质量。只读。'],
  ['configure', 'acycle_configure', '按用户选定的采样间隔准备输入并打开 Acycle 参数窗。返回实际设置和可用控件，不启动计算。'],
  ['analysis', 'acycle_analysis', '处理当前 Acycle 分析。run 在用户明确要求执行时用当前参数计算，已有结果时直接读取。read 仅读取已有结果。'],
  ['points', 'acycle_points', '读取当前图件中用户已经选中的数据点及其邻域统计和图像。'],
  ['restyle', 'acycle_display', '应用用户要求的显示修改，返回新图和导出文件。保留原分析数据。']
]
export function registerWorkspace(ctx, current, run, render) {
  for (const [action, name, description] of entries) {
    const parameters = {type:'object',additionalProperties:false,properties:{}}
    if (action === 'analysis') {
      parameters.properties.operation = {type:'string',enum:['read','run']}
      parameters.required = ['operation']
    }
    ctx.tools.register({name,description,parameters,
      output:{schema:{type:'object',additionalProperties:true},render},
      async execute(args,exec) {
        const t = current(exec.agent)
        if (!t || t.active !== action) throw Error('当前工作区状态已改变。')
        if (action === 'analysis' && !['run','read'].includes(args.operation))
          throw Error('缺少有效的分析操作。')
        // Reading a pending form is harmless and must not consume a later,
        // explicit run request in the same exchange.
        if (t.task && action === 'analysis' && args.operation === 'run') {
          const previous = t.task
          const result = await previous
          if (result?.stage === 'awaiting_review' && t.task === previous) t.task = null
        }
        t.task ??= run(t,exec,action,args)
        return await t.task
      }
    }, {when: ({agent}) => current(agent)?.active === action})
  }
}

export async function obtainAnalysis(job, operation, call) {
  const state = await call({action:'inspect',_review_id:job})
  if (state.stage === 'review_closed') throw Error('参数窗口已经关闭。')
  if (state.stage === 'already_executed') {
    if (state.analysis_id !== job) throw Error('已完成的分析与当前窗口不匹配。')
    return call({action:'collect',_review_id:job})
  }
  if (state.stage !== 'awaiting_review' || state.review_id !== job || state.computed)
    throw Error('当前参数窗口不可用。')
  if (operation === 'read') return {stage:state.stage,computed:false,current:state.current}
  if (operation !== 'run') throw Error('需要用户确认后才能执行。')
  if (state.validation_error) throw Error(state.validation_error)
  // The bridge re-checks the identity and completion file under lock. A
  // simultaneous click on the native button must never start a second run.
  return call({action:'execute',show_result:true,_review_id:job})
}
