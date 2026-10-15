#!/usr/bin/env python3
"""Single-process SaaS gateway. Deploy behind an HTTPS reverse proxy."""
import argparse
import hmac
import json
import os
import secrets
from http.cookies import SimpleCookie
from http.server import ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlsplit
from core import ROOT, Problem
from server import Handler
from saas_auth import Accounts

class SaaSHandler(Handler):
    def setup(self):
        super().setup()
        self.connection.settimeout(20)

    def allowed(self):
        return self.headers.get('Host') == urlsplit(self.gateway.origin).netloc

    def request_origin(self):
        return self.gateway.origin

    @property
    def gateway(self):
        return getattr(self,'_gateway',self.server)

    def session(self):
        try:
            cookies=SimpleCookie();cookies.load(self.headers.get('Cookie',''))
            token=cookies['devma_session'].value if 'devma_session' in cookies else ''
        except Exception:token=''
        return self.gateway.accounts.session(token)

    def auth(self):
        s=self.session()
        return bool(self.allowed() and s and hmac.compare_digest(self.headers.get('X-Devma-Token',''),s['csrf']))

    def end_headers(self):
        if getattr(self,'cookie',None):self.send_header('Set-Cookie',self.cookie)
        if self.gateway.origin.startswith('https:'):self.send_header('Strict-Transport-Security','max-age=31536000')
        super().end_headers()

    def set_cookie(self,token,age=43200):
        self.cookie=f'devma_session={token}; HttpOnly; SameSite=Lax; Path=/; Max-Age={age}' + ('; Secure' if self.gateway.origin.startswith('https:') else '')

    def redirect(self,path):
        self.send_response(303);self.send_header('Location',path);self.send_header('Content-Length','0');self.send_header('Cache-Control','no-store');self.end_headers()

    def bind_store(self,s):
        self._gateway=self.gateway
        self.server=SimpleNamespace(server_port=self.gateway.server_port,token=s['csrf'],store=self.gateway.accounts.store(s['tenant'],s['name'],s['email']))

    def do_GET(self):
        path=urlsplit(self.path).path
        if not self.allowed():return self.output(403,{'error':'Hôte refusé.'})
        if path=='/healthz':return self.output(200,{'status':'ok'})
        if path in ('/login','/account','/setup','/setup.js','/fields.js','/operations','/operations.js','/saas.js','/saas.css'):
            if path in ('/account','/setup','/operations') and not self.session():return self.redirect('/login')
            if path=='/setup' and self.session()['role']!='owner':return self.redirect('/account')
            name,ctype={'/login':('saas.html','text/html; charset=utf-8'),'/account':('account.html','text/html; charset=utf-8'),'/setup':('setup.html','text/html; charset=utf-8'),'/setup.js':('setup.js','text/javascript; charset=utf-8'),'/fields.js':('fields.js','text/javascript; charset=utf-8'),'/operations':('operations.html','text/html; charset=utf-8'),'/operations.js':('operations.js','text/javascript; charset=utf-8'),'/saas.js':('saas.js','text/javascript; charset=utf-8'),'/saas.css':('saas.css','text/css; charset=utf-8')}[path]
            return self.output(200,(ROOT/'web'/name).read_bytes(),ctype)
        if path.startswith('/fiche-client'):return self.output(404,{'error':'Portail public non configuré pour cet espace.'})
        s=self.session()
        if path.startswith('/api/') or path=='/':
            if not s:
                if path=='/':return self.redirect('/login')
                return self.output(401,{'error':'Connectez-vous pour accéder à votre espace.'})
            if path=='/api/session':return self.output(200,{'token':s['csrf'],'saas':True,'role':s['role'],'company':s['name'],'modules':self.gateway.accounts.modules(s['tenant']),'personal':self.gateway.accounts.personal(s['user'])})
            if path in ('/api/professions','/api/profession'):
                if not self.auth():return self.output(403,{'error':'Session invalide.'})
                import profiles
                from urllib.parse import parse_qs
                query=parse_qs(urlsplit(self.path).query)
                if path=='/api/professions':
                    if query.get('id'):return self.output(200,profiles.profile(query['id'][0]))
                    rows=profiles.search(query.get('q',[''])[0],query.get('sector',[''])[0])
                    return self.output(200,{'total':len(rows),'results':[{k:p[k] for k in ('id','name','sector','families','coverage','description')} for p in rows[:40]]})
                if s['role']!='owner':return self.output(403,{'error':'Configuration réservée au propriétaire.'})
                return self.output(200,profiles.settings(self.gateway.accounts.store(s['tenant'],s['name'],s['email'])))
            if path=='/api/operations/pdf':
                if not self.auth():return self.output(403,{'error':'Session invalide.'})
                try:
                    from urllib.parse import parse_qs
                    from operation_document import pdf
                    body=pdf(self.gateway.accounts.store(s['tenant']),parse_qs(urlsplit(self.path).query).get('id',[''])[0],s['role'])
                    return self.output(200,body,'application/pdf','gestrivo-fiche-interne.pdf')
                except (ValueError,KeyError):return self.output(404,{'error':'Dossier introuvable.'})
            if path=='/api/operations':
                if not self.auth():return self.output(403,{'error':'Session invalide.'})
                import operations
                return self.output(200,operations.listing(self.gateway.accounts.store(s['tenant'],s['name'],s['email']),s['role']))
            if path=='/api/account':
                if not self.auth():return self.output(403,{'error':'Session invalide.'})
                return self.output(200,self.gateway.accounts.details(s))
            if path in ('/api/backup','/api/export') and s['role']!='owner':return self.output(403,{'error':'Export réservé au propriétaire.'})
            if path=='/api/quotes/pdf' and 'quotes' not in self.gateway.accounts.modules(s['tenant']):return self.output(403,{'error':'Module Devis désactivé.'})
            self.bind_store(s)
            if path in ('/api/state','/api/export'):
                if not self.auth():return self.output(403,{'error':'Session invalide.'})
                state=self.server.store.snapshot();state.pop('requests',None);state['settings'].pop('chat_mail',None);state['saas']={'modules':self.gateway.accounts.modules(s['tenant']),'role':s['role']}
                import operations
                import profiles
                config=profiles.current(self.server.store);state['profession']={'applied':config['applied'],'effective':profiles.for_role(profiles.effective(config),s['role'])}
                from estimates import generic_catalog
                state['estimate_catalog']=generic_catalog()
                if config['applied'] and config['profile_id']!='web_agency':state['quote_templates']=[dict(key='custom',label='Devis sur mesure pour mon activité')]
                state['operations_summary']=operations.listing(self.server.store,s['role'])['summary']
                if path=='/api/export':state['operations']=operations.listing(self.server.store,s['role'])['records'];state['profession_configuration']=config
                state['service_catalog']=[r for r in operations.listing(self.server.store)['records'] if r['kind']=='offers' and r['data']['status']=='active']
                return self.output(200,state)
        return super().do_GET()

    def do_POST(self):
        path=urlsplit(self.path).path
        if not self.allowed() or self.headers.get('Origin')!=self.gateway.origin:
            return self.output(403,{'error':'Origine refusée.'})
        if path in ('/api/auth/register','/api/auth/login') or path.startswith('/api/account/'):
            try:
                if self.headers.get('Content-Type','').split(';')[0]!='application/json':return self.output(415,{'error':'JSON requis.'})
                length=int(self.headers.get('Content-Length',0))
                if not 0<length<=100000:raise Problem('Taille de requête invalide.')
                x=json.loads(self.rfile.read(length))
                if not isinstance(x,dict):raise Problem('Objet JSON attendu.')
                accounts=self.gateway.accounts
                if path.startswith('/api/auth/'):
                    accounts.limit('ip:'+self.client_address[0],maximum=100)
                    email=x.get('email','')
                    if not isinstance(email,str):raise Problem('Email invalide.')
                    accounts.limit('email:'+email.strip().lower())
                    if path.endswith('/register'):
                        if not self.gateway.registration and not x.get('invitation'):return self.output(403,{'error':'Inscription sur invitation uniquement.'})
                        token=accounts.register(email,x.get('password'),x.get('company',''),x.get('invitation',''))
                    else:token=accounts.login(email,x.get('password'))
                    self.set_cookie(token)
                    return self.output(200,{'ok':True})
                s=self.session()
                if not s:return self.output(401,{'error':'Connexion requise.'})
                if not self.auth():return self.output(403,{'error':'Session invalide.'})
                action=path.rsplit('/',1)[1]
                if (action.startswith('profession-') or action in ('invite','member','rename','modules')) and s['role']!='owner':return self.output(403,{'error':'Action réservée au propriétaire.'})
                if action=='password':accounts.limit('password:'+s['user'])
                result=accounts.action(s,action,x)
                if action in ('logout','password'):self.set_cookie('',0)
                return self.output(200,result)
            except (ValueError,TypeError,KeyError,AttributeError) as e:return self.output(400,{'error':str(e)[:300]})
            except Exception:return self.output(500,{'error':'Opération impossible. Réessayez ultérieurement.'})
        s=self.session()
        if not s:return self.output(401,{'error':'Connexion requise.'})
        if not self.auth():return self.output(403,{'error':'Session invalide.'})
        if path=='/api/request':return self.output(404,{'error':'Fonction indisponible.'})
        enabled=self.gateway.accounts.modules(s['tenant'])
        module_routes={'/api/import':'prospects','/api/clients/':'clients','/api/prospect':'prospects','/api/quotes/':'quotes','/api/business':'quotes','/api/estimate':'estimator','/api/estimates/':'estimator','/api/drafts/':'campaigns','/api/draft':'campaigns','/api/preview':'campaigns','/api/send':'campaigns','/api/cancel':'campaigns','/api/handoff':'campaigns'}
        if any(path.startswith(prefix) and module not in enabled for prefix,module in module_routes.items()):return self.output(403,{'error':'Ce module est désactivé pour votre entreprise.'})
        if path in ('/api/operations/save','/api/operations/delete'):
            if s['role']=='viewer':return self.output(403,{'error':'Accès en lecture seule.'})
            try:
                if self.headers.get('Content-Type','').split(';')[0]!='application/json':return self.output(415,{'error':'JSON requis.'})
                length=int(self.headers.get('Content-Length',0))
                if not 0<length<=20000:raise Problem('Taille de requête invalide.')
                x=json.loads(self.rfile.read(length))
                if not isinstance(x,dict):raise Problem('Objet JSON attendu.')
                if x.get('kind') not in enabled:return self.output(403,{'error':'Module désactivé pour votre entreprise.'})
                if x.get('kind') in ('expenses','offers') and s['role']!='owner':return self.output(403,{'error':'Gestion réservée au propriétaire.'})
                import operations
                store=self.gateway.accounts.store(s['tenant'],s['name'],s['email'])
                return self.output(200,operations.save(store,x,s['role']) if path.endswith('/save') else operations.remove(store,x))
            except (ValueError,TypeError,KeyError) as e:return self.output(400,{'error':str(e)[:300]})
        if (path.startswith('/api/smtp/') or path=='/api/settings') and not any(m in enabled for m in ('messages','campaigns')):return self.output(403,{'error':'Module Messagerie ou Campagnes requis.'})
        readonly={'/api/quotes/get','/api/quotes/calculate','/api/estimate'}
        owner={'/api/settings','/api/business','/api/import','/api/smtp/connect','/api/smtp/disconnect','/api/quotes/conditions','/api/handoff','/api/handoff/review'}
        if (s['role']=='viewer' and path not in readonly) or (s['role']!='owner' and path in owner):return self.output(403,{'error':'Vos droits ne permettent pas cette action.'})
        if path.startswith('/api/clients/portal/') or path in ('/api/clients/invite','/fiche-client/api.php'):
            return self.output(409,{'error':'Le portail historique est local. Une configuration par entreprise est nécessaire avant activation en SaaS.'})
        self.bind_store(s)
        return super().do_POST()

def make_saas(root,origin='http://127.0.0.1:8767',host='127.0.0.1',port=8767,registration=False):
    parsed=urlsplit(origin)
    if parsed.scheme not in ('http','https') or not parsed.netloc or parsed.path or parsed.query or parsed.fragment or parsed.username:
        raise ValueError('SAAS_ORIGIN doit être une origine sans chemin, par exemple https://gestion.exemple.fr')
    if parsed.scheme!='https' and parsed.hostname not in ('127.0.0.1','localhost'):
        raise ValueError('HTTPS est obligatoire hors développement local.')
    server=ThreadingHTTPServer((host,port),SaaSHandler)
    server.accounts=Accounts(root);server.origin=origin;server.registration=registration
    return server

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--host',default=os.environ.get('SAAS_HOST','127.0.0.1'));p.add_argument('--port',type=int,default=int(os.environ.get('PORT','8767')))
    p.add_argument('--data',type=Path,default=Path(os.environ.get('SAAS_DATA',ROOT/'data'/'saas')))
    p.add_argument('--origin',default=os.environ.get('SAAS_ORIGIN','http://127.0.0.1:8767'))
    p.add_argument('--open-registration',action='store_true',default=os.environ.get('SAAS_REGISTRATION')=='open')
    a=p.parse_args();srv=make_saas(a.data,a.origin,a.host,a.port,a.open_registration)
    print(f'Gestrivo — {a.origin} — inscriptions '+('ouvertes' if a.open_registration else 'sur invitation'),flush=True)
    try:srv.serve_forever()
    except KeyboardInterrupt:pass
    finally:srv.server_close()
