import http.client
import json
import tempfile
import threading
import time
import unittest
from pathlib import Path
from saas import make_saas
from saas_auth import Accounts
from core import Problem
import operations

PASSWORD='test-password-long-2026'

class AccountTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.a=Accounts(self.tmp.name)
    def tearDown(self):self.tmp.cleanup()
    def register(self,email='owner@example.org',company='Entreprise A',invitation=''):
        return self.a.register(email,PASSWORD,company,invitation)
    def test_accounts_are_private_and_unseeded(self):
        sa=self.a.session(self.register());sb=self.a.session(self.register('b@example.org','Entreprise B'))
        a=self.a.store(sa['tenant']);b=self.a.store(sb['tenant'])
        a.create_prospect({'entreprise':'Confidentiel A'})
        self.assertEqual(b.rows(),[]);self.assertNotEqual(a.path,b.path)
        self.assertEqual(b.settings()['sender'],'b@example.org');self.assertEqual(b.settings()['business']['trade_name'],'Entreprise B')
        self.assertNotIn('Devma',b.settings()['commercial_intro'])
    def test_passwords_and_sessions_are_hashed_and_expire(self):
        token=self.register();s=self.a.session(token)
        with self.a.db() as c:
            u=c.execute('SELECT * FROM users').fetchone();self.assertNotIn(PASSWORD,u['password'])
            self.assertNotEqual(c.execute('SELECT digest FROM sessions').fetchone()[0],token)
            c.execute('UPDATE sessions SET expires=?',(time.time()-1,))
        self.assertIsNone(self.a.session(token));self.assertIsNone(self.a.session('invented'))
        with self.assertRaises(Problem):self.a.login('owner@example.org','wrong')
    def test_invite_is_email_bound_and_single_use(self):
        owner=self.a.session(self.register());code=self.a.action(owner,'invite',{'email':'reader@example.org','role':'viewer'})['invitation']
        with self.assertRaises(Problem):self.register('wrong@example.org',invitation=code)
        reader_token=self.register('reader@example.org',invitation=code)
        reader=self.a.session(reader_token)
        self.assertEqual(reader['tenant'],owner['tenant']);self.assertEqual(reader['role'],'viewer')
        with self.assertRaises(Problem):self.a.action(reader,'accept',{'invitation':code})
        with self.assertRaises(Problem):self.a.action(reader,'invite',{'email':'x@example.org','role':'editor'})
        self.a.action(owner,'member',{'user':reader['user'],'role':'remove'})
        self.assertIsNone(self.a.session(reader_token))
        with self.assertRaises(Problem):self.a.login('reader@example.org',PASSWORD)
    def test_existing_account_can_join_and_switch_only_to_memberships(self):
        a=self.a.session(self.register());btoken=self.register('b@example.org','B');b=self.a.session(btoken)
        code=self.a.action(a,'invite',{'email':b['email'],'role':'editor'})['invitation']
        self.a.action(b,'accept',{'invitation':code});self.a.action(b,'switch',{'tenant':a['tenant']})
        switched=self.a.session(btoken);self.assertEqual(switched['tenant'],a['tenant']);self.assertNotEqual(switched['csrf'],b['csrf'])
        with self.assertRaises(Problem):self.a.action(switched,'switch',{'tenant':'../accounts'})
    def test_password_change_revokes_every_session(self):
        token=self.register();second=self.a.login('owner@example.org',PASSWORD)
        self.a.action(self.a.session(token),'password',{'current':PASSWORD,'password':'new-strong-password'})
        self.assertIsNone(self.a.session(token));self.assertIsNone(self.a.session(second))
        with self.assertRaises(Problem):self.a.login('owner@example.org',PASSWORD)
        self.assertIsNotNone(self.a.session(self.a.login('owner@example.org','new-strong-password')))
    def test_rate_limit_and_weak_password(self):
        with self.assertRaises(Problem):self.a.register('x@example.org','short','X')
        for _ in range(10):self.a.limit('address')
        with self.assertRaises(Problem):self.a.limit('address')
    def test_operations_conflicts_amounts_and_tenant_isolation(self):
        a=self.a.session(self.register());b=self.a.session(self.register('b@example.org','B'))
        sa=self.a.store(a['tenant']);sb=self.a.store(b['tenant'])
        x={'kind':'expenses','data':{'title':'Licence','amount':'19.99','status':'paid'}}
        rid=operations.save(sa,x)['id'];row=operations.listing(sa)['records'][0]
        self.assertEqual(operations.listing(sa)['summary']['paid_expenses_cents'],1999)
        self.assertEqual(operations.listing(sb)['records'],[])
        with self.assertRaises(Problem):operations.save(sb,dict(x,id=rid,version=1))
        operations.save(sa,dict(x,id=rid,version=row['version']))
        with self.assertRaises(Problem):operations.save(sa,dict(x,id=rid,version=row['version']))
        for amount in ('NaN','Infinity','-1','1.001'):
            with self.assertRaises(Problem):operations.save(sa,{'kind':'expenses','data':dict(x['data'],amount=amount)})

class SaaSHttpTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.srv=make_saas(self.tmp.name,port=0,registration=True)
        self.origin=f'http://127.0.0.1:{self.srv.server_port}';self.srv.origin=self.origin
        self.thread=threading.Thread(target=self.srv.serve_forever,daemon=True);self.thread.start()
    def tearDown(self):self.srv.shutdown();self.srv.server_close();self.thread.join();self.tmp.cleanup()
    def req(self,path,body=None,cookie='',csrf='',extra=None):
        c=http.client.HTTPConnection('127.0.0.1',self.srv.server_port,timeout=10)
        headers={'Origin':self.origin,'Content-Type':'application/json','Cookie':cookie,'X-Devma-Token':csrf};headers.update(extra or {})
        c.request('GET' if body is None else 'POST',path,body=None if body is None else json.dumps(body),headers=headers)
        r=c.getresponse();data=r.read();result=(r.status,dict(r.getheaders()),json.loads(data) if 'application/json' in r.getheader('Content-Type','') else data);c.close();return result
    def account(self,email='a@example.org',invite=''):
        code,h,_=self.req('/api/auth/register',{'email':email,'password':PASSWORD,'company':email,'invitation':invite});self.assertEqual(code,200)
        cookie=h['Set-Cookie'].split(';')[0];code,_,s=self.req('/api/session',cookie=cookie);self.assertEqual(code,200);return cookie,s['token']
    def test_auth_cookie_csrf_host_and_private_routes(self):
        self.assertEqual(self.req('/')[0],303);self.assertEqual(self.req('/api/session')[0],401)
        cookie,csrf=self.account();self.assertEqual(self.req('/api/state',cookie=cookie,csrf=csrf)[0],200)
        state=self.req('/api/state',cookie=cookie,csrf=csrf)[2]
        self.assertNotIn('requests',state);self.assertNotIn('chat_mail',state['settings'])
        self.assertNotIn('assistant',self.req('/api/session',cookie=cookie)[2]['modules'])
        self.assertEqual(self.req('/api/request',{'ids':[],'instruction':'Legacy request'},cookie,csrf)[0],404)
        self.assertEqual(self.req('/api/state',cookie=cookie)[0],403)
        self.assertEqual(self.req('/api/prospects',{'entreprise':'X'},cookie,csrf,{'Origin':'https://evil.example'})[0],403)
        self.assertEqual(self.req('/api/session',cookie=cookie,extra={'Host':'evil.example'})[0],403)
        self.assertEqual(self.req('/fiche-client/',cookie=cookie)[0],404)
        for path in ('/login','/account','/operations','/saas.js','/saas.css','/operations.js','/assets/Poppins-Regular.ttf'):
            self.assertEqual(self.req(path,cookie=cookie)[0],200,path)
    def test_data_isolation_over_http(self):
        a,at=self.account();b,bt=self.account('b@example.org')
        self.assertEqual(self.req('/api/prospects',{'entreprise':'Secret A'},a,at)[0],201)
        code,_,state=self.req('/api/state',cookie=b,csrf=bt);self.assertEqual(code,200);self.assertEqual(state['prospects'],[])
        self.assertEqual(self.req('/api/prospect',{'id':1,'entreprise':'stolen'},b,bt)[0],400)
        self.assertEqual(self.req('/api/clients/invite',{},a,at)[0],409)
    def test_roles_enforced_for_business_and_operations(self):
        owner,ot=self.account();os=self.srv.accounts.session(owner.split('=',1)[1])
        inv=self.srv.accounts.action(os,'invite',{'email':'reader@example.org','role':'viewer'})['invitation']
        reader,rt=self.account('reader@example.org',inv)
        self.assertEqual(self.req('/api/state',cookie=reader,csrf=rt)[0],200)
        for path,body in [('/api/prospects',{'entreprise':'X'}),('/api/operations/save',{'kind':'tasks','data':{'title':'T','status':'todo'}}),('/api/account/invite',{'email':'x@example.org','role':'editor'})]:
            self.assertIn(self.req(path,body,reader,rt)[0],(400,403))
        self.assertEqual(self.req('/api/backup',cookie=reader,csrf=rt)[0],403)
        inv=self.srv.accounts.action(os,'invite',{'email':'editor@example.org','role':'editor'})['invitation'];editor,et=self.account('editor@example.org',inv)
        self.assertEqual(self.req('/api/operations/save',{'kind':'tasks','data':{'title':'Test','status':'todo'}},editor,et)[0],200)
        self.assertEqual(self.req('/api/operations/save',{'kind':'expenses','data':{'title':'Test','status':'paid','amount':'12'}},editor,et)[0],403)
        self.assertEqual(self.req('/api/settings',{},editor,et)[0],403)
        self.assertEqual(self.req('/api/account/logout',{},reader,rt)[0],200)
        self.assertEqual(self.req('/api/session',cookie=reader)[0],401)
    def test_registration_can_be_closed_and_https_is_required_remotely(self):
        self.srv.registration=False
        self.assertEqual(self.req('/api/auth/register',{'email':'a@example.org','password':PASSWORD,'company':'A'})[0],403)
        with self.assertRaises(ValueError):make_saas(self.tmp.name,origin='http://example.org',port=0)

if __name__=='__main__':unittest.main()

class WSGITests(unittest.TestCase):
    def test_gateway_works_without_development_http_server(self):
        import io
        from saas_wsgi import Application
        with tempfile.TemporaryDirectory() as tmp:
            app=Application(tmp,'https://gestion.example.org',True)
            def request(path,body=None,cookie='',csrf=''):
                encoded=json.dumps(body).encode() if body is not None else b''
                environ={'PATH_INFO':path,'REQUEST_METHOD':'POST' if body is not None else 'GET','HTTP_HOST':'gestion.example.org','HTTP_ORIGIN':'https://gestion.example.org','HTTP_COOKIE':cookie,'HTTP_X_DEVMA_TOKEN':csrf,'CONTENT_TYPE':'application/json','CONTENT_LENGTH':str(len(encoded)),'wsgi.input':io.BytesIO(encoded),'REMOTE_ADDR':'127.0.0.1'}
                result=[];payload=b''.join(app(environ,lambda code,headers:result.extend([code,dict(headers)])))
                return result[0],result[1],json.loads(payload)
            code,headers,_=request('/api/auth/register',{'email':'owner@example.org','password':PASSWORD,'company':'Test'})
            self.assertEqual(code,'200 OK');self.assertIn('; Secure',headers['Set-Cookie']);self.assertIn('HttpOnly',headers['Set-Cookie'])
            cookie=headers['Set-Cookie'].split(';')[0];_,_,session=request('/api/session',cookie=cookie)
            self.assertEqual(request('/api/state',cookie=cookie,csrf=session['token'])[0],'200 OK')
            self.assertEqual(request('/api/account/modules',{'enabled':['tasks']},cookie,session['token'])[0],'200 OK')
            self.assertEqual(request('/api/quotes/create',{},cookie,session['token'])[0],'403 Forbidden')
            self.assertEqual(request('/api/operations/save',{'kind':'projects','data':{'title':'X','status':'active'}},cookie,session['token'])[0],'403 Forbidden')
            self.assertEqual(request('/api/operations/save',{'kind':'tasks','data':{'title':'X','status':'todo'}},cookie,session['token'])[0],'200 OK')
            _,_,state=request('/api/state',cookie=cookie,csrf=session['token'])
            self.assertEqual(state['service_catalog'],[]);self.assertEqual(state['saas']['modules'],['tasks'])
