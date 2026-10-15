import copy
import io
import json
import tempfile
import unittest
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from core import Store, Problem
from saas_auth import Accounts
from saas_wsgi import Application
import profiles
import operations
import clients
import quotes
from estimates import calculate
import test_quotes

PASSWORD='profession-test-password-2026'
def configuration(pid='plumber'):
    d=profiles.default();d['identity']['name']='Activité de test';d['activity']['profile_id']=pid;d['modules']=profiles.profile(pid)['modules'];return d

class ProfessionTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.s=Store(Path(self.tmp.name)/'business.sqlite3',seed=[])
    def tearDown(self):self.tmp.cleanup()
    def create_record(self,custom=None,**kwargs):
        return operations.save(self.s,dict(kind='projects',data={'title':'Intervention test','status':'planned','amount':'120'},custom=custom or {},**kwargs))['id']
    def test_representative_profiles_and_searchable_family_catalog(self):
        self.assertEqual(len(profiles.REPRESENTATIVE_IDS),16)
        self.assertGreater(len(profiles.SPECS),500)
        self.assertEqual(profiles.search('plomberie')[0]['id'],'plumber')
        self.assertTrue(profiles.search('macon'))
        ids=[s[0] for s in profiles.SPECS];self.assertEqual(len(ids),len(set(ids)))
        self.assertEqual(profiles.profile('garage')['workflow']['id'],'repair')
        health=profiles.search('cabinet médical')[0];self.assertTrue(health['administrative_only']);self.assertEqual(health['coverage'],'family')
        self.assertNotIn('diagnostic médical',json.dumps(health))
    def test_plumber_persists_fields_and_controls_workflow(self):
        profiles.apply(self.s,configuration(),0)
        rid=self.create_record({'service_address':'10 rue fictive','equipment':'Chaudière TEST'})
        row=operations.listing(self.s)['records'][0]
        self.assertEqual(row['workflow_step'],'reported');self.assertEqual(row['custom']['equipment'],'Chaudière TEST')
        self.assertEqual(row['schema']['vocabulary']['records'],'Interventions')
        with self.assertRaises(Problem):operations.save(self.s,dict(id=rid,version=1,kind='projects',data={'title':'Test','status':'done'},workflow_step='done'))
        operations.save(self.s,dict(id=rid,version=1,kind='projects',data={'title':'Test','status':'done'},workflow_step='qualified'))
        row=operations.listing(Store(self.s.path,seed=[]))['records'][0];self.assertEqual(row['data']['status'],'planned');self.assertEqual(row['version'],2)
    def test_change_profile_keeps_records_and_customizations_with_restore(self):
        d=configuration();d['overrides']['vocabulary']={'record':'Dépannage','records':'Dépannages'};profiles.apply(self.s,d,0)
        rid=self.create_record({'equipment':'Installation historique'});old=operations.listing(self.s)['records'][0]
        d['activity']['profile_id']='web_agency';profiles.apply(self.s,d,1)
        self.assertEqual(profiles.effective(profiles.current(self.s))['vocabulary']['records'],'Dépannages')
        row=operations.listing(self.s)['records'][0];self.assertEqual(row['schema'],old['schema']);self.assertEqual(row['custom'],old['custom'])
        self.create_record({'scope':'Mission web','deliverables':'Livrables de test'})
        profiles.restore(self.s,1,2);self.assertEqual(profiles.current(self.s)['profile_id'],'plumber');self.assertEqual(len(operations.listing(self.s)['records']),2)
    def test_custom_profession_typed_fields_limits_and_roles(self):
        d=configuration();d['activity'].update(profile_id='custom',custom_name='Atelier personnalisé',families=['repair'])
        secret=profiles.field('internal_cost','Coût interne','amount',read_roles=['owner'],write_roles=['owner'])
        size=profiles.field('surface','Surface','number',required=True,min='0',max='100')
        choices=profiles.field('finishes','Finitions','multiselect',options=['Mat','Brillant'])
        d['overrides']['fields']=[size,secret,choices];profiles.apply(self.s,d,0)
        with self.assertRaises(Problem):self.create_record({})
        with self.assertRaises(Problem):self.create_record({'surface':'NaN'})
        with self.assertRaises(Problem):self.create_record({'surface':'101'})
        rid=self.create_record({'surface':'20.5','internal_cost':'12.34','finishes':['Mat']})
        self.assertEqual(operations.listing(self.s)['records'][0]['workflow_step'],'received')
        view=operations.listing(self.s,'viewer')['records'][0];self.assertNotIn('internal_cost',view['custom'])
        self.assertNotIn('internal_cost',[f['id'] for f in view['schema']['fields']])
        with self.assertRaises(Problem):operations.save(self.s,{'id':rid,'version':1,'kind':'projects','data':{'title':'Changed','status':'active'},'custom':{'internal_cost':'1'}},'editor')
        with self.assertRaises(Problem):operations.save(self.s,{'kind':'projects','data':{'title':'X','status':'planned'}},'viewer')
    def test_secondary_activities_have_their_own_schema(self):
        d=configuration('web_agency');d['activity']['secondary']=['garage'];profiles.apply(self.s,d,0)
        rid=self.create_record({'registration':'AA-000-AA','mileage':'12345'},profile_id='garage')
        row=operations.listing(self.s)['records'][0];self.assertEqual(row['profile_id'],'garage');self.assertEqual(row['workflow_step'],'received')
        with self.assertRaises(Problem):self.create_record(profile_id='beauty')
        self.assertEqual(profiles.current(self.s)['profile_id'],'web_agency')
    def test_draft_versions_and_concurrent_profile_updates(self):
        d=configuration();self.assertEqual(profiles.save_draft(self.s,{'data':d,'version':0,'step':2})['version'],1)
        with self.assertRaises(Problem):profiles.save_draft(self.s,{'data':d,'version':0,'step':3})
        def apply():
            try:profiles.apply(self.s,d,0);return True
            except Problem:return False
        with ThreadPoolExecutor(2) as pool:results=list(pool.map(lambda _:apply(),range(2)))
        self.assertEqual(sum(results),1)
        self.assertEqual(profiles.current(self.s)['version'],1)
    def test_existing_database_is_migrated_without_record_loss(self):
        with self.s.db() as c:
            c.execute('CREATE TABLE operations(id TEXT PRIMARY KEY,kind TEXT NOT NULL,data TEXT NOT NULL,version INTEGER NOT NULL,updated TEXT NOT NULL)')
            c.execute('INSERT INTO operations VALUES(?,?,?,?,?)',('a'*32,'projects',json.dumps({'title':'Ancien projet','status':'active','due':'','amount_cents':0}),1,'2026-01-01'))
        profiles.apply(self.s,configuration('garage'),0)
        row=operations.listing(self.s)['records'][0];self.assertEqual(row['data']['title'],'Ancien projet');self.assertIsNone(row['schema'])
        operations.save(self.s,{'id':row['id'],'kind':'projects','version':1,'data':{'title':'Ancien projet modifié','status':'active'}})
        self.assertIsNone(operations.listing(self.s)['records'][0]['schema'])
    def test_configured_checklist_runs_only_on_creation(self):
        d=configuration();d['automation']['checklist']=True;profiles.apply(self.s,d,0)
        rid=self.create_record();listing=operations.listing(self.s);count=len([r for r in listing['records'] if r['kind']=='tasks']);self.assertEqual(count,3)
        operations.save(self.s,{'id':rid,'version':1,'kind':'projects','data':{'title':'Modification','status':'planned'}})
        result=operations.listing(self.s);self.assertEqual(len([r for r in result['records'] if r['kind']=='tasks']),count);self.assertEqual(result['automation_runs'][0]['state'],'done')
        d['modules'].remove('tasks')
        with self.assertRaises(Problem):profiles.validate(d)
    def test_missing_modules_and_invalid_configuration_are_refused(self):
        d=configuration();d['modules'].append('stock')
        with self.assertRaises(Problem):profiles.apply(self.s,d,0)
        d=configuration();d['identity']['timezone']='Invented/Zone'
        with self.assertRaises(Problem):profiles.validate(d)
        d=configuration();d['identity']['currency']='USD'
        with self.assertRaises(Problem):profiles.validate(d)
        self.assertEqual(profiles.current(self.s)['version'],0)
    def test_private_customer_is_not_forced_to_have_business_identifiers(self):
        c=clients.create(self.s,{'kind':'individual','name':'Personne fictive','email':'person@example.org'})
        self.assertEqual(c['data']['kind'],'individual');self.assertEqual(c['data']['siren'],'')
        for kind in ('company','association','public','other'):
            self.assertEqual(clients.create(self.s,{'name':'Contact '+kind,'kind':kind})['data']['kind'],kind)
        profiles.apply(self.s,configuration(),0)
        q=quotes.create(self.s,client=c['id']);self.assertEqual(q['data']['client_kind'],'consumer');self.assertEqual(q['data']['customer']['name'],'Personne fictive')
        self.assertEqual(q['data']['document_scope'],'general');self.assertNotIn('code source',q['data']['third_party'])
        self.assertTrue(q['checks']['errors']);self.assertEqual(q['state'],'draft')
    def test_issued_pdf_and_quote_data_stay_unchanged_after_profile_change(self):
        helper=test_quotes.QuoteTests();helper.s=self.s
        # The historical quote uses a seeded fictitious prospect.
        self.s.create_prospect({'entreprise':'Test'})
        q=helper.ready();issued=quotes.issue(self.s,q['id'],q['version']);before=quotes.pdf(self.s,q['id'])[0];before_data=quotes.get(self.s,q['id'])['data']
        profiles.apply(self.s,configuration('garage'),0)
        self.assertEqual(quotes.pdf(self.s,q['id'])[0],before);self.assertEqual(quotes.get(self.s,q['id'])['data'],before_data)
    def test_document_conditions_are_separate_for_each_profession(self):
        profiles.apply(self.s,configuration('web_agency'),0)
        preset=quotes.common_conditions(self.s);web=copy.deepcopy(preset['values']);web['revisions']+=' Marqueur agence web.'
        quotes.save_common_conditions(self.s,web,preset['version'])
        profiles.apply(self.s,configuration('plumber'),1)
        self.assertNotIn('Marqueur agence web',json.dumps(quotes.common_conditions(self.s)))
        self.assertTrue(all('À compléter' in v for v in quotes.common_conditions(self.s)['values'].values()))
        profiles.restore(self.s,1,2)
        self.assertIn('Marqueur agence web',quotes.common_conditions(self.s)['values']['revisions'])

    def test_generic_estimator_has_no_web_assumptions(self):
        x=calculate({'mode':'generic','label':'Entretien','min_hours':2,'max_hours':3,'hourly_rate':45,'quantity':2,'unit_price':10,'direct_costs':5,'markup_percent':10})
        self.assertEqual(x['price_min'],126.5);self.assertEqual(x['price_max'],176.0)
        self.assertEqual(x['label'],'Entretien')
        with self.assertRaises(ValueError):calculate({'mode':'generic','min_hours':5,'max_hours':2})
    def test_internal_pdf_obeys_field_permissions(self):
        from operation_document import pdf
        d=configuration();d['overrides']['fields']=[profiles.field('secret','Secret','text',read_roles=['owner'],write_roles=['owner'])];profiles.apply(self.s,d,0)
        rid=self.create_record({'secret':'private-amount-123'})
        self.assertTrue(pdf(self.s,rid,'viewer').startswith(b'%PDF'))
        with self.assertRaises(Problem):pdf(self.s,'b'*32,'owner')

class ProfessionHttpTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.app=Application(self.tmp.name,'https://gestion.example.org',True)
    def tearDown(self):self.tmp.cleanup()
    def req(self,path,body=None,cookie='',csrf=''):
        value=json.dumps(body).encode() if body is not None else b''
        path,_,query=path.partition('?');e={'PATH_INFO':path,'QUERY_STRING':query,'REQUEST_METHOD':'POST' if body is not None else 'GET','HTTP_HOST':'gestion.example.org','HTTP_ORIGIN':'https://gestion.example.org','HTTP_COOKIE':cookie,'HTTP_X_DEVMA_TOKEN':csrf,'CONTENT_TYPE':'application/json','CONTENT_LENGTH':str(len(value)),'wsgi.input':io.BytesIO(value),'REMOTE_ADDR':'127.0.0.1'}
        output=[];payload=b''.join(self.app(e,lambda code,headers:output.extend([int(code[:3]),dict(headers)])))
        return output[0],output[1],json.loads(payload) if output[1].get('Content-Type','').startswith('application/json') else payload
    def account(self,email,invite=''):
        code,h,_=self.req('/api/auth/register',{'email':email,'password':PASSWORD,'company':'Espace test','invitation':invite});self.assertEqual(code,200)
        cookie=h['Set-Cookie'].split(';')[0];token=self.req('/api/session',cookie=cookie)[2]['token'];return cookie,token
    def test_tenant_config_and_records_are_isolated(self):
        a,at=self.account('a@example.org');b,bt=self.account('b@example.org')
        self.assertEqual(self.req('/api/account/profession-apply',{'data':configuration(),'version':0},a,at)[0],200)
        self.assertTrue(self.req('/api/profession',cookie=a,csrf=at)[2]['config']['applied']);self.assertFalse(self.req('/api/profession',cookie=b,csrf=bt)[2]['config']['applied'])
        self.assertEqual(self.req('/api/operations/save',{'kind':'projects','data':{'title':'Secret A','status':'planned'},'custom':{'equipment':'Confidentiel'}},a,at)[0],200)
        self.assertEqual(self.req('/api/operations',cookie=b,csrf=bt)[2]['records'],[])
        self.assertIn('Interventions',self.req('/api/state',cookie=a,csrf=at)[2]['profession']['effective']['vocabulary']['records'])
    def test_owner_configuration_and_hidden_modules_are_enforced(self):
        owner,ot=self.account('owner@example.org');s=self.app.gateway.accounts.session(owner.split('=',1)[1]);code=self.app.gateway.accounts.action(s,'invite',{'email':'editor@example.org','role':'editor'})['invitation'];editor,et=self.account('editor@example.org',code)
        self.assertEqual(self.req('/api/account/profession-apply',{'data':configuration(),'version':0},editor,et)[0],403)
        d=configuration();d['modules']=['tasks']
        self.assertEqual(self.req('/api/account/profession-apply',{'data':d,'version':0},owner,ot)[0],200)
        self.assertEqual(self.req('/api/operations/save',{'kind':'projects','data':{'title':'Forbidden','status':'planned'}},editor,et)[0],403)
        self.assertEqual(self.req('/api/clients/create',{'data':{'name':'Forbidden'}},editor,et)[0],403)
    def test_private_field_defaults_and_configuration_are_not_exposed_to_editor(self):
        owner,ot=self.account('owner@example.org');session=self.app.gateway.accounts.session(owner.split('=',1)[1])
        invite=self.app.gateway.accounts.action(session,'invite',{'email':'staff@example.org','role':'editor'})['invitation'];editor,et=self.account('staff@example.org',invite)
        d=configuration();d['overrides']['fields']=[profiles.field('private','Tarif interne','text',default='default-confidential-value',read_roles=['owner'],write_roles=['owner'])]
        self.assertEqual(self.req('/api/account/profession-apply',{'data':d,'version':0},owner,ot)[0],200)
        self.assertEqual(self.req('/api/profession',cookie=editor,csrf=et)[0],403)
        self.assertNotIn('default-confidential-value',json.dumps(self.req('/api/state',cookie=editor,csrf=et)[2]))
        self.assertNotIn('default-confidential-value',json.dumps(self.req('/api/operations',cookie=editor,csrf=et)[2]))

    def test_personal_profile_and_configuration_survive_relogin(self):
        c,t=self.account('person@example.org');self.assertEqual(self.req('/api/account/personal',{'name':'Nom test','phone':'0100000000','timezone':'Indian/Reunion'},c,t)[0],200)
        self.req('/api/account/profession-apply',{'data':configuration('beauty'),'version':0},c,t)
        self.req('/api/account/logout',{},c,t);_,h,_=self.req('/api/auth/login',{'email':'person@example.org','password':PASSWORD});c=h['Set-Cookie'].split(';')[0]
        session=self.req('/api/session',cookie=c)[2];self.assertEqual(session['personal']['name'],'Nom test');self.assertEqual(self.req('/api/profession',cookie=c,csrf=session['token'])[2]['config']['profile_id'],'beauty')
