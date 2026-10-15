import concurrent.futures,copy,io,json,sqlite3,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
from core import Store
import clients as C
from test_core import SEED
import test_http as HTTP
class ClientTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/'crm.sqlite3';self.s=Store(self.path,copy.deepcopy(SEED));self.q=C.create(self.s,{'name':'Atelier fictif QA','email':'qa@example.org','notes':'Privé'})
 def tearDown(self):self.tmp.cleanup()
 def invite(self):return C.invite_create(self.s,self.q['id'],'local')
 def call(self,i,action='submit',**extra):return C.intake(self.s,{'action':action,'id':i['id'],'code':i['code'],'data':{'name':'Coordonnées corrigées','email':'client@example.org'},**extra})
 def test_crud_independent_and_persisted(self):
  self.assertEqual(len(self.s.rows()),len(SEED));self.assertEqual(self.s.history(),[])
  q=C.save(self.s,self.q['id'],{**self.q['data'],'city':'Paris'},1);self.assertEqual(q['version'],2)
  with self.assertRaises(ValueError):C.save(self.s,q['id'],q['data'],1)
  self.assertEqual(C.get(Store(self.path),q['id'])['data']['city'],'Paris')
 def test_invalid_fields_and_formats(self):
  for d in ({'name':''},{'name':'A','email':'broken'},{'name':'A','country':'France'},{'name':'A','statut':'Gagné'},{'name':'A','website':'javascript:alert(1)'},{'name':'A','siren':'123'},{'name':'A','siret':'12345678900001','siren':'987654321'}):
   with self.subTest(data=d),self.assertRaises(ValueError):C.create(self.s,d)
 def test_delete_restore_revokes_and_keeps_prospects(self):
  i=self.invite();C.remove(self.s,self.q['id'],1)
  with self.assertRaises(ValueError):C.get(self.s,self.q['id'])
  with self.assertRaises(ValueError):self.call(i)
  q=C.restore(self.s,self.q['id']);self.assertEqual(q['version'],3);self.assertEqual(len(self.s.rows()),len(SEED))
  with self.assertRaises(ValueError):self.call(i)
 def test_stale_delete_does_not_revoke(self):
  i=self.invite();q=C.save(self.s,self.q['id'],self.q['data'],1)
  with self.assertRaises(ValueError):C.remove(self.s,q['id'],1)
  self.assertTrue(self.call(i,'check')['ok'])
 def test_won_import_is_idempotent_no_resurrection(self):
  self.s.save_prospect(1,{'statut':'Gagné'});linked=[q for q in C.snapshot(self.s)['rows'] if q['prospect_id']==1][0]
  C.remove(self.s,linked['id'],linked['version']);s2=Store(self.path)
  self.s.save_prospect(1,{'statut':'Gagné'});rows=[q for q in C.snapshot(s2)['rows'] if q['prospect_id']==1]
  self.assertEqual(len(rows),1);self.assertTrue(rows[0]['deleted_at'])
 def test_code_is_never_persisted_or_in_snapshot(self):
  i=self.invite();snap=json.dumps(self.s.snapshot());self.assertNotIn(i['code'],snap)
  with self.s.db() as c:r=c.execute('SELECT * FROM client_invites').fetchone();self.assertNotIn(i['code'],str(dict(r)));self.assertNotIn(C.normalize_code(i['code']),str(dict(r)))
  self.assertNotIn(i['code'],self.s.backup().decode('latin1'))
 def test_unknown_and_wrong_codes_cannot_submit(self):
  i=self.invite()
  with self.assertRaises(ValueError):self.call({**i,'code':'wrong'})
  with self.assertRaises(ValueError):self.call({**i,'id':'a'*32})
  self.assertEqual(C.snapshot(self.s)['submissions'],[])
 def test_five_wrong_codes_lock_is_committed(self):
  i=self.invite()
  for n in range(5):
   with self.assertRaises(ValueError):self.call({**i,'code':'wrong'})
  with self.assertRaises(ValueError):self.call(i)
  with patch.object(C,'clock',return_value=i['expires']-6*86400):self.assertTrue(self.call(i,'check')['ok'])
 def test_rate_limit_commits_across_requests(self):
  i=self.invite()
  for n in range(30):self.call(i,'check')
  with self.assertRaisesRegex(ValueError,'Trop d’essais'):self.call(i,'check')
 def test_expiry_and_remote_not_available_locally(self):
  i=self.invite()
  with patch.object(C,'clock',return_value=i['expires']),self.assertRaises(ValueError):self.call(i)
  with self.assertRaises(ValueError):C.invite_create(self.s,self.q['id'],'remote')
  with self.s.db() as c:c.execute("UPDATE client_invites SET mode='remote' WHERE id=?",(i['id'],))
  with self.assertRaises(ValueError):self.call(i)
 def test_single_use_and_manual_review(self):
  i=self.invite();self.call(i,'check');self.call(i)
  with self.assertRaises(ValueError):self.call(i)
  self.assertEqual(C.get(self.s,self.q['id'])['data']['name'],'Atelier fictif QA')
  r=C.snapshot(self.s)['submissions'][0];C.review(self.s,r['id'],'accept',1);q=C.get(self.s,self.q['id']);self.assertEqual(q['data']['name'],'Coordonnées corrigées');self.assertEqual(q['data']['notes'],'Privé')
  with self.assertRaises(ValueError):C.review(self.s,r['id'],'accept',2)
 def test_invalid_submission_does_not_consume_invite(self):
  i=self.invite()
  for data in ({'name':'QA','email':'x'},{'name':'QA','email':'qa@example.org','notes':'attack'},{'name':'QA','email':'qa@example.org','montant':'999'}):
   with self.assertRaises(ValueError):self.call(i,data=data)
  self.assertTrue(self.call(i)['ok'])
 def test_review_optimistic_lock_and_rejection(self):
  i=self.invite();self.call(i);r=C.snapshot(self.s)['submissions'][0];C.save(self.s,self.q['id'],self.q['data'],1)
  with self.assertRaises(ValueError):C.review(self.s,r['id'],'accept',1)
  self.assertEqual(len(C.snapshot(self.s)['submissions']),1);C.review(self.s,r['id'],'reject');self.assertEqual(C.snapshot(self.s)['submissions'],[])
 def test_empty_incoming_fields_do_not_erase_existing(self):
  i=self.invite();self.call(i);r=C.snapshot(self.s)['submissions'][0];C.review(self.s,r['id'],'accept',1);self.assertEqual(C.get(self.s,self.q['id'])['data']['notes'],'Privé')
 def test_new_invitation_revokes_previous(self):
  first=self.invite();second=self.invite()
  with self.assertRaises(ValueError):self.call(first)
  self.assertTrue(self.call(second,'check')['ok'])
 def test_concurrent_submit_across_connections_only_once(self):
  i=self.invite();other=Store(self.path)
  def submit(s):
   try:return C.intake(s,{'action':'submit','id':i['id'],'code':i['code'],'data':{'name':'QA','email':'qa@example.org'}})['ok']
   except ValueError:return False
  with concurrent.futures.ThreadPoolExecutor(2) as ex:r=list(ex.map(submit,[self.s,other]))
  self.assertEqual(r.count(True),1);self.assertEqual(len(C.snapshot(self.s)['submissions']),1)
 def test_bundle_private_config_and_no_secret_export(self):
  blob=C.prepare_bundle(self.s,'https://devma.fr/fiche-client','Identité fictive QA',True)
  with zipfile.ZipFile(io.BytesIO(blob)) as z:
   self.assertIn('devma-client-private/config.php',z.namelist());self.assertIn('devma-client-private/purge.php',z.namelist());self.assertIn('public_html/fiche-client/api.php',z.namelist());self.assertFalse(any('/config.php' in n and n.startswith('public_html/') for n in z.namelist()))
  cfg=C.private_config(self.s);self.assertEqual(C.config_path(self.s).stat().st_mode&0o777,0o600);self.assertNotIn(cfg['key'],json.dumps(self.s.snapshot()));self.assertNotIn(cfg['key'].encode(),self.s.backup())
 def test_bundle_refuses_unknown_identity_or_other_hosts(self):
  for url in ['http://devma.fr/fiche-client','https://devma.fr.evil.org/fiche-client','https://evil.org/fiche-client','https://devma.fr:999/fiche-client','https://devma.fr/fiche-client?q=1','https://user:pass@devma.fr/fiche-client']:
   with self.subTest(url=url),self.assertRaises(ValueError):C.prepare_bundle(self.s,url,'QA',True)
  with self.assertRaises(ValueError):C.prepare_bundle(self.s,'https://devma.fr/fiche-client','',True)
  with self.assertRaises(ValueError):C.prepare_bundle(self.s,'https://devma.fr/fiche-client','Vrai responsable',False)
 def test_sync_commits_before_ack_and_is_idempotent(self):
  C.prepare_bundle(self.s,'https://devma.fr/fiche-client','Identité QA',True);cfg=C.private_config(self.s);cfg['connected']=True;C.write_config(self.s,cfg)
  with patch.object(C,'remote',return_value={'ok':True,'schema':C.SCHEMA}):i=C.invite_create(self.s,self.q['id'],'remote')
  response={'id':'a'*32,'invite':i['id'],'data':{'name':'QA reçue','email':'qa@example.org'}}
  def remote(cfg,action,**kw):
   if action=='submissions':return {'submissions':[response]}
   if action=='ack':self.assertEqual(len(C.snapshot(Store(self.path))['submissions']),1);raise ValueError('Coupure simulée')
  with patch.object(C,'remote',side_effect=remote),self.assertRaises(ValueError):C.sync(self.s)
  with patch.object(C,'remote',side_effect=lambda cfg,action,**kw:{'submissions':[response]} if action=='submissions' else {'ok':True}):self.assertEqual(C.sync(self.s)['received'],0)
  self.assertEqual(len(C.snapshot(self.s)['submissions']),1)
class ClientHttpTests(unittest.TestCase):
 setUpClass=classmethod(HTTP.HttpTests.setUpClass.__func__)
 tearDownClass=classmethod(HTTP.HttpTests.tearDownClass.__func__)
 req=HTTP.HttpTests.req
 def test_client_admin_and_local_public_form_security(self):
  body={'data':{'name':'Client HTTP QA'}}
  self.assertEqual(self.req('/api/clients/create',body,headers={'X-Devma-Token':'wrong'})[0],403)
  code,b,_=self.req('/api/clients/create',body);self.assertEqual(code,200);q=json.loads(b)
  code,b,_=self.req('/api/clients/invite',{'id':q['id'],'mode':'local'});self.assertEqual(code,200);i=json.loads(b)
  request={'action':'check','id':i['id'],'code':i['code']}
  self.assertEqual(self.req('/fiche-client/api.php',request,headers={'X-Devma-Token':''})[0],200)
  self.assertEqual(self.req('/fiche-client/api.php',request,headers={'Origin':'https://evil.example'})[0],403)
  self.assertEqual(self.req('/fiche-client/api.php',{'action':'health'},headers={'X-Devma-Token':''})[0],400)
  for path in ['/devma-client-private/config.php','/data/client-portal-secret.json','/hostinger-portal/api.php','/fiche-client/config.php','/fiche-client/api.php']:
   self.assertEqual(self.req(path)[0],404)
  for path in ['/fiche-client/','/fiche-client/form.js','/fiche-client/form.css','/clients.js']:self.assertEqual(self.req(path)[0],200)
