import sys,unittest
from pathlib import Path
from datetime import datetime,timezone
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from metrics import build_dashboard
class DashboardTests(unittest.TestCase):
 def setUp(self):
  self.clock=datetime(2026,10,14,22,30,tzinfo=timezone.utc);self.settings={'followup_days':7}
  self.p=[{'id':1,'statut':'À qualifier','email':'a@example.org','email_source':'https://example.org','email_checked':'2026-10-14','metier':'Peinture'},{'id':2,'statut':'Devis envoyé','metier':'Électricité','devis':'DEV-02','montant':'1490,50'},{'id':3,'statut':'Contacté','metier':'Peinture','devis':'DEV-03','montant':''}]
 def test_real_quote_amount_excludes_missing_and_no_revenue_is_inferred(self):
  d=build_dashboard(self.p,[],[],self.settings,self.clock)
  self.assertEqual(d['total'],3);self.assertEqual(d['email_verified'],1);self.assertEqual(d['quotes'],2);self.assertEqual(d['quote_amount'],'1490.50');self.assertEqual(d['quotes_without_amount'],1);self.assertEqual(d['won'],0);self.assertNotIn('revenue',d)
 def test_daily_counts_use_paris_date_and_full_journal(self):
  hist=[dict(id=i,prospect=1,kind='initial',email='a@example.org',state='accepted',sent='2026-10-14T22:00:00+00:00') for i in range(300)]
  d=build_dashboard(self.p,[],hist,self.settings,self.clock)
  self.assertEqual(d['daily'][-1]['date'],'2026-10-15');self.assertEqual(d['daily'][-1]['accepted'],300);self.assertEqual(d['accepted'],300);self.assertEqual(d['reached'],1)
 def test_followup_due_uses_latest_send_and_respects_reply(self):
  hist=[dict(id=1,prospect=1,kind='initial',email='a@example.org',state='accepted',sent='2026-10-01T12:00:00+00:00')]
  self.assertEqual(build_dashboard(self.p,[],hist,self.settings,self.clock)['due'],[1]);self.p[0]['replied']=True
  self.assertEqual(build_dashboard(self.p,[],hist,self.settings,self.clock)['due'],[])
 def test_no_fake_activity_without_send(self):
  d=build_dashboard(self.p,[],[],self.settings,self.clock)
  self.assertEqual(sum(x['accepted']+x['failed']+x['uncertain'] for x in d['daily']),0);self.assertEqual(sum(x['count'] for x in d['sectors']),3)
if __name__=='__main__':unittest.main()
