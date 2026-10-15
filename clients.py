"""Client records and one-use intake invitations. No email sending or public exposure."""
import os,tempfile,copy,hashlib,hmac,io,json,re,secrets,time,urllib.request,urllib.error,zipfile
from datetime import datetime,timedelta,timezone
from pathlib import Path
from urllib.parse import urlsplit

ROOT=Path(__file__).resolve().parent
FIELDS={'name':'Nom complet / raison sociale','trade_name':'Nom commercial','activity':'Activité','contact':'Interlocuteur','contact_role':'Fonction de l’interlocuteur','email':'Email','phone':'Téléphone','website':'Site internet','address':'Adresse de facturation','postcode':'Code postal','city':'Ville','country':'Pays (code à deux lettres)','siren':'SIREN','siret':'SIRET','vat_number':'Numéro de TVA'}
SCHEMA='devma-client-intake/v1'
def stamp():return datetime.now(timezone.utc).isoformat()
def clock():return int(time.time())
def init_schema(c):
 c.executescript('''CREATE TABLE IF NOT EXISTS clients(id INTEGER PRIMARY KEY,version INTEGER NOT NULL,created TEXT NOT NULL,updated TEXT NOT NULL,deleted_at TEXT,data TEXT NOT NULL,prospect_id INTEGER UNIQUE);
 CREATE TABLE IF NOT EXISTS client_invites(id TEXT PRIMARY KEY,client_id INTEGER NOT NULL,mode TEXT NOT NULL,salt TEXT NOT NULL,code_hash TEXT NOT NULL,created INTEGER NOT NULL,expires INTEGER NOT NULL,state TEXT NOT NULL,attempts INTEGER NOT NULL DEFAULT 0,locked_until INTEGER NOT NULL DEFAULT 0,privacy TEXT NOT NULL);
 CREATE UNIQUE INDEX IF NOT EXISTS one_active_client_invite ON client_invites(client_id) WHERE state='active';
 CREATE TABLE IF NOT EXISTS client_submissions(id TEXT PRIMARY KEY,invite TEXT UNIQUE NOT NULL,client_id INTEGER NOT NULL,created INTEGER NOT NULL,data TEXT NOT NULL,state TEXT NOT NULL DEFAULT 'pending',decided TEXT);
 CREATE TABLE IF NOT EXISTS client_intake_limits(bucket TEXT PRIMARY KEY,started INTEGER NOT NULL,attempts INTEGER NOT NULL);
 CREATE TABLE IF NOT EXISTS client_events(id INTEGER PRIMARY KEY,client_id INTEGER NOT NULL,created TEXT NOT NULL,event TEXT NOT NULL);''')
def clean(x,public=False):
 if not isinstance(x,dict) or set(x)-set(FIELDS)-({'notes','kind','relationship'} if not public else set()):raise ValueError('Champs de fiche client non autorisés.')
 d={}
 if not public:
  d['kind']=x.get('kind','company');d['relationship']=x.get('relationship','client')
  if d['kind'] not in ('individual','company','association','public','other') or d['relationship'] not in ('client','beneficiary','member','participant','partner'):raise ValueError('Type de contact ou relation invalide.')
 for k in [*FIELDS]+([] if public else ['notes']):
  value=x.get(k,'');limit=4000 if k=='notes' else 1000 if k=='address' else 300
  if not isinstance(value,str) or len(value)>limit or any(ord(ch)<32 and ch not in '\n\t' for ch in value):raise ValueError('Champ client invalide ou trop long.')
  d[k]=value.strip()
 if not d['name'] or len(d['name'])>200 or '\n' in d['name']:raise ValueError('Renseigner le nom légal du client.')
 if d['email'] and not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',d['email']):raise ValueError('Email client invalide.')
 if public and not d['email']:raise ValueError('Renseigner un email de contact.')
 if d['website'] and (urlsplit(d['website']).scheme not in ('http','https') or not urlsplit(d['website']).netloc):raise ValueError('Le site doit être une adresse HTTP ou HTTPS.')
 d['country']=(d['country'] or 'FR').upper()
 if not re.fullmatch('[A-Z]{2}',d['country']):raise ValueError('Code pays à deux lettres attendu.')
 for k,n in [('siren',9),('siret',14)]:
  d[k]=re.sub(r'\s','',d[k])
  if d[k] and not re.fullmatch(r'\d{'+str(n)+'}',d[k]):raise ValueError(k.upper()+' : format invalide.')
 if d['siret'] and d['siren'] and not d['siret'].startswith(d['siren']):raise ValueError('SIRET et SIREN incohérents.')
 if not public and d['kind']=='individual':
  for k in ('siren','siret','vat_number','trade_name'):d[k]=''
 return d

def get(s,id,deleted=False):
 if type(id) is not int:raise ValueError('Identifiant client invalide.')
 with s.db() as c:r=c.execute('SELECT * FROM clients WHERE id=?',(id,)).fetchone()
 if not r or (r['deleted_at'] and not deleted):raise ValueError('Client introuvable ou supprimé.')
 q=dict(r);q['data']=json.loads(q['data']);return q

def record(c,id,event):c.execute('INSERT INTO client_events(client_id,created,event) VALUES(?,?,?)',(id,stamp(),event))
def create(s,data,prospect_id=None):
 d=clean(data);when=stamp()
 with s.db() as c:
  if not c.in_transaction:c.execute('BEGIN IMMEDIATE')
  if prospect_id is not None:
   existing=c.execute('SELECT id FROM clients WHERE prospect_id=?',(prospect_id,)).fetchone()
   if existing:return get(s,existing[0],True)
  r=c.execute('INSERT INTO clients(version,created,updated,data,prospect_id) VALUES(1,?,?,?,?)',(when,when,json.dumps(d,ensure_ascii=False),prospect_id));record(c,r.lastrowid,'created')
  return get(s,r.lastrowid)
def from_prospect(s,p):
 if p.get('statut')!='Gagné':return
 mapping={'name':'entreprise','activity':'metier','contact':'interlocuteur','email':'email','phone':'telephone','website':'site'}
 return create(s,{**{k:p.get(v,'') for k,v in mapping.items()},'country':'FR','kind':p.get('customer_kind','company')},p['id'])
def save(s,id,data,version):
 d=clean(data)
 with s.db() as c:
  if not c.in_transaction:c.execute('BEGIN IMMEDIATE')
  q=get(s,id)
  if type(version) is not int or q['version']!=version:raise ValueError('La fiche client a changé. Fermer puis rouvrir avant de modifier.')
  c.execute('UPDATE clients SET data=?,version=version+1,updated=? WHERE id=?',(json.dumps(d,ensure_ascii=False),stamp(),id));record(c,id,'updated')
 return get(s,id)
def remove(s,id,version):
 with s.db() as c:
  if not c.in_transaction:c.execute('BEGIN IMMEDIATE')
  q=get(s,id)
  if type(version) is not int or q['version']!=version:raise ValueError('La fiche a changé. Recharger avant suppression.')
  revoke_for_client(s,id)
  c.execute('UPDATE clients SET deleted_at=?,updated=?,version=version+1 WHERE id=?',(stamp(),stamp(),id));record(c,id,'deleted')
 return {'ok':True}
def restore(s,id):
 with s.db() as c:
  if not c.in_transaction:c.execute('BEGIN IMMEDIATE')
  q=get(s,id,True)
  if q['deleted_at']:c.execute('UPDATE clients SET deleted_at=NULL,updated=?,version=version+1 WHERE id=?',(stamp(),id));record(c,id,'restored')
 return get(s,id)

def config_path(s):return s.path.parent/'client-portal-secret.json'
def write_config(s,cfg):
 path=config_path(s);fd,name=tempfile.mkstemp(prefix='.portal-',dir=path.parent)
 try:
  with os.fdopen(fd,'w') as out:json.dump(cfg,out);out.flush();os.fsync(out.fileno())
  os.replace(name,path)
 finally:
  if os.path.exists(name):os.unlink(name)
def private_config(s):
 p=config_path(s)
 return json.loads(p.read_text()) if p.exists() else None
def config_status(s):
 cfg=private_config(s)
 return {'prepared':bool(cfg),'connected':bool(cfg and cfg.get('connected')),'base_url':cfg.get('base_url','') if cfg else '', 'controller':cfg.get('controller','') if cfg else ''}
def remote(cfg,action,**payload):
 body=json.dumps(dict(action=action,**payload),ensure_ascii=False).encode();request=urllib.request.Request(cfg['base_url']+'/api.php',data=body,headers={'Authorization':'Bearer '+cfg['key'],'Content-Type':'application/json'},method='POST')
 # Never follow redirects carrying the admin key to another host.
 class NoRedirect(urllib.request.HTTPRedirectHandler):
  def redirect_request(self,*a,**k):return None
 try:
  with urllib.request.build_opener(NoRedirect).open(request,timeout=15) as r:
   content=r.read(1000001)
   if len(content)>1000000:raise ValueError('Réponse du portail trop volumineuse.')
   result=json.loads(content)
 except Exception:raise ValueError('Portail Hostinger indisponible ou connexion refusée. Aucun envoi de mail effectué.') from None
 if not isinstance(result,dict) or result.get('schema')!=SCHEMA or not result.get('ok'):raise ValueError('Réponse du portail Hostinger invalide.')
 return result

def privacy(controller):return f'Responsable : {controller}. Contact pour les données : contact@devma.fr. Finalité : constituer ou actualiser votre fiche pour la relation professionnelle avec Devma. Base : intérêt légitime de gestion des contacts professionnels ; mesures précontractuelles ou contrat lorsque vous êtes personnellement partie à la relation. Destinataires : Devma et son hébergeur Hostinger pour le formulaire, sans usage publicitaire automatique. La réponse est retirée du portail après récupération confirmée ; les réponses non récupérées de plus de 30 jours sont purgées lors des accès au portail ou par la tâche quotidienne de purge si elle est activée ; la fiche validée est conservée pendant la relation puis selon les obligations et durées applicables. Les champs marqués obligatoires sont nécessaires pour identifier la fiche et vous répondre. Vous pouvez demander accès, rectification, effacement, limitation et, selon la base applicable, opposition ou portabilité, à contact@devma.fr ; réclamation possible auprès de la CNIL. Ne saisissez aucun mot de passe, donnée bancaire ou donnée sensible.'
def prepare_bundle(s,base_url,controller,confirmed):
 u=urlsplit(base_url)
 if u.scheme!='https' or not (u.hostname=='devma.fr' or (u.hostname or '').endswith('.devma.fr')) or u.username or u.password or u.port not in (None,443) or u.query or u.fragment or u.path.rstrip('/')!='/fiche-client':raise ValueError('Utiliser https://devma.fr/fiche-client (ou un sous-domaine de devma.fr).')
 if not isinstance(controller,str) or not 3<=len(controller.strip())<=300 or confirmed is not True:raise ValueError('Renseigner et vérifier l’identité réelle du responsable des données avant préparation du portail public.')
 previous=private_config(s);cfg=dict(base_url=base_url.rstrip('/'),controller=controller.strip(),key=previous['key'] if previous else secrets.token_urlsafe(32),connected=False)
 if previous and previous.get('connected') and (previous['base_url']!=cfg['base_url'] or previous['controller']!=cfg['controller']):raise ValueError('Un portail est déjà connecté. Révoquer les invitations et préparer la migration avant de changer son adresse ou son responsable.')
 if previous and previous.get('connected'):cfg['connected']=True
 payload=dict(admin_key=cfg['key'],origin='https://'+u.netloc,controller=cfg['controller'],privacy=privacy(cfg['controller']),schema=SCHEMA)
 import base64
 php="<?php\nreturn json_decode(base64_decode('"+base64.b64encode(json.dumps(payload,ensure_ascii=False).encode()).decode()+"'),true);\n"
 out=io.BytesIO()
 with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
  for p in (ROOT/'hostinger-portal').rglob('*'):
   if p.is_file():z.write(p,Path('public_html/fiche-client')/p.relative_to(ROOT/'hostinger-portal'))
  z.writestr('devma-client-private/config.php',php)
  z.write(ROOT/'hostinger-private'/'purge.php','devma-client-private/purge.php')
  z.writestr('INSTALLATION.txt','Le dossier devma-client-private doit être placé À CÔTÉ de public_html, jamais à l’intérieur. Le contenu de public_html/fiche-client va dans le sous-dossier fiche-client de public_html. Ne pas remplacer votre site. Ce ZIP contient une clé secrète : ne pas le transmettre à un client ou au chat. PHP 8.1+ et accès en écriture au dossier privé requis. Après dépôt, utiliser Tester la connexion dans le dashboard. Aucun autre contenu du CRM ne doit être publié. Voir CLIENTS-ET-FORMULAIRE.md.\n')
 write_config(s,cfg)
 return out.getvalue()
def connect(s):
 cfg=private_config(s)
 if not cfg:raise ValueError('Préparer puis installer le dossier Hostinger avant connexion.')
 remote(cfg,'health');cfg['connected']=True;write_config(s,cfg);return config_status(s)

def normalize_code(value):return re.sub(r'[\s-]','',str(value)).upper()
def digest(salt,code):return hashlib.sha256((salt+normalize_code(code)).encode()).hexdigest()
def invite_create(s,id,mode):
 with s.db() as c:
  if not c.in_transaction:c.execute('BEGIN IMMEDIATE')
  get(s,id)
  if mode not in ('local','remote'):raise ValueError('Mode d’invitation invalide.')
  cfg=private_config(s)
  if mode=='remote' and not (cfg and cfg.get('connected')):raise ValueError('Le formulaire Hostinger doit être installé et connecté avant de créer un lien client distant.')
  token=secrets.token_urlsafe(24);code=''.join(secrets.choice('ABCDEFGHJKLMNPQRSTUVWXYZ23456789') for _ in range(12));salt=secrets.token_hex(16);on=clock();notice=privacy(cfg['controller']) if mode=='remote' else privacy('Devma — DÉMONSTRATION LOCALE UNIQUEMENT').replace('Devma et son hébergeur Hostinger pour le formulaire','Devma sur ce Mac (test local sans hébergeur)')
  payload=dict(id=token,salt=salt,code_hash=digest(salt,code),expires=on+7*86400,client_ref=str(id),privacy=notice)
  # Revoke old invitations before providing a new one. Remote revocation must succeed.
  revoke_for_client(s,id)
  if mode=='remote':remote(cfg,'create',invitation=payload)
  with s.db() as c:c.execute('INSERT INTO client_invites(id,client_id,mode,salt,code_hash,created,expires,state,privacy) VALUES(?,?,?,?,?,?,?,?,?)',(token,id,mode,salt,payload['code_hash'],on,payload['expires'],'active',notice));record(c,id,'invitation_created')
  return dict(id=token,mode=mode,code='-'.join(code[i:i+4] for i in range(0,12,4)),expires=payload['expires'],path='/fiche-client/#'+token,url=cfg['base_url']+'/#'+token if mode=='remote' else None)
def revoke_for_client(s,id):
 with s.db() as c:
  if not c.in_transaction:c.execute('BEGIN IMMEDIATE')
  with s.db() as c:rows=[dict(r) for r in c.execute("SELECT * FROM client_invites WHERE client_id=? AND state='active'",(id,))]
  cfg=private_config(s)
  for q in rows:
   if q['mode']=='remote':
    if not cfg:raise ValueError('Configuration Hostinger requise pour révoquer le lien actif.')
    remote(cfg,'revoke',id=q['id'])
  with s.db() as c:c.execute("UPDATE client_invites SET state='revoked' WHERE client_id=? AND state='active'",(id,))
  return {'ok':True}
 
def intake(s,x,bucket='local'):
 if not isinstance(x,dict) or x.get('action') not in ('check','submit'):raise ValueError('Requête de formulaire invalide.')
 token=x.get('id','');code=x.get('code','')
 if not isinstance(token,str) or not re.fullmatch('[A-Za-z0-9_-]{32}',token) or not isinstance(code,str) or len(code)>40:raise ValueError('Invitation indisponible ou code incorrect.')
 at=clock();failure=None;answer=None
 # Failed attempts MUST be committed, so do not raise inside this transaction.
 with s.db() as c:
  c.execute('BEGIN IMMEDIATE');c.execute('DELETE FROM client_intake_limits WHERE started<?',(at-900,))
  row=c.execute('SELECT * FROM client_intake_limits WHERE bucket=?',(bucket,)).fetchone()
  if row and row['attempts']>=30:failure='Trop d’essais. Réessayer dans quinze minutes.'
  else:
   c.execute('INSERT INTO client_intake_limits VALUES(?,?,1) ON CONFLICT(bucket) DO UPDATE SET attempts=attempts+1',(bucket,at))
   q=c.execute("SELECT * FROM client_invites WHERE id=? AND mode='local'",(token,)).fetchone()
   if not q or q['state']!='active' or q['expires']<=at or q['locked_until']>at:failure='Invitation indisponible, expirée, déjà utilisée ou temporairement bloquée.'
   elif not hmac.compare_digest(q['code_hash'],digest(q['salt'],code)):
    n=q['attempts']+1;c.execute('UPDATE client_invites SET attempts=?,locked_until=? WHERE id=?',(0 if n>=5 else n,at+900 if n>=5 else 0,token));failure='Invitation indisponible ou code incorrect. Après cinq erreurs, patienter quinze minutes.'
   elif x['action']=='check':answer={'ok':True,'privacy':q['privacy']}
   else:
    # Validate before consuming a correct invitation; invalid fields can be corrected.
    try:
     data=clean(x.get('data'),True);client=get(s,q['client_id'])
    except ValueError as e:failure=str(e)
    if failure is None:
     submission=secrets.token_hex(16)
     c.execute('INSERT INTO client_submissions(id,invite,client_id,created,data) VALUES(?,?,?,?,?)',(submission,token,q['client_id'],at,json.dumps(data,ensure_ascii=False)))
     c.execute("UPDATE client_invites SET state='used' WHERE id=?",(token,));record(c,client['id'],'submission_received');answer={'ok':True}
 if failure:raise ValueError(failure)
 return answer

def sync(s):
 cfg=private_config(s)
 if not cfg or not cfg.get('connected'):raise ValueError('Connecter le formulaire Hostinger avant récupération des réponses.')
 rows=remote(cfg,'submissions').get('submissions',[])
 if not isinstance(rows,list) or len(rows)>100:raise ValueError('Réponse du portail invalide.')
 count=0
 for row in rows:
  if not isinstance(row,dict):raise ValueError('Réponse client invalide.')
  data=clean(row.get('data'),True)
  with s.db() as c:
   if not c.in_transaction:c.execute('BEGIN IMMEDIATE')
   q=c.execute("SELECT * FROM client_invites WHERE id=? AND mode='remote'",(row.get('invite'),)).fetchone()
   if not q:raise ValueError('Réponse reçue pour une invitation locale inconnue.')
   if not re.fullmatch('[a-f0-9]{32}',str(row.get('id',''))):raise ValueError('Référence de réponse invalide.')
   try:client=get(s,q['client_id'])
   except ValueError:client=None
   state='pending' if client else 'rejected'
   inserted=c.execute('INSERT OR IGNORE INTO client_submissions(id,invite,client_id,created,data,state) VALUES(?,?,?,?,?,?)',(row['id'],q['id'],q['client_id'],clock(),json.dumps(data,ensure_ascii=False),state));count+=inserted.rowcount
   c.execute("UPDATE client_invites SET state='used' WHERE id=?",(q['id'],))
  remote(cfg,'ack',id=row['id']) # Data is already committed locally; retry is idempotent.
 return {'received':count}
def review(s,id,decision,version=None):
 if decision not in ('accept','reject'):raise ValueError('Décision invalide.')
 with s.db() as c:
  c.execute('BEGIN IMMEDIATE');r=c.execute("SELECT * FROM client_submissions WHERE id=? AND state='pending'",(id,)).fetchone()
  if not r:raise ValueError('Réponse absente ou déjà traitée.')
  if decision=='accept':
   q=get(s,r['client_id']);data=copy.deepcopy(q['data']);incoming=json.loads(r['data']);data.update({k:v for k,v in incoming.items() if v});save(s,q['id'],data,version)
  c.execute('UPDATE client_submissions SET state=?,decided=? WHERE id=?',('accepted' if decision=='accept' else 'rejected',stamp(),id));record(c,r['client_id'],'submission_'+decision)
 return {'ok':True}
def snapshot(s):
 with s.db() as c:
  rows=[]
  for r in c.execute('SELECT * FROM clients ORDER BY created DESC,id DESC'):
   q=dict(r);q['data']=json.loads(q['data']);rows.append(q)
  submissions=[dict(r) for r in c.execute("SELECT id,invite,client_id,created,data FROM client_submissions WHERE state='pending' ORDER BY created DESC")]
  for row in submissions:row['data']=json.loads(row['data'])
  invites=[dict(r) for r in c.execute('SELECT id,client_id,mode,created,expires,state,locked_until FROM client_invites ORDER BY created DESC')]
 return dict(rows=rows,submissions=submissions,invitations=invites,portal=config_status(s))
