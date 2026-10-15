"""Loopback only; no SMTP connections or messages."""
import copy,json,sys,tempfile,threading,unittest,urllib.request,urllib.error
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core import Store
from server import make_server
from test_core import SEED
class HttpTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.tmp=tempfile.TemporaryDirectory();cls.store=Store(Path(cls.tmp.name)/'http.sqlite3',copy.deepcopy(SEED));cls.srv=make_server(0,cls.store)
  cls.base=f'http://127.0.0.1:{cls.srv.server_port}';cls.thread=threading.Thread(target=cls.srv.serve_forever,daemon=True);cls.thread.start()
 @classmethod
 def tearDownClass(cls):cls.srv.shutdown();cls.srv.server_close();cls.tmp.cleanup()
 def req(self,path,body=None,headers=None):
  h={'X-Devma-Token':self.srv.token,'Origin':self.base,'Content-Type':'application/json'};h.update(headers or {})
  r=urllib.request.Request(self.base+path,data=None if body is None else json.dumps(body).encode(),headers=h)
  try:
   with urllib.request.urlopen(r,timeout=5) as response:return response.status,response.read(),response.headers
  except urllib.error.HTTPError as e:
   try:return e.code,e.read(),e.headers
   finally:e.close()
 def test_requires_session_token(self):self.assertEqual(self.req('/api/state',headers={'X-Devma-Token':'wrong'})[0],403)
 def test_rejects_foreign_origin(self):self.assertEqual(self.req('/api/settings',{},headers={'Origin':'https://evil.example'})[0],403)
 def test_rejects_dns_rebinding_host(self):self.assertEqual(self.req('/api/session',headers={'Host':'evil.example'})[0],403)
 def test_protects_database_and_files(self):
  for path in ['/data/crm.sqlite3','/core.py','/../server.py']:self.assertEqual(self.req(path)[0],404)
 def test_backup_is_complete_without_password(self):
  code,data,_=self.req('/api/backup');self.assertEqual(code,200);self.assertTrue(data.startswith(b'SQLite format 3'))
  restored=Path(self.tmp.name)/'restored.sqlite3';restored.write_bytes(data);s=Store(restored);self.assertEqual(len(s.rows()),len(self.store.rows()))
 def test_create_and_edit_prospect_require_local_session(self):
  for headers in ({'X-Devma-Token':'wrong'},{'Origin':'https://evil.example'}):
   self.assertEqual(self.req('/api/prospects',{'entreprise':'Atelier HTTP'},headers=headers)[0],403)
  code,body,_=self.req('/api/prospects',{'entreprise':'Atelier HTTP','site':'https://example.org/'})
  self.assertEqual(code,201);p=json.loads(body);self.assertGreater(p['id'],3)
  code,body,_=self.req('/api/prospect',{'id':p['id'],'entreprise':'Atelier HTTP modifié','telephone':'01 00 00 00 00'})
  self.assertEqual(code,200);self.assertEqual(json.loads(body)['entreprise'],'Atelier HTTP modifié')
  code,body,_=self.req('/api/state');self.assertEqual(code,200)
  self.assertIn(p['id'],[x['id'] for x in json.loads(body)['prospects']]);self.assertEqual(self.store.history(),[])
 def test_no_send_without_configuration(self):
  code,body,_=self.req('/api/send',{'send':True,'ids':[1],'kind':'initial','digest':'bad'});self.assertEqual(code,400);self.assertEqual(self.store.history(),[])
 def test_estimation_and_handoff_do_not_send(self):
  code,body,_=self.req('/api/estimate',{'project':'landing'});self.assertEqual(code,200);self.assertEqual(json.loads(body)['price_min'],600)
  self.assertEqual(self.req('/api/estimates/save',{'ids':[1],'config':{'project':'landing'}})[0],200)
  self.assertEqual(self.req('/api/handoff',{'ids':[1]},headers={'Origin':'https://evil.example'})[0],403)
  code,body,_=self.req('/api/handoff',{'ids':[1]});self.assertEqual(code,200);bundle=json.loads(body)
  self.assertFalse(bundle['send_performed']);self.assertEqual(bundle['summary']['selected'],1)
  code,body,_=self.req('/api/handoff/review',{'bundle':bundle});self.assertEqual(code,200);self.assertFalse(json.loads(body)['send_performed'])
  self.assertEqual(self.store.history(),[])
 def test_quotes_draft_pdf_and_emission_guard(self):
  code,body,_=self.req('/api/quotes/create',{'prospect':1,'template':'artisan'});self.assertEqual(code,200);q=json.loads(body)
  code,pdf,headers=self.req('/api/quotes/pdf?id='+q['id']);self.assertEqual(code,200);self.assertEqual(headers['Content-Type'],'application/pdf');self.assertTrue(pdf.startswith(b'%PDF-'));self.assertIn('BROUILLON',headers['Content-Disposition'])
  self.assertEqual(self.req('/api/quotes/pdf?id='+q['id'],headers={'X-Devma-Token':'bad'})[0],403)
  self.assertEqual(self.req('/api/quotes/issue',{'id':q['id'],'version':q['version']})[0],400)
  self.assertEqual(self.store.history(),[])
 def test_common_quote_conditions_require_session_and_origin(self):
  from quotes import common_conditions
  preset=common_conditions(self.store);body={'values':preset['values'],'version':preset['version']}
  self.assertEqual(self.req('/api/quotes/conditions',body,headers={'X-Devma-Token':'wrong'})[0],403)
  self.assertEqual(self.req('/api/quotes/conditions',body,headers={'Origin':'https://evil.example'})[0],403)
  self.assertEqual(self.req('/api/quotes/conditions',body)[0],200)
  self.assertEqual(self.req('/api/quotes/conditions',body)[0],400)
 def test_import_rolls_back_on_bad_second_row(self):
  before=self.store.get(1)['statut'];code,_,_=self.req('/api/import',{'prospects':[{'id':1,'statut':'Contacté'},{'id':999,'statut':'Contacté'}]});self.assertEqual(code,400);self.assertEqual(self.store.get(1)['statut'],before)
 def test_import_preserves_opposition(self):
  self.store.save_prospect(2,{'opposition':True});code,_,_=self.req('/api/import',{'prospects':[{'id':2,'opposition':False,'statut':'À qualifier','historique':[]}]});self.assertEqual(code,200);self.assertTrue(self.store.get(2)['opposition'])
 def test_security_headers(self):
  code,_,h=self.req('/');self.assertEqual(code,200);self.assertIn("frame-ancestors 'none'",h['Content-Security-Policy']);self.assertIsNone(h.get('Access-Control-Allow-Origin'))
if __name__=='__main__':unittest.main()
