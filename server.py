#!/usr/bin/env python3
"""Loopback-only HTTP service; explicit UI action is required for each batch."""
import argparse, hmac, json, secrets, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit,parse_qs
from core import Store, Problem, ROOT
import clients

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass  # Never log request bodies or credentials.
    def allowed(self):
        return self.headers.get('Host')==f'127.0.0.1:{self.server.server_port}'
    def output(self,code,value,ctype='application/json; charset=utf-8',download=None):
        data=json.dumps(value,ensure_ascii=False).encode() if ctype.startswith('application/json') else value
        self.send_response(code)
        for k,v in [('Content-Type',ctype),('Content-Length',str(len(data))),('Cache-Control','no-store'),('X-Content-Type-Options','nosniff'),('Referrer-Policy','no-referrer'),('Cross-Origin-Resource-Policy','same-origin'),('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")]:self.send_header(k,v)
        if download:self.send_header('Content-Disposition','attachment; filename='+download)
        self.end_headers();self.wfile.write(data)
    def auth(self):
        return self.allowed() and hmac.compare_digest(self.headers.get('X-Devma-Token',''),self.server.token)
    def do_GET(self):
        if not self.allowed():return self.output(403,{'error':'Adresse locale requise.'})
        path=urlsplit(self.path).path
        if path=='/api/session':return self.output(200,{'token':self.server.token})
        if path.startswith('/api/'):
            if not self.auth():return self.output(403,{'error':'Session locale requise.'})
            if path=='/api/state':return self.output(200,self.server.store.snapshot())
            if path=='/api/backup':return self.output(200,self.server.store.backup(),'application/octet-stream','devma-crm.sqlite3')
            if path=='/api/export':return self.output(200,self.server.store.snapshot())
            if path=='/api/quotes/pdf':
                try:
                    from quotes import pdf
                    data,name=pdf(self.server.store,parse_qs(urlsplit(self.path).query).get('id',[''])[0])
                    return self.output(200,data,'application/pdf',name)
                except ValueError as e:return self.output(400,{'error':str(e)})
                except Exception:return self.output(500,{'error':'Génération du PDF interrompue. Le document enregistré reste conservé.'})
            return self.output(404,{'error':'Introuvable.'})
        if path.startswith('/assets/'):
            name=path[len('/assets/'):]
            asset=ROOT/'web'/'assets'/name
            types={'.svg':'image/svg+xml','.ttf':'font/ttf','.txt':'text/plain; charset=utf-8'}
            if Path(name).name!=name or asset.suffix not in types or not asset.is_file() or asset.is_symlink():return self.output(404,{'error':'Introuvable.'})
            return self.output(200,asset.read_bytes(),types[asset.suffix])
        public={'/fiche-client/':('index.html','text/html; charset=utf-8'),'/fiche-client/index.html':('index.html','text/html; charset=utf-8'),'/fiche-client/form.js':('form.js','text/javascript; charset=utf-8'),'/fiche-client/form.css':('form.css','text/css; charset=utf-8')}
        if path in public:
            name,ctype=public[path];return self.output(200,(ROOT/'hostinger-portal'/name).read_bytes(),ctype)
        files={'/clients.js':('clients.js','text/javascript; charset=utf-8'),'/':('index.html','text/html; charset=utf-8'),'/app.js':('app.js','text/javascript; charset=utf-8'),'/dashboard.js':('dashboard.js','text/javascript; charset=utf-8'),'/estimator.js':('estimator.js','text/javascript; charset=utf-8'),'/quotes.js':('quotes.js','text/javascript; charset=utf-8'),'/app.css':('app.css','text/css; charset=utf-8')}
        if path not in files:return self.output(404,{'error':'Introuvable.'})
        file,ctype=files[path];self.output(200,(ROOT/'web'/file).read_bytes(),ctype)
    def request_origin(self):
        return f'http://127.0.0.1:{self.server.server_port}'
    def do_POST(self):
        origin=self.request_origin()
        public=urlsplit(self.path).path=='/fiche-client/api.php'
        if not self.allowed() or (not public and not self.auth()) or self.headers.get('Origin')!=origin:return self.output(403,{'error':'Requête hors de cette application refusée.'})
        if self.headers.get('Content-Type','').split(';')[0]!='application/json':return self.output(415,{'error':'JSON requis.'})
        try:
            length=int(self.headers.get('Content-Length',0))
            if not 0<length<=(20000 if public else 2000000):raise Problem('Taille de requête invalide.')
            x=json.loads(self.rfile.read(length));s=self.server.store;path=urlsplit(self.path).path
            if not isinstance(x,dict):raise Problem('Objet JSON attendu.')
            if public:return self.output(200,clients.intake(s,x))
            if path=='/api/clients/create':result=clients.create(s,x['data'])
            elif path=='/api/clients/save':result=clients.save(s,x['id'],x['data'],x['version'])
            elif path=='/api/clients/delete':result=clients.remove(s,x['id'],x['version'])
            elif path=='/api/clients/restore':result=clients.restore(s,x['id'])
            elif path=='/api/clients/invite':result=clients.invite_create(s,x['id'],x['mode'])
            elif path=='/api/clients/revoke':result=clients.revoke_for_client(s,x['id'])
            elif path=='/api/clients/sync':result=clients.sync(s)
            elif path=='/api/clients/review':result=clients.review(s,x['id'],x['decision'],x.get('version'))
            elif path=='/api/clients/portal/connect':result=clients.connect(s)
            elif path=='/api/clients/portal/prepare':return self.output(200,clients.prepare_bundle(s,x['base_url'],x['controller'],x.get('confirmed')),'application/zip','devma-formulaire-hostinger-prive.zip')
            elif path=='/api/prospects':return self.output(201,s.create_prospect(x))
            elif path=='/api/prospect':result=s.save_prospect(x['id'],x)
            elif path=='/api/estimate':
                from estimates import calculate
                result=calculate(x)
            elif path=='/api/estimates/save':result=s.save_estimates(x['ids'],x['config'])
            elif path=='/api/handoff':result=s.export_handoff(x['ids'],x.get('kind','initial'))
            elif path=='/api/handoff/review':result=s.review_handoff(x['bundle'])
            elif path=='/api/business':
                from quotes import save_profile
                result=save_profile(s,x)
            elif path=='/api/quotes/conditions':
                from quotes import save_common_conditions
                result=save_common_conditions(s,x['values'],x['version'])
            elif path=='/api/quotes/create':
                from quotes import create
                result=create(s,x.get('prospect'),x.get('template','custom'),x.get('parent'),x.get('client'))
            elif path=='/api/quotes/get':
                from quotes import get
                result=get(s,x['id'])
            elif path=='/api/quotes/save':
                from quotes import save
                result=save(s,x['id'],x['data'],x['version'])
            elif path=='/api/quotes/calculate':
                from quotes import normalize,totals,checks,profile
                d=normalize(x['data']);result=dict(totals=totals(d),checks=checks(profile(s),d))
            elif path=='/api/quotes/issue':
                from quotes import issue
                result=issue(s,x['id'],x['version'])
            elif path=='/api/quotes/decision':
                from quotes import decide
                result=decide(s,x['id'],x['state'],x['detail'])
            elif path=='/api/settings':result=s.set_settings(x)
            elif path=='/api/smtp/connect':result=s.connect(x['provider'],x['password'])
            elif path=='/api/smtp/disconnect':
                if s.active():raise Problem('Arrêtez le lot avant de déconnecter la boîte.')
                s.credentials=None;result={'connected':False}
            elif path=='/api/drafts/prepare':result=s.prepare(x['ids'],x['kind'])
            elif path=='/api/draft':
                s.write_draft(x['id'],x['kind'],x['subject'],x['body']);result={'ok':True}
            elif path=='/api/preview':result=s.preview(x['ids'],x['kind'])
            elif path=='/api/send':
                if x.get('send') is not True:raise Problem('Action d’envoi explicite requise.')
                bid=s.create_batch(x['ids'],x['kind'],x['digest'])
                threading.Thread(target=s.process_batch,args=(bid,),daemon=True).start();result={'batch':bid}
            elif path=='/api/cancel':result=s.cancel(x['batch'])
            elif path=='/api/request':result=s.request(x['ids'],x['instruction'])
            elif path=='/api/import':
                # Migrate existing browser CRM; suppressions survive merging.
                rows=x['prospects']
                if not isinstance(rows,list) or len(rows)>1000:raise Problem('Export CRM invalide.')
                with s.db() as c:
                    for incoming in rows:
                        if not isinstance(incoming,dict) or not isinstance(incoming.get('id'),int):raise Problem('Fiche invalide.')
                        old=s.get(incoming['id']);change={k:incoming[k] for k in ['statut','prochaine_action','date_action','rdv','devis','montant','contact_verifie'] if k in incoming}
                        change['opposition']=bool(old.get('opposition') or incoming.get('opposition'))
                        s.save_prospect(old['id'],change)
                        # Import the existing notes without duplicating them.
                        p=s.get(old['id']);notes=incoming.get('historique',[])
                        if not isinstance(notes,list):raise Problem('Historique invalide.')
                        for note in notes:
                            if not isinstance(note,dict) or not isinstance(note.get('date'),str) or not isinstance(note.get('texte'),str):raise Problem('Note invalide.')
                            if note not in p.setdefault('historique',[]):p['historique'].append(note)
                        c.execute('UPDATE prospects SET data=? WHERE id=?',(json.dumps(p,ensure_ascii=False),p['id']))
                result={'ok':True}
            else:return self.output(404,{'error':'Introuvable.'})
            self.output(200,result)
        except (Problem,ValueError,TypeError,KeyError) as e:self.output(400,{'error':str(e)[:400]})
        except Exception:self.output(500,{'error':'Opération interrompue. Consultez l’état du lot avant toute nouvelle tentative.'})

def make_server(port=8766,store=None):
    srv=ThreadingHTTPServer(('127.0.0.1',port),Handler)
    srv.token=secrets.token_urlsafe(32);srv.store=store or Store(recover=True);return srv
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--port',type=int,default=8766);parser.add_argument('--db',type=Path);parser.add_argument('--open-browser',action='store_true');args=parser.parse_args()
    server=make_server(args.port,Store(args.db,recover=True))
    print(f'Devma — http://127.0.0.1:{server.server_port}',flush=True)
    print('Aucun email envoyé au démarrage. Ctrl+C pour arrêter ; le mot de passe SMTP reste en mémoire pendant cette session uniquement.',flush=True)
    if args.open_browser:
        import webbrowser
        webbrowser.open(f'http://127.0.0.1:{server.server_port}/')
    try:server.serve_forever()
    except KeyboardInterrupt:server.shutdown()
