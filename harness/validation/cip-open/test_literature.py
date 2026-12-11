from unittest.mock import patch
import literature as lib
def test_desk():
 h='https://science.example.org/p1'
 def backend(action, data, key, ev):
  if action=='search':return {'results':[{'title':'Method', 'url':h,'snippet':'Cycles in sediment.'},{'url':'http://127.0.0.1/a'}]}
  assert data=={'url':h}
  return {'content':'preface '*1000+'ABSTRACT a reference to 41 kyr'}
 rec={};d=lib.Desk(rec)
 with patch.object(lib,'fetch_api',backend):
  s=d.call('literature_search',{'query':'some method'},'dummy-credential');assert len(s['results'])==1
  assert d.call('read_source',{'source_id':'https://bad.example'},'dummy-credential')['rejected']
  f=d.call('read_source',{'source_id':'L01','focus':'reference'},'dummy-credential');last=rec['web_events'][-1]
  assert '41 kyr' in f['page_excerpt'] and last['passage_sha256']==lib.digest(f['page_excerpt']) and 'page_excerpt' not in last
  for _ in range(2): d.call('literature_search',{'query':'some method'},'dummy-credential')
  assert d.call('literature_search',{'query':'some method'},'dummy-credential')['rejected']
 print('Literature provenance, independent quotas and passage receipts passed.')
