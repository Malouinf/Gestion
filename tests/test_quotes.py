"""Fictitious quote identities in isolated databases; no real offers or sending."""
import copy,tempfile,unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch
from core import Store
from test_core import SEED
import quotes

def test_profile():
 siren='000000018';prefix=siren+'0000';siret=next(prefix+str(i) for i in range(10) if quotes.identifier(prefix+str(i),14))
 return dict(legal_name='EXEMPLE FICTIF - PRESTATAIRE TEST',trade_name='Devma TEST',entity='EI',legal_form='',capital='',address='1 rue Fictive - identité de test',postcode='75001',city='Paris',country='FR',siren=siren,siret=siret,registration='RNE - FICTIF POUR TESTS UNIQUEMENT',email='test@example.org',phone='0100000000',vat_mode='franchise',vat_number='',insurance='',registered=True,confirmed=True)

class QuoteTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/'quotes.sqlite3';self.s=Store(self.path,copy.deepcopy(SEED))
 def tearDown(self):self.tmp.cleanup()
 def ready(self,template='vitrine'):
  quotes.save_profile(self.s,test_profile());q=quotes.create(self.s,1,template)
  d=q['data'];d['customer'].update(name='CLIENT FICTIF - TEST',address='2 rue de Test',postcode='75002',city='Paris',country='FR',email='client@example.org')
  d.update(conclusion_mode='remote',context_confirmed=True,project_terms_confirmed=True,delivery='Livraison sous 15 jours ouvrés après réception des éléments et acompte convenu.',ip_assets='Maquettes originales et code spécifique du site décrits dans les lignes de création.',data_processing='none')
  return quotes.save(self.s,q['id'],d,q['version'])
 def test_user_not_registered_can_only_prepare_a_draft(self):
  q=quotes.create(self.s,1,'artisan');self.assertTrue(q['checks']['errors'])
  with self.assertRaises(ValueError):quotes.issue(self.s,q['id'],q['version'])
  body,name=quotes.pdf(self.s,q['id']);self.assertTrue(body.startswith(b'%PDF-'));self.assertTrue(name.startswith('BROUILLON'))
  with self.s.db() as c:self.assertEqual(c.execute('SELECT count(*) FROM quote_sequences').fetchone()[0],0)
  self.assertEqual(quotes.get(self.s,q['id'])['state'],'draft')
 def test_standard_offers_prefill_common_and_project_terms_without_confirming_them(self):
  for template in ('artisan','vitrine','cms'):
   q=quotes.create(self.s,template=template)
   self.assertTrue(all(q['data'][k] for k in quotes.COMMON_CONDITIONS))
   self.assertTrue(all(q['data'][k] for k in ('scope','deliverables','delivery','ip_assets')))
   self.assertFalse(q['data']['project_terms_confirmed']);self.assertEqual(q['data']['data_processing'],'assess');self.assertEqual(q['data']['dpa_terms'],'')
  custom=quotes.create(self.s,template='custom');self.assertEqual(custom['data']['scope'],'');self.assertEqual(custom['data']['ip_assets'],'')
 def test_exploitation_licence_excludes_private_sources_and_preserves_exceptions(self):
  for template in ('artisan','vitrine','cms'):
   q=quotes.create(self.s,template=template);document='\n'.join(title+'\n'+body for title,body in quotes.clauses(q['data']))
   self.assertIn('Licence d’exploitation et code source réservé',document)
   self.assertNotIn('cession non exclusive des droits',document)
   self.assertNotIn('Les sources, dépendances, informations de construction et accès convenus sont remis',document)
   self.assertIn('code source privé',q['data']['deliverables'])
   self.assertIn('dispositions légales impératives',document);self.assertIn('licence tierce',document)
   self.assertIn('HTML, CSS et JavaScript',document);self.assertIn('restent techniquement consultables',document)
 def test_common_conditions_are_persistent_and_only_copied_into_new_documents(self):
  draft=self.ready();issued=quotes.issue(self.s,draft['id'],draft['version']);before=quotes.pdf(self.s,issued['id'])[0]
  old_draft=quotes.create(self.s,template='artisan');preset=quotes.common_conditions(self.s);values=copy.deepcopy(preset['values']);values['revisions']+=' Condition particulière de test.'
  saved=quotes.save_common_conditions(self.s,values,preset['version']);new=quotes.create(self.s,template='artisan')
  self.assertEqual(new['data']['revisions'],values['revisions']);self.assertNotEqual(quotes.get(self.s,old_draft['id'])['data']['revisions'],values['revisions'])
  self.assertEqual(before,quotes.pdf(self.s,issued['id'])[0]);self.assertEqual(quotes.common_conditions(Store(self.path)),saved)
 def test_common_conditions_reject_stale_or_incomplete_updates(self):
  preset=quotes.common_conditions(self.s);values=copy.deepcopy(preset['values']);values['revisions']=''
  with self.assertRaises(ValueError):quotes.save_common_conditions(self.s,values,preset['version'])
  quotes.save_common_conditions(self.s,preset['values'],preset['version'])
  with self.assertRaises(ValueError):quotes.save_common_conditions(self.s,preset['values'],preset['version'])
 def test_prefilled_project_terms_still_require_mission_confirmation(self):
  q=self.ready();d=q['data'];d['project_terms_confirmed']=False;q=quotes.save(self.s,q['id'],d,q['version'])
  with self.assertRaises(ValueError):quotes.issue(self.s,q['id'],q['version'])
 def test_totals_round_per_line_and_exclude_optional_lines(self):
  d={**quotes.DEFAULTS,'vat_mode':'standard','customer':{},'discount_percent':'5','items':[dict(label='Travail',quantity='3',unit='heure',unit_price='19.99',discount_percent='10'),dict(label='Option',quantity='1',unit='forfait',unit_price='100',optional=True)]}
  t=quotes.totals(d);self.assertEqual(t['total_ht'],'51.27');self.assertEqual(t['vat'],'10.25');self.assertEqual(t['total_ttc'],'61.52');self.assertEqual(t['advance'],'24.61');self.assertEqual(t['balance'],'36.91');self.assertEqual(t['options_ht'],'95.00')
 def test_unknown_vat_is_not_presented_as_a_zero_tax_total(self):
  q=quotes.create(self.s,1,'vitrine');self.assertEqual(q['totals']['total_ht'],'1490.00');self.assertIsNone(q['totals']['total_ttc'])
 def test_long_item_description_can_flow_across_pdf_pages(self):
  q=quotes.create(self.s,1,'artisan');d=q['data'];d['items'][0]['detail']=('Livrable détaillé avec validation et transmission. '*90)[:4000]
  q=quotes.save(self.s,q['id'],d,q['version']);body,name=quotes.pdf(self.s,q['id']);self.assertTrue(body.startswith(b'%PDF-'));self.assertGreater(len(body),20000)
 def test_franchise_and_standard_vat_and_profile_mismatch(self):
  q=self.ready();self.assertEqual(q['totals']['vat'],'0.00');self.assertEqual(q['totals']['total_ttc'],'1490.00')
  p=test_profile();p.update(vat_mode='standard',vat_number='FR00'+p['siren']);quotes.save_profile(self.s,p)
  with self.assertRaises(ValueError):quotes.issue(self.s,q['id'],q['version'])
  d=q['data'];d['vat_mode']='standard';q=quotes.save(self.s,q['id'],d,q['version']);self.assertEqual(q['totals']['vat'],'298.00');self.assertEqual(q['totals']['total_ttc'],'1788.00')
 def test_issued_document_is_numbered_once_and_pdf_is_frozen(self):
  q=self.ready();issued=quotes.issue(self.s,q['id'],q['version']);again=quotes.issue(self.s,q['id'],q['version'])
  self.assertEqual(issued['number'],again['number']);self.assertEqual(issued['pdf_sha256'],again['pdf_sha256'])
  before,name=quotes.pdf(self.s,q['id']);p=test_profile();p['address']='Autre adresse de test';quotes.save_profile(self.s,p)
  self.assertEqual(before,quotes.pdf(self.s,q['id'])[0]);self.assertNotEqual(quotes.get(self.s,q['id'])['supplier']['address'],p['address'])
  with self.assertRaises(ValueError):quotes.save(self.s,q['id'],q['data'],issued['version'])
  self.assertTrue(name.startswith('DEV-'));self.assertEqual(self.s.history(),[])
 def test_generation_failure_rolls_back_number_and_state(self):
  q=self.ready()
  with patch('quotes.pdf_bytes',side_effect=ValueError('PDF failure')):
   with self.assertRaises(ValueError):quotes.issue(self.s,q['id'],q['version'])
  self.assertIsNone(quotes.get(self.s,q['id'])['number'])
  with self.s.db() as c:self.assertEqual(c.execute('SELECT count(*) FROM quote_sequences').fetchone()[0],0)
 def test_optimistic_version_prevents_overwriting_another_edit(self):
  q=self.ready();quotes.save(self.s,q['id'],q['data'],q['version'])
  with self.assertRaises(ValueError):quotes.save(self.s,q['id'],q['data'],q['version'])
 def test_contexts_requiring_adaptation_are_blocked(self):
  q=self.ready()
  for changes in [dict(client_kind='consumer'),dict(client_kind='protected'),dict(conclusion_mode='offpremises'),dict(acceptance=''),dict(maintenance=''),dict(data_processing='processor',dpa_terms='Incomplete')]:
   d=copy.deepcopy(q['data']);d.update(changes);saved=quotes.save(self.s,q['id'],d,quotes.get(self.s,q['id'])['version'])
   with self.assertRaises(ValueError):quotes.issue(self.s,q['id'],saved['version'])
  d=copy.deepcopy(q['data']);d['customer']['country']='BE';saved=quotes.save(self.s,q['id'],d,quotes.get(self.s,q['id'])['version'])
  with self.assertRaises(ValueError):quotes.issue(self.s,q['id'],saved['version'])
 def test_acceptance_requires_actual_reference_and_cannot_be_unilaterally_cancelled(self):
  q=self.ready();q=quotes.issue(self.s,q['id'],q['version'])
  with self.assertRaises(ValueError):quotes.decide(self.s,q['id'],'accepted',dict(date=quotes.today().isoformat(),name='Test',proof=''))
  accepted=quotes.decide(self.s,q['id'],'accepted',dict(date=quotes.today().isoformat(),name='SIGNATAIRE FICTIF',proof='TEST ONLY - simulated signed copy reference'))
  self.assertEqual(accepted['state'],'accepted');self.assertEqual(self.s.history(),[])
  with self.assertRaises(ValueError):quotes.decide(self.s,q['id'],'cancelled',dict(date=quotes.today().isoformat(),proof='Cannot cancel'))
  with self.assertRaises(ValueError):quotes.create(self.s,parent=q['id'])
 def test_revision_creates_new_draft_without_rewriting_original(self):
  q=self.ready();q=quotes.issue(self.s,q['id'],q['version']);old=quotes.pdf(self.s,q['id'])[0];new=quotes.create(self.s,parent=q['id'])
  self.assertEqual(new['state'],'draft');self.assertFalse(new['data']['project_terms_confirmed']);self.assertIsNone(new['number']);self.assertEqual(new['parent'],q['id']);self.assertEqual(old,quotes.pdf(self.s,q['id'])[0])
 def test_two_process_stores_cannot_reuse_a_number(self):
  one=self.ready();two=quotes.create(self.s,parent=one['id']);d=two['data'];d['project_terms_confirmed']=True;two=quotes.save(self.s,two['id'],d,two['version']);stores=[Store(self.path),Store(self.path)]
  with ThreadPoolExecutor(max_workers=2) as pool:issued=list(pool.map(lambda args:quotes.issue(*args),[(stores[0],one['id'],one['version']),(stores[1],two['id'],two['version'])]))
  self.assertNotEqual(issued[0]['number'],issued[1]['number'])
 def test_drafts_do_not_become_emitted_quotes_or_revenue(self):
  q=quotes.create(self.s,1,'artisan');snap=self.s.snapshot();self.assertEqual(snap['dashboard']['quotes'],0);self.assertEqual(snap['dashboard']['quote_drafts'],1);self.assertEqual(self.s.get(1)['statut'],'À qualifier')

if __name__=='__main__':unittest.main()
