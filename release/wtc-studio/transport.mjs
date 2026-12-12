import {spawn} from 'node:child_process'
import {join} from 'node:path'

export function bridge(cfg,args,signal){
 return new Promise((ok,bad)=>{
  const env=Object.fromEntries(Object.entries(process.env).filter(([k])=>/^(LANG|LANGUAGE|LC_ALL|LC_CTYPE|PATH|HOME|USER|LOGNAME|SHELL|TMPDIR|TMP|TEMP|DISPLAY|XAUTHORITY|MLM_LICENSE_FILE|LM_LICENSE_FILE|MATLAB_PREFDIR|MW_BATCH_LICENSING_ONLINE|__CF_USER_TEXT_ENCODING|XDG_RUNTIME_DIR|XDG_CONFIG_HOME|DBUS_SESSION_BUS_ADDRESS)$/.test(k)))
  const p=spawn(cfg.python,['-I',join(cfg.demoRoot,'demo.py')],{cwd:cfg.demoRoot,env,signal,stdio:['pipe','pipe','ignore']})
  let output=''
  p.on('error',bad);p.stdin.on('error',bad)
  p.stdout.setEncoding('utf8')
  p.stdout.on('data',b=>{output+=b;if(output.length>65536)p.kill()})
  p.on('close',code=>{
   let result;try{result=JSON.parse(output)}catch{return bad(new Error('Demo bridge failed. Run Check.command and inspect state/matlab-launch.log.'))}
   if(code||result.status!=='completed')return bad(new Error(result.message||'No WTC result'))
   ok(result)
  })
  p.stdin.end(JSON.stringify(args))
 })
}
