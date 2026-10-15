import copy,json,smtplib,sys,tempfile,unittest
from datetime import datetime,timedelta,timezone
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core import Store,Problem
SEED=[{'id':i,'entreprise':f'Entreprise test {i}','metier':'Peinture','zone':'France','source':'https://example.org/','observation':'Activité de peinture présentée.','angle':'Présenter les prestations.','statut':'À qualifier','opposition':False,'historique':[]} for i in [1,2,3]]
class CoreTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.path=Path(self.temp.name)/'test.sqlite3';self.s=Store(self.path,copy.deepcopy(SEED));self.s.set_settings(dict(signature='Identité test',privacy='Information test sur les données.'));self.s.credentials={'sender':'contact@devma.fr','host':'smtp.hostinger.com','password':'not-real','provider':'hostinger'}
 def tearDown(self):self.temp.cleanup()
 def ready(self,id=1,email=None):
  self.s.save_prospect(id,dict(email=email or f'contact{id}@example.org',email_source='https://example.org/contact',email_checked='2026-10-14',permission='sollicité',permission_note='Demande explicite fictive de test'))
  self.s.prepare([id],'initial')
 def batch(self,ids=[1],kind='initial'):
  preview=self.s.preview(ids,kind);return self.s.create_batch(ids,kind,preview['digest'])
 def test_unqualified_seed_cannot_send(self):
  self.s.prepare([1],'initial')
  with self.assertRaises(Problem):self.batch()
 def test_individual_delivery_and_double_click_dedup(self):
  self.ready();preview=self.s.preview([1],'initial');bid=self.batch();sent=[]
  with self.assertRaises(Problem):self.s.create_batch([1],'initial',preview['digest'])
  self.s.process_batch(bid,lambda x:sent.append(x),False);self.s.process_batch(bid,lambda x:sent.append(x),False)
  self.assertEqual(len(sent),1);self.assertEqual(self.s.history()[0]['state'],'accepted');self.assertEqual(self.s.get(1)['statut'],'Contacté')
 def test_same_address_cannot_be_selected_twice(self):
  self.ready(1,'same@example.org');self.ready(2,'same@example.org')
  self.assertTrue(self.s.preview([1,2],'initial')['items'][1]['reasons'])
  with self.assertRaises(Problem):self.batch([1,2])
 def test_cross_company_opposition_blocks_queue(self):
  self.ready();self.ready(2,'contact1@example.org');bid=self.batch();self.s.save_prospect(2,{'opposition':True});sent=[]
  self.s.process_batch(bid,lambda x:sent.append(x),False);self.assertEqual(sent,[]);self.assertEqual(self.s.history()[0]['state'],'cancelled')
 def test_reply_before_worker_blocks_followup(self):
  self.ready();bid=self.batch();self.s.save_prospect(1,{'replied':True});sent=[];self.s.process_batch(bid,lambda x:sent.append(x),False);self.assertEqual(sent,[])
 def test_followup_requires_previous_send_and_delay(self):
  self.ready();self.s.prepare([1],'relance1');self.assertTrue(self.s.preview([1],'relance1')['items'][0]['reasons'])
  bid=self.batch();self.s.process_batch(bid,lambda x:None,False);self.assertTrue(self.s.preview([1],'relance1')['items'][0]['reasons'])
  with self.s.db() as c:c.execute('UPDATE deliveries SET sent=?',((datetime.now(timezone.utc)-timedelta(days=8)).isoformat(),))
  self.assertEqual(self.s.preview([1],'relance1')['items'][0]['reasons'],[])
 def test_uncertain_send_halts_remaining_without_retry(self):
  self.ready(1);self.ready(2);bid=self.batch([1,2]);sent=[]
  def fail(x):sent.append(x);raise TimeoutError('may have been accepted')
  self.s.process_batch(bid,fail,False);self.assertEqual(len(sent),1)
  self.assertEqual({h['state'] for h in self.s.history()},{'incertain','cancelled'})
  self.assertTrue(self.s.preview([1],'initial')['items'][0]['reasons'])
 def test_changed_content_invalidates_preview(self):
  self.ready();p=self.s.preview([1],'initial');self.s.write_draft(1,'initial','Objet modifié','Corps modifié')
  with self.assertRaises(Problem):self.s.create_batch([1],'initial',p['digest'])
 def test_new_header_injection_rejected(self):
  with self.assertRaises(Problem):self.s.write_draft(1,'initial','Objet\r\nBcc: victim@example.org','Corps')
  with self.assertRaises(Problem):self.s.set_settings({'name':'Sender\nCc: victim'})
  with self.assertRaises(Problem):self.s.save_prospect(1,{'email':'a@example.org,b@example.org'})
 def test_cli_store_does_not_cancel_live_batches(self):
  self.ready();bid=self.batch();other=Store(self.path)
  self.assertEqual(other.snapshot()['batches'][0]['state'],'queued')
  recovery=Store(self.path,recover=True);self.assertEqual(recovery.history()[0]['state'],'cancelled');self.assertEqual(recovery.snapshot()['batches'][0]['state'],'interrompu')
 def test_crash_during_send_marks_uncertain(self):
  self.ready();bid=self.batch()
  with self.s.db() as c:c.execute("UPDATE deliveries SET state='sending'")
  recovered=Store(self.path,recover=True);self.assertEqual(recovered.history()[0]['state'],'incertain')
 def test_settings_locked_during_send(self):
  self.ready();self.batch()
  with self.assertRaises(Problem):self.s.set_settings({'sender':'other@example.org'})
 def test_cancel_preserves_no_send(self):
  self.ready();bid=self.batch();self.s.cancel(bid);sent=[];self.s.process_batch(bid,lambda x:sent.append(x),False);self.assertEqual(sent,[])
 def test_daily_limit_covers_queued_messages(self):
  self.s.set_settings({'daily_limit':1});self.ready(1);self.ready(2);self.batch([1])
  with self.assertRaises(Problem):self.batch([2])
 def test_message_single_recipient_and_tls(self):
  self.ready();bid=self.batch();item=self.s.history()[0]
  with patch('core.smtplib.SMTP_SSL') as mock:
   smtp=mock.return_value.__enter__.return_value;smtp.send_message.return_value={}
   self.s.deliver(item);kwargs=smtp.send_message.call_args.kwargs;msg=smtp.send_message.call_args.args[0]
   self.assertEqual(kwargs['to_addrs'],['contact1@example.org']);self.assertIsNone(msg['Cc']);self.assertIsNone(msg['Bcc']);self.assertIn('ne plus recevoir',msg.get_content());self.assertEqual(mock.call_args.args[1],465)
 def test_prepare_preserves_human_edits(self):
  self.ready();self.s.write_draft(1,'initial','Objet manuel','Texte manuel');self.s.prepare([1],'initial');self.assertEqual(self.s.drafts(1)[0]['body'],'Texte manuel')
 def test_invalid_email_evidence_rejected(self):
  with self.assertRaises(Problem):self.s.save_prospect(1,{'email_source':'javascript:alert(1)'})
  with self.assertRaises(Problem):self.s.save_prospect(1,{'email_checked':'not-a-date'})
 def test_sender_change_invalidates_existing_preview(self):
  self.ready();preview=self.s.preview([1],'initial');self.s.set_settings({'name':'Another name'})
  with self.assertRaises(Problem):self.s.create_batch([1],'initial',preview['digest'])
if __name__=='__main__':unittest.main()
