import copy,json,tempfile,unittest
from datetime import datetime,timedelta,timezone
from pathlib import Path
from unittest.mock import patch
from core import Store
from estimates import calculate
from test_core import SEED

class EstimateTests(unittest.TestCase):
 def test_internal_calculation_and_separate_maintenance(self):
  e=calculate({});self.assertEqual((e['price_min'],e['price_max']),(1200,1800));self.assertEqual(e['maintenance_monthly'],49)
  e=calculate(dict(extra_pages=2,features=['booking','accounts'],hourly_rate=60,direct_costs=99,maintenance=89))
  self.assertEqual((e['hours_min'],e['hours_max']),(44,76));self.assertEqual((e['price_min'],e['price_max']),(2740,4660))
 def test_invalid_values_and_duplicate_options_are_rejected(self):
  for c in [dict(project='unknown'),dict(extra_pages=-1),dict(extra_pages=True),dict(extra_pages=1.5),dict(features=['booking','booking']),dict(features=[{}]),dict(hourly_rate=float('nan')),dict(direct_costs=-10),dict(maintenance='Infinity'),dict(hourly_rate=0),dict(hourly_rate=50.001)]:
   with self.assertRaises(ValueError):calculate(c)

class HandoffTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/'handoff.sqlite3';self.s=Store(self.path,copy.deepcopy(SEED))
  self.s.set_settings(dict(signature='Identité de test',privacy='Information de test.'))
  self.s.credentials=dict(sender='contact@devma.fr',password='NEVER_EXPORT_THIS_SECRET',host='smtp.hostinger.com',provider='hostinger')
 def tearDown(self):self.tmp.cleanup()
 def ready(self,id=1,email=None):
  today=datetime.now(timezone.utc).date().isoformat()
  self.s.save_prospect(id,dict(email=email or f'contact{id}@example.org',email_checked=today,email_source='https://example.org/contact',permission='sollicité',permission_note='Preuve fictive réservée au test',brevo_origin='opt_in',brevo_consent_date=today))
 def test_save_estimates_is_atomic_and_not_a_quote_or_sale(self):
  with self.assertRaises(ValueError):self.s.save_estimates([1,999],{})
  self.assertNotIn('estimation',self.s.get(1))
  self.s.save_estimates([1,2],dict(project='landing'));reloaded=Store(self.path)
  self.assertEqual(reloaded.get(1)['estimation']['price_min'],600)
  self.assertEqual(reloaded.snapshot()['dashboard']['quotes'],0);self.assertEqual(self.s.history(),[])
 def test_export_is_selected_only_preserves_drafts_and_never_sends(self):
  self.ready();self.s.write_draft(1,'initial','Objet manuel','Texte manuel');self.s.save_estimates([1],{})
  self.s.save_prospect(2,dict(note='PRIVATE_UNSELECTED_NOTE'))
  with patch('core.smtplib.SMTP_SSL') as smtp:
   bundle=self.s.export_handoff([1]);smtp.assert_not_called()
  self.assertEqual([r['prospect']['id'] for r in bundle['recipients']],[1]);self.assertFalse(bundle['send_performed'])
  self.assertEqual(bundle['recipients'][0]['message']['subject'],'Objet manuel');self.assertEqual(bundle['recipients'][0]['estimate']['price_min'],1200)
  text=json.dumps(bundle);self.assertNotIn('NEVER_EXPORT_THIS_SECRET',text);self.assertNotIn('PRIVATE_UNSELECTED_NOTE',text)
  self.assertEqual(self.s.get(1)['statut'],'À qualifier');self.assertEqual(self.s.history(),[])
  self.assertEqual(Store(self.path).review_handoff(bundle)['locally_ready'],1)
  # A browser JSON download drops the .0 in integral numbers.
  wire=copy.deepcopy(bundle);estimate=wire['recipients'][0]['estimate']
  estimate['config'].update(hourly_rate=50,direct_costs=0,maintenance=49);estimate['maintenance_monthly']=49
  self.assertEqual(Store(self.path).review_handoff(json.loads(json.dumps(wire)))['locally_ready'],1)
 def test_public_source_is_not_mistaken_for_brevo_permission(self):
  self.ready();self.s.save_prospect(1,dict(brevo_origin='public_web'))
  bundle=self.s.export_handoff([1,2]);self.assertEqual(bundle['summary']['locally_ready'],0)
  self.assertTrue(any('copiée' in x for x in bundle['recipients'][0]['local_checks']['reasons']))
 def test_modified_file_or_unknown_registry_is_rejected(self):
  bundle=self.s.export_handoff([1]);changed=copy.deepcopy(bundle);changed['recipients'][0]['message']['body']='Changed'
  with self.assertRaises(ValueError):self.s.review_handoff(changed)
  changed=copy.deepcopy(bundle);changed['export_id']='not-here'
  with self.assertRaises(ValueError):self.s.review_handoff(changed)
 def test_later_response_or_changes_prevent_replay(self):
  self.ready();bundle=self.s.export_handoff([1]);self.s.save_prospect(1,dict(replied=True))
  review=self.s.review_handoff(bundle);self.assertEqual(review['locally_ready'],0);self.assertTrue(any('Réponse' in r for r in review['checks'][0]['reasons']))
  self.s.save_prospect(1,dict(replied=False,entreprise='Nouveau nom'))
  self.assertTrue(any('modifié' in r for r in self.s.review_handoff(bundle)['checks'][0]['reasons']))
 def test_stale_file_and_duplicate_address_are_blocked(self):
  self.ready(1,'same@example.org');self.ready(2,'same@example.org');bundle=self.s.export_handoff([1,2])
  self.assertEqual(bundle['summary']['locally_ready'],1)
  later=datetime.now(timezone.utc)+timedelta(days=8)
  with patch('handoff.datetime',wraps=datetime) as clock:
   clock.now.return_value=later;review=self.s.review_handoff(bundle)
  self.assertEqual(review['locally_ready'],0)
 def test_invalid_selection_rolls_back_export_and_preparation(self):
  for ids in ([],[1,1],[True],[1,999]):
   with self.assertRaises(ValueError):self.s.export_handoff(ids)
  self.assertEqual(self.s.drafts(),[])
  with self.s.db() as c:self.assertEqual(c.execute('SELECT count(*) FROM campaign_exports').fetchone()[0],0)

if __name__=='__main__':unittest.main()
