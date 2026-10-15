"""CRM local Devma. No send occurs during import, initialization or drafting."""
from __future__ import annotations
import contextlib, hashlib, json, os, re, secrets, smtplib, sqlite3, ssl, threading, time, tempfile
from datetime import date, datetime, timedelta, timezone
from email.message import EmailMessage
from email.utils import format_datetime, make_msgid
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
EMAIL = re.compile(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?\.[A-Za-z]{2,63}")
SMTP_HOSTS = {'hostinger':'smtp.hostinger.com', 'titan':'smtp.titan.email', 'titan-eu':'smtp0101.titan.email'}
STAGES = ['À qualifier','Prêt à contacter','Contacté','Échange engagé','Rendez-vous','Devis envoyé','Gagné','Perdu','Opposition']
def now(): return datetime.now(timezone.utc).isoformat()
def valid_email(value): return isinstance(value,str) and len(value)<=254 and EMAIL.fullmatch(value) is not None
class Problem(ValueError): pass

class Store:
    def __init__(self, path=None, seed=None, recover=False):
        self.path = Path(path or ROOT/'data'/'crm.sqlite3')
        self.path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
        self.lock=threading.RLock(); self.worker_lock=threading.Lock(); self.credentials=None; self.local=threading.local()
        with self.db() as c:
            c.executescript('''CREATE TABLE IF NOT EXISTS prospects(id INTEGER PRIMARY KEY,data TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS settings(id INTEGER PRIMARY KEY CHECK(id=1),data TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS drafts(id INTEGER PRIMARY KEY,prospect INTEGER NOT NULL,kind TEXT NOT NULL,subject TEXT NOT NULL,body TEXT NOT NULL,version INTEGER NOT NULL DEFAULT 1,updated TEXT NOT NULL,UNIQUE(prospect,kind));
            CREATE TABLE IF NOT EXISTS batches(id TEXT PRIMARY KEY,state TEXT NOT NULL,created TEXT NOT NULL,started TEXT,finished TEXT);
            CREATE TABLE IF NOT EXISTS deliveries(id INTEGER PRIMARY KEY,batch TEXT NOT NULL,prospect INTEGER NOT NULL,kind TEXT NOT NULL,email TEXT NOT NULL,subject TEXT NOT NULL,body TEXT NOT NULL,fingerprint TEXT NOT NULL,state TEXT NOT NULL,message_id TEXT NOT NULL,detail TEXT NOT NULL DEFAULT '',sent TEXT,UNIQUE(batch,prospect));
            CREATE INDEX IF NOT EXISTS email_history ON deliveries(email,kind,state);
            CREATE TABLE IF NOT EXISTS requests(id INTEGER PRIMARY KEY,created TEXT NOT NULL,ids TEXT NOT NULL,instruction TEXT NOT NULL,state TEXT NOT NULL DEFAULT 'À traiter');''')
            c.execute('CREATE TABLE IF NOT EXISTS campaign_exports(id TEXT PRIMARY KEY,created TEXT NOT NULL,payload TEXT NOT NULL)')
            from quotes import init_schema
            init_schema(c)
            import clients
            clients.init_schema(c)
            if c.execute('SELECT count(*) FROM prospects').fetchone()[0]==0:
                source=seed if seed is not None else json.loads((ROOT/'prospects.json').read_text())
                for p in source:
                    p=dict(p);p.update(email='',email_source='',email_checked='',permission='',permission_note='',replied=False,bounced=False)
                    c.execute('INSERT INTO prospects VALUES(?,?)',(p['id'],json.dumps(p,ensure_ascii=False)))
            c.execute('INSERT OR IGNORE INTO settings VALUES(1,?)',(json.dumps(dict(sender='contact@devma.fr',name='Maël — Devma',signature='',privacy='',daily_limit=20,interval=15,followup_days=7)),))
            for row in c.execute('SELECT data FROM prospects').fetchall():
                clients.from_prospect(self,json.loads(row[0]))
            if recover:
                c.execute("UPDATE deliveries SET state='incertain',detail='Service interrompu pendant la remise SMTP ; vérifier la messagerie avant toute nouvelle action.' WHERE state='sending'")
                c.execute("UPDATE deliveries SET state='cancelled',detail='Service redémarré ; lot non repris automatiquement.' WHERE state='queued'")
                c.execute("UPDATE batches SET state='interrompu',finished=? WHERE state IN ('running','queued')",(now(),))
        try: os.chmod(self.path,0o600)
        except OSError: pass
    @contextlib.contextmanager
    def db(self):
        with self.lock:
            existing=getattr(self.local,'connection',None)
            if existing is not None:
                yield existing
                return
            c=sqlite3.connect(self.path,timeout=10);c.row_factory=sqlite3.Row
            self.local.connection=c
            try:yield c;c.commit()
            except Exception:c.rollback();raise
            finally:self.local.connection=None;c.close()
    def active(self):
        with self.db() as c:return c.execute("SELECT 1 FROM batches WHERE state IN ('queued','running')").fetchone() is not None
    def settings(self):
        with self.db() as c:return json.loads(c.execute('SELECT data FROM settings WHERE id=1').fetchone()[0])
    def set_settings(self,x):
        if self.active():raise Problem("Arrêtez le lot avant de modifier la messagerie.")
        s=self.settings()
        for k in ['sender','name','signature','privacy']:
            if k in x:
                if not isinstance(x[k],str):raise Problem('Champ texte attendu.')
                s[k]=x[k].strip()
        if not valid_email(s['sender']) or any(ch in s['name'] for ch in '\r\n'):raise Problem('Expéditeur invalide.')
        for k,lo,hi in [('daily_limit',1,100),('interval',5,120),('followup_days',1,90)]:
            if k in x:
                try:n=int(x[k])
                except (ValueError,TypeError):raise Problem('Nombre invalide.')
                if not lo<=n<=hi:raise Problem(f'{k} : valeur entre {lo} et {hi}.')
                s[k]=n
        with self.db() as c:c.execute('UPDATE settings SET data=? WHERE id=1',(json.dumps(s,ensure_ascii=False),))
        # Sender change invalidates a previous SMTP login.
        if self.credentials and self.credentials['sender']!=s['sender']:self.credentials=None
        return s
    def rows(self):
        with self.db() as c:return [json.loads(r[0]) for r in c.execute('SELECT data FROM prospects ORDER BY id')]
    def get(self,id):
        with self.db() as c:r=c.execute('SELECT data FROM prospects WHERE id=?',(int(id),)).fetchone()
        if not r:raise Problem('Entreprise introuvable.')
        return json.loads(r[0])
    def create_prospect(self,x):
        if 'id' in x:raise Problem('L’identifiant est attribué automatiquement à la nouvelle entreprise.')
        with self.db() as c:
            # Allocate within the same transaction as validation; failed forms leave no row.
            row=c.execute("INSERT INTO prospects(data) VALUES('{}')")
            p=dict.fromkeys(['entreprise','metier','zone','site','telephone','interlocuteur','source','observation','offre','angle','verification','priorite','email','email_source','email_checked','permission','permission_note','contact_verifie','rdv','devis','montant','date_action'],'')
            p.update(customer_kind='company',id=row.lastrowid,statut='À qualifier',opposition=False,replied=False,bounced=False,historique=[],prochaine_action='Qualifier le besoin et vérifier les coordonnées avant tout contact')
            c.execute('UPDATE prospects SET data=? WHERE id=?',(json.dumps(p,ensure_ascii=False),p['id']))
            return self.save_prospect(p['id'],x)
    def save_prospect(self,id,x):
        with self.db() as c:
            p=self.get(id)
            for key in ['customer_kind','entreprise','metier','zone','site','telephone','interlocuteur','source','observation','offre','angle','verification','priorite','email','email_source','email_checked','permission','permission_note','brevo_origin','brevo_consent_date','statut','prochaine_action','date_action','rdv','devis','montant','contact_verifie']:
                if key in x:
                    if not isinstance(x[key],str) or len(x[key])>2000:raise Problem('Champ invalide.')
                    p[key]=x[key].strip()
            if p.get('customer_kind','company') not in ('individual','company','association','public','other'):raise Problem('Type de contact invalide.')
            if not p['entreprise'] or len(p['entreprise'])>200 or any(ch in p['entreprise'] for ch in '\r\n'):raise Problem('Renseignez un nom d’entreprise sur une ligne (200 caractères maximum).')
            for key,label in [('site','Le site'),('source','La source de l’observation')]:
                value=p.get(key,'')
                if value and (urlsplit(value).scheme not in ('https','http') or not urlsplit(value).netloc):raise Problem(label+' doit être une adresse HTTP ou HTTPS complète.')
            if p['email'] and not valid_email(p['email']):raise Problem('Une seule adresse email valide est attendue.')
            if p['email_source'] and (urlsplit(p['email_source']).scheme not in ('https','http') or not urlsplit(p['email_source']).netloc):raise Problem('Source publique HTTP ou HTTPS requise.')
            if p['email_checked']:
                try:checked=date.fromisoformat(p['email_checked'])
                except ValueError:raise Problem('Date de vérification invalide.')
                if checked>datetime.now(timezone.utc).date():raise Problem('La date de vérification ne peut pas être future.')
            if p['statut'] not in STAGES:raise Problem('Statut inconnu.')
            if p['permission'] not in ('','sollicité'):raise Problem('Autorisation inconnue.')
            if p.get('brevo_origin','') not in ('','public_web','opt_in'):raise Problem('Origine Brevo inconnue.')
            if p.get('brevo_consent_date'):
                try:consent=date.fromisoformat(p['brevo_consent_date'])
                except ValueError:raise Problem('Date d’accord Brevo invalide.')
                if consent>datetime.now(timezone.utc).date():raise Problem('La date d’accord ne peut pas être future.')
            for key in ['opposition','replied','bounced']:
                if key in x:
                    if not isinstance(x[key],bool):raise Problem('Case à cocher invalide.')
                    p[key]=x[key]
            if p.get('opposition') or p['statut']=='Opposition':
                p.update(opposition=True,statut='Opposition',prochaine_action='Ne plus contacter',date_action='')
            if x.get('note'):
                if not isinstance(x['note'],str) or len(x['note'])>4000:raise Problem('Note trop longue.')
                p.setdefault('historique',[]).append(dict(date=now(),texte=x['note']))
            c.execute('UPDATE prospects SET data=? WHERE id=?',(json.dumps(p,ensure_ascii=False),p['id']))
            import clients
            clients.from_prospect(self,p)
            return p
    def save_estimates(self,ids,config):
        from estimates import calculate
        from handoff import validate_ids
        validate_ids(ids);estimate=calculate(config);estimate['saved_at']=now()
        with self.db() as c:
            for id in ids:
                p=self.get(id);p['estimation']=estimate
                c.execute('UPDATE prospects SET data=? WHERE id=?',(json.dumps(p,ensure_ascii=False),id))
        return dict(updated=len(ids),estimate=estimate)
    def export_handoff(self,ids,kind='initial'):
        from handoff import export_bundle
        return export_bundle(self,ids,kind)
    def review_handoff(self,bundle):
        from handoff import review_bundle
        return review_bundle(self,bundle)
    def history(self,id=None):
        with self.db() as c:
            sql='SELECT * FROM deliveries';args=[]
            if id is not None:sql+=' WHERE prospect=?';args=[int(id)]
            return [dict(r) for r in c.execute(sql+' ORDER BY id DESC LIMIT 250',args)]
    def drafts(self,id=None):
        with self.db() as c:
            return [dict(r) for r in c.execute('SELECT * FROM drafts'+(' WHERE prospect=?' if id is not None else '')+' ORDER BY id',([] if id is None else [int(id)]))]
    def write_draft(self,id,kind,subject,body):
        self.get(id)
        if kind not in ('initial','relance1','relance2'):raise Problem('Type de message invalide.')
        if not isinstance(subject,str) or not subject.strip() or len(subject)>180 or '\n'in subject or '\r'in subject:raise Problem('Objet invalide.')
        if not isinstance(body,str) or not body.strip() or len(body)>15000:raise Problem('Corps invalide.')
        with self.db() as c:
            c.execute('''INSERT INTO drafts(prospect,kind,subject,body,updated) VALUES(?,?,?,?,?) ON CONFLICT(prospect,kind) DO UPDATE SET subject=excluded.subject,body=excluded.body,version=version+1,updated=excluded.updated''',(int(id),kind,subject.strip(),body.strip(),now()))
    def prepare(self,ids,kind):
        if kind not in ('initial','relance1','relance2'):raise Problem('Type inconnu.')
        for id in ids:
            p=self.get(id);name=p['entreprise']
            if kind=='initial':
                subject=f'Vos prestations — {name}'[:180]
                context=f"Point de départ de ma proposition : {p['observation']}\n\n" if p['observation'] else ''
                angle=f" Voici une piste à examiner ensemble : {p['angle']}" if p['angle'] else ''
                source=f"\n\nSource de l’observation : {p['source']}" if p['source'] and p['observation'] else ''
                settings=self.settings()
                intro=settings.get('commercial_intro','Je prépare Devma, une activité de création de sites pour les artisans.')
                proposal=settings.get('commercial_proposal',f"Si un projet de site est d’actualité pour {name}, je peux vous montrer une démonstration et en discuter pendant quinze minutes. Cela vous serait-il utile ?")
                body=f"Bonjour,\n\n{context}{intro}{angle}\n\n{proposal}{source}"
            elif kind=='relance1':
                subject=f'Suite à mon message — {name}'[:180]
                body=f"Bonjour,\n\nJe reviens sur mon précédent message concernant la présentation des prestations de {name}. La piste proposée était : {p['angle']}\n\nSi vous avez un besoin en ce moment, je peux vous présenter un exemple lors d’un échange de quinze minutes. Sinon, dites-le-moi et je clôturerai ce suivi."
            else:
                subject=f'Dernier suivi — {name}'[:180]
                body=f"Bonjour,\n\nDernier message à propos de mon idée pour {name}. Sans besoin actuel de votre côté, je clôture ce suivi. Vous pourrez me répondre si le sujet devient utile plus tard.\n\nBonne continuation."
            # Preserve existing edits; regenerating must be explicit through write_draft.
            if not any(d['kind']==kind for d in self.drafts(id)):self.write_draft(id,kind,subject,body)
        return self.drafts()
    def rendered_body(self,body):
        s=self.settings()
        return body.strip()+'\n\n'+s['signature'].strip()+'\n\n'+s['privacy'].strip()+f"\n\nPour ne plus recevoir de message de ma part, répondez simplement « ne plus me contacter » à {s['sender']}."
    def eligibility(self,p,kind):
        reasons=[];email=p.get('email','').lower()
        if not valid_email(email):reasons.append('Adresse email manquante ou invalide')
        if not p.get('email_source') or not p.get('email_checked'):reasons.append('Adresse à revérifier et sourcer')
        if p.get('permission')!='sollicité' or not p.get('permission_note'):reasons.append('Accord ou demande du destinataire non documenté (conditions fournisseur)')
        if p.get('opposition'):reasons.append('Opposition enregistrée')
        if p.get('bounced'):reasons.append('Adresse signalée en échec')
        if p.get('replied'):reasons.append('Réponse reçue : suivi manuel à adapter')
        if p['statut'] in ('Gagné','Perdu','Opposition'):reasons.append('Dossier clôturé')
        # Suppress across companies sharing the same address.
        for other in self.rows():
            if email and other.get('email','').lower()==email:
                if other.get('opposition'):reasons.append('Opposition sur une autre fiche avec cette adresse')
                if other.get('replied'):reasons.append('Réponse sur une autre fiche avec cette adresse')
                if other.get('bounced'):reasons.append('Échec sur une autre fiche avec cette adresse')
        with self.db() as c:
            same=c.execute("SELECT 1 FROM deliveries WHERE email=? AND kind=? AND state IN ('queued','sending','accepted','incertain')",(email,kind)).fetchone()
            if same:reasons.append('Message déjà remis, en attente ou résultat incertain')
            if kind!='initial':
                previous='initial' if kind=='relance1' else 'relance1'
                h=c.execute("SELECT sent FROM deliveries WHERE email=? AND kind=? AND state='accepted' ORDER BY id DESC LIMIT 1",(email,previous)).fetchone()
                if not h:reasons.append('Message précédent non remis')
                elif datetime.fromisoformat(h[0])+timedelta(days=self.settings()['followup_days'])>datetime.now(timezone.utc):reasons.append('Relance pas encore due')
        return list(dict.fromkeys(reasons))
    def preview(self,ids,kind):
        if kind not in ('initial','relance1','relance2'):raise Problem('Type invalide.')
        if not isinstance(ids,list) or not ids or len(ids)>100 or len(set(ids))!=len(ids):raise Problem('Sélection de 1 à 100 entreprises distinctes attendue.')
        seen=set();items=[]
        for id in ids:
            p=self.get(id);draft=next((d for d in self.drafts(id) if d['kind']==kind),None);reasons=self.eligibility(p,kind)
            if not draft:reasons.append('Brouillon à préparer')
            email=p.get('email','').lower()
            if email and email in seen:reasons.append('Adresse répétée dans la sélection')
            seen.add(email)
            items.append(dict(id=p['id'],entreprise=p['entreprise'],email=email,kind=kind,subject=draft['subject'] if draft else '',body=self.rendered_body(draft['body']) if draft else '',reasons=reasons))
        digest=hashlib.sha256(json.dumps({'items':items,'sender':self.settings()['sender'],'name':self.settings()['name']},sort_keys=True,ensure_ascii=False).encode()).hexdigest()
        return dict(items=items,digest=digest,ready=sum(not x['reasons'] for x in items))
    def create_batch(self,ids,kind,digest):
        with self.db() as c:
            preview=self.preview(ids,kind)
            if preview['digest']!=digest:raise Problem('Le contenu ou une fiche a changé. Actualisez l’aperçu.')
            if any(i['reasons'] for i in preview['items']):raise Problem('Certaines fiches ne sont pas prêtes ; corrigez ou retirez-les de la sélection.')
            s=self.settings()
            if not s['signature'] or not s['privacy']:raise Problem('Complétez signature et information sur les données.')
            if not self.credentials:raise Problem('Connectez la messagerie dans Réglages.')
            cutoff=(datetime.now(timezone.utc)-timedelta(hours=24)).isoformat()
            count=c.execute("SELECT count(*) FROM deliveries WHERE (state IN ('accepted','incertain') AND sent>=?) OR state IN ('queued','sending')",(cutoff,)).fetchone()[0]
            if count+len(ids)>s['daily_limit']:raise Problem('Plafond local sur 24 heures atteint. Adapter les lots aux limites réelles de la boîte.')
            bid=secrets.token_urlsafe(18);c.execute('INSERT INTO batches(id,state,created) VALUES(?,?,?)',(bid,'queued',now()))
            for item in preview['items']:
                c.execute('INSERT INTO deliveries(batch,prospect,kind,email,subject,body,fingerprint,state,message_id) VALUES(?,?,?,?,?,?,?,?,?)',(bid,item['id'],kind,item['email'],item['subject'],item['body'],digest,'queued',make_msgid(domain=s['sender'].split('@')[1])))
            return bid
    def connect(self,provider,password):
        if self.active():raise Problem("Arrêtez le lot avant de changer la connexion.")
        if provider not in SMTP_HOSTS:raise Problem('Fournisseur inconnu.')
        if not isinstance(password,str) or not password:raise Problem('Mot de passe requis dans ce formulaire local.')
        s=self.settings();credentials=dict(provider=provider,host=SMTP_HOSTS[provider],password=password,sender=s['sender'])
        try:
            with smtplib.SMTP_SSL(credentials['host'],465,context=ssl.create_default_context(),timeout=15) as smtp:
                smtp.login(credentials['sender'],password)
        except smtplib.SMTPAuthenticationError:raise Problem('Authentification refusée. Vérifiez le fournisseur et le mot de passe d’application éventuel.')
        except (smtplib.SMTPException,OSError):raise Problem('Connexion SMTP impossible. Vérifiez le serveur indiqué dans votre compte.')
        self.credentials=credentials
        return dict(connected=True,provider=provider)
    def deliver(self,item):
        creds=self.credentials
        if not creds:raise Problem('Messagerie déconnectée.')
        msg=EmailMessage();s=self.settings()
        msg['From']=f"{s['name']} <{creds['sender']}>";msg['To']=item['email'];msg['Subject']=item['subject']
        msg['Reply-To']=creds['sender'];msg['Date']=format_datetime(datetime.now(timezone.utc));msg['Message-ID']=item['message_id']
        msg['List-Unsubscribe']=f"<mailto:{creds['sender']}?subject=Ne%20plus%20me%20contacter>";msg.set_content(item['body'])
        # Only one recipient per message. SMTP success means acceptance, not inbox delivery.
        with smtplib.SMTP_SSL(creds['host'],465,context=ssl.create_default_context(),timeout=20) as smtp:
            smtp.login(creds['sender'],creds['password'])
            refused=smtp.send_message(msg,from_addr=creds['sender'],to_addrs=[item['email']])
            if refused:raise smtplib.SMTPRecipientsRefused(refused)
    def process_batch(self,bid,transport=None,pause=True):
        with self.worker_lock:
            with self.db() as c:
                if c.execute('SELECT state FROM batches WHERE id=?',(bid,)).fetchone()[0]!='queued':return
                c.execute("UPDATE batches SET state='running',started=? WHERE id=?",(now(),bid))
                ids=[r[0] for r in c.execute("SELECT id FROM deliveries WHERE batch=? AND state='queued' ORDER BY id",(bid,))]
            for index,did in enumerate(ids):
                with self.db() as c:
                    item=dict(c.execute('SELECT * FROM deliveries WHERE id=?',(did,)).fetchone())
                    batch=c.execute('SELECT state FROM batches WHERE id=?',(bid,)).fetchone()[0]
                    if item['state']!='queued':continue
                    p=self.get(item['prospect'])
                    blocked=p.get('opposition') or p.get('replied') or p.get('bounced') or p.get('permission')!='sollicité' or p.get('email','').lower()!=item['email'] or p['statut'] in ('Gagné','Perdu','Opposition')
                    blocked=blocked or any(o.get('email','').lower()==item['email'] and (o.get('opposition') or o.get('replied') or o.get('bounced')) for o in self.rows())
                    if blocked or batch=='cancelled':
                        c.execute("UPDATE deliveries SET state='cancelled',detail='Annulé ou fiche modifiée avant envoi' WHERE id=?",(did,));continue
                    c.execute("UPDATE deliveries SET state='sending',sent=? WHERE id=?",(now(),did))
                try:
                    (transport or self.deliver)(item);state='accepted';detail='Accepté par le serveur SMTP ; réception en boîte non confirmée.'
                except smtplib.SMTPRecipientsRefused:state='failed';detail='Destinataire refusé par le serveur SMTP.'
                except smtplib.SMTPAuthenticationError:state='failed';detail='Authentification SMTP refusée.'
                except smtplib.SMTPDataError:state='failed';detail='Message refusé par le serveur SMTP.'
                except Exception:state='incertain';detail='Résultat SMTP incertain ; vérifier la boîte et le fournisseur avant de réessayer.'
                with self.db() as c:
                    c.execute('UPDATE deliveries SET state=?,detail=?,sent=? WHERE id=?',(state,detail,now(),did))
                    p=self.get(item['prospect'])
                    p.setdefault('historique',[]).append(dict(date=now(),texte=f"{item['kind']} à {item['email']} : {detail}"))
                    if state=='accepted' and not p.get('opposition') and not p.get('replied'):
                        if p['statut'] in ('À qualifier','Prêt à contacter','Contacté'):p['statut']='Contacté'
                        p['date_action']=(datetime.now(timezone.utc)+timedelta(days=self.settings()['followup_days'])).date().isoformat() if item['kind']!='relance2' else ''
                        p['prochaine_action']='Vérifier les réponses avant relance' if item['kind']!='relance2' else 'Fin des relances'
                    if state=='failed' and 'Destinataire refusé' in detail:p['bounced']=True
                    c.execute('UPDATE prospects SET data=? WHERE id=?',(json.dumps(p,ensure_ascii=False),p['id']))
                    # Halt remainder on any failure/unknown outcome. No automatic retry.
                    if state!='accepted':
                        c.execute("UPDATE deliveries SET state='cancelled',detail='Lot arrêté après un échec ou résultat incertain' WHERE batch=? AND state='queued'",(bid,))
                        break
                if pause and index<len(ids)-1:time.sleep(self.settings()['interval'])
            with self.db() as c:
                existing=c.execute('SELECT state FROM batches WHERE id=?',(bid,)).fetchone()[0]
                c.execute('UPDATE batches SET state=?,finished=? WHERE id=?',('terminé' if existing!='cancelled' else 'cancelled',now(),bid))
    def cancel(self,bid):
        with self.db() as c:
            c.execute("UPDATE batches SET state='cancelled' WHERE id=?",(bid,))
            c.execute("UPDATE deliveries SET state='cancelled',detail='Arrêt demandé' WHERE batch=? AND state='queued'",(bid,))
        return {'ok':True,'note':'Les messages déjà remis ou en cours ne peuvent pas être rappelés.'}
    def request(self,ids,instruction):
        if not ids or len(ids)>100 or not isinstance(instruction,str) or not instruction.strip() or len(instruction)>4000:raise Problem('Sélection et instruction requises.')
        for id in ids:self.get(id)
        with self.db() as c:
            cur=c.execute('INSERT INTO requests(created,ids,instruction) VALUES(?,?,?)',(now(),json.dumps(ids),instruction.strip()))
            return dict(id=cur.lastrowid,state='À traiter')
    def backup(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'backup.sqlite3'
            with self.db() as source:
                target=sqlite3.connect(path)
                try:source.backup(target)
                finally:target.close()
            return path.read_bytes()
    def snapshot(self):
        with self.db() as c:
            batches=[dict(r) for r in c.execute('SELECT * FROM batches ORDER BY created DESC LIMIT 30')]
            requests=[dict(r) for r in c.execute('SELECT * FROM requests ORDER BY id DESC LIMIT 50')]
            all_history=[dict(r) for r in c.execute('SELECT * FROM deliveries ORDER BY id')]
            from metrics import build_dashboard
            prospects=self.rows();drafts=self.drafts();settings=self.settings()
            dashboard=build_dashboard(prospects,drafts,all_history,settings)
            from estimates import catalog
            from quotes import listing,profile,profile_errors,templates,common_conditions
            quote_rows=listing(self);dashboard['legacy_quotes']=dashboard['quotes'];dashboard['quotes']=sum(q['state']!='draft' for q in quote_rows);dashboard['quote_drafts']=sum(q['state']=='draft' for q in quote_rows)
            import clients
            return dict(clients=clients.snapshot(self),prospects=prospects,drafts=drafts,history=self.history(),settings=settings,batches=batches,requests=requests,dashboard=dashboard,quotes=quote_rows,business=profile(self),business_errors=profile_errors(profile(self)),quote_templates=templates(),quote_conditions=common_conditions(self),estimate_catalog=catalog(),smtp=dict(connected=bool(self.credentials),provider=self.credentials['provider'] if self.credentials else None))
