"""Prospect creation/editing is persisted without manufacturing sales or consent."""
import copy,tempfile,unittest
from pathlib import Path
from core import Store,Problem
from test_core import SEED

class ProspectTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/'prospects.sqlite3';self.s=Store(self.path,copy.deepcopy(SEED))
 def tearDown(self):self.tmp.cleanup()
 def test_create_assigns_unique_id_and_survives_restart(self):
  a=self.s.create_prospect({'entreprise':'  Atelier test  ','telephone':'01 00 00 00 00','interlocuteur':'Contact test'})
  b=self.s.create_prospect({'entreprise':'Deuxième atelier test'})
  self.assertNotIn(a['id'],[p['id'] for p in SEED]);self.assertNotEqual(a['id'],b['id'])
  saved=Store(self.path).get(a['id']);self.assertEqual(saved['entreprise'],'Atelier test');self.assertEqual(saved['telephone'],'01 00 00 00 00')
  self.assertEqual(saved['statut'],'À qualifier');self.assertEqual(saved['permission'],'');self.assertEqual(saved['email_checked'],'')
  self.assertEqual(self.s.snapshot()['dashboard']['total'],5);self.assertEqual(self.s.history(),[])
 def test_invalid_creation_rolls_back_without_replacing_records(self):
  before=self.s.rows()
  for x in ({'entreprise':' '},{'entreprise':None},{'entreprise':'Atelier','site':'javascript:alert(1)'},{'entreprise':'Atelier','source':'not a URL'},{'entreprise':'Atelier','email':'bad'},{'id':1,'entreprise':'Remplacement'}):
   with self.assertRaises(Problem):self.s.create_prospect(x)
   self.assertEqual(self.s.rows(),before)
 def test_edit_identity_preserves_history_draft_and_opposition(self):
  self.s.write_draft(1,'initial','Texte à conserver','Brouillon manuel')
  self.s.save_prospect(1,{'opposition':True,'note':'Échange enregistré'})
  updated=self.s.save_prospect(1,dict(entreprise='Atelier renommé',metier='Menuiserie',zone='Nantes',site='https://example.org/',telephone='01 00 00 00 00',interlocuteur='Contact',offre='Vitrine devis',source='https://example.org/contact',observation='Observation de test',angle='Piste de test',verification='Contrôle manuel',priorite='À examiner'))
  self.assertTrue(updated['opposition']);self.assertEqual(updated['statut'],'Opposition');self.assertEqual(updated['historique'][0]['texte'],'Échange enregistré')
  self.assertEqual(self.s.drafts(1)[0]['body'],'Brouillon manuel');self.assertEqual(Store(self.path).get(1)['entreprise'],'Atelier renommé')
  with self.assertRaises(Problem):self.s.save_prospect(1,{'entreprise':'Nom invalide','site':'ftp://example.org/'})
  self.assertEqual(self.s.get(1)['entreprise'],'Atelier renommé')
 def test_minimal_prospect_can_prepare_without_fictitious_observation(self):
  p=self.s.create_prospect({'entreprise':'Atelier minimal'})
  self.s.prepare([p['id']],'initial');body=self.s.drafts(p['id'])[0]['body']
  self.assertNotIn('consulté',body);self.assertNotIn('Source de l’observation',body)
  self.assertTrue(self.s.preview([p['id']],'initial')['items'][0]['reasons']);self.assertEqual(self.s.history(),[])

if __name__=='__main__':unittest.main()
