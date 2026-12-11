"""Diagnostics print only fixed classifications, approved model identifiers, or HTTP status codes."""
import sys,os,json,http.client
from pathlib import Path
if sys.argv[1]=='--models':
 c=http.client.HTTPSConnection('api.deepseek.com',timeout=30)
 try:
  c.request('GET','/models',headers={'Authorization':'Bearer '+os.environ['DEEPSEEK_API_KEY']});h=c.getresponse()
  print('DeepSeek model inventory HTTP',h.status)
  if h.status!=200:sys.exit(1)
  known={'deepseek-flash','deepseek-v4-flash','deepseek-v4-pro','deepseek-chat','deepseek-reasoner'}
  ids={s.get('id') for s in json.loads(h.read())['data']}
  print('Recognized model IDs:',sorted(known&ids))
  if 'deepseek-flash' not in ids:sys.exit('Requested multimodal model ID is absent.')
 finally:c.close()
else:
 s=Path(sys.argv[1]).read_text(errors='replace').lower()
 for k,group in {'CI licensing context':('license','licensing','batch token'),'MATLAB not found':('matlab not found','cannot find matlab','not in path'),'undefined function':('unrecognized function','undefined function'),'missing directory':('no such file','not found'),'permission':('permission denied',),'worker assertion':('assertion failed','error using assert'),'network':('network','connection','http'),'runtime exception':('error in cip_worker',)}.items():
  if any(w in s for w in group):print('Startup diagnostic:',k)
