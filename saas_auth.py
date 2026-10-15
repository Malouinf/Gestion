"""Account registry. Business data lives in separate, server-selected SQLite files."""
import hashlib
import hmac
import secrets
import sqlite3
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from core import Store, Problem, valid_email

ROLES = {'owner', 'editor', 'viewer'}
MODULES = ('clients','prospects','reports','projects','tasks','expenses','offers','campaigns','estimator','quotes','messages')

def password_hash(password, salt):
    return hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1).hex()

def validate_password(password):
    if not isinstance(password, str) or not 12 <= len(password) <= 256:
        raise Problem('Choisissez un mot de passe de 12 à 256 caractères.')

class Accounts:
    def __init__(self, root):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.lock = threading.RLock()
        self.stores = {}
        with self.db() as c:
            c.executescript('''
            CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY,email TEXT UNIQUE NOT NULL,salt TEXT NOT NULL,password TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS tenants(id TEXT PRIMARY KEY,name TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS members(user TEXT NOT NULL,tenant TEXT NOT NULL,role TEXT NOT NULL,PRIMARY KEY(user,tenant));
            CREATE TABLE IF NOT EXISTS sessions(digest TEXT PRIMARY KEY,user TEXT NOT NULL,tenant TEXT NOT NULL,csrf TEXT NOT NULL,expires REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS attempts(key TEXT PRIMARY KEY,count INTEGER NOT NULL,expires REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS personal_profiles(user TEXT PRIMARY KEY,data TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS modules(tenant TEXT PRIMARY KEY,enabled TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS invitations(digest TEXT PRIMARY KEY,tenant TEXT NOT NULL,email TEXT NOT NULL,role TEXT NOT NULL,expires REAL NOT NULL);
            ''')
        (self.root / 'accounts.sqlite3').chmod(0o600)
        self.dummy_salt = secrets.token_hex(16)
        self.dummy_hash = password_hash(secrets.token_urlsafe(32), self.dummy_salt)

    @contextmanager
    def db(self):
        with self.lock:
            c = sqlite3.connect(self.root / 'accounts.sqlite3', timeout=15)
            c.row_factory = sqlite3.Row
            try:
                yield c
                c.commit()
            except Exception:
                c.rollback()
                raise
            finally:
                c.close()

    def limit(self, key, maximum=10):
        key = hashlib.sha256(key.encode()).hexdigest()
        with self.db() as c:
            c.execute('DELETE FROM attempts WHERE expires < ?', (time.time(),))
            row = c.execute('SELECT count FROM attempts WHERE key=?', (key,)).fetchone()
            if row and row['count'] >= maximum:
                raise Problem('Trop de tentatives. Réessayez dans quinze minutes.')
            c.execute('INSERT INTO attempts VALUES(?,1,?) ON CONFLICT(key) DO UPDATE SET count=count+1', (key,time.time()+900))

    def register(self, email, password, company, invitation=''):
        if not isinstance(email, str) or not valid_email(email.strip()):
            raise Problem('Adresse email invalide.')
        email = email.strip().lower()
        validate_password(password)
        if not isinstance(company,str) or not 1 <= len(company.strip()) <= 120:
            raise Problem('Renseignez le nom de votre entreprise (120 caractères maximum).')
        uid, tid, salt = secrets.token_hex(16), secrets.token_hex(16), secrets.token_hex(16)
        encoded = password_hash(password, salt)
        with self.db() as c:
            if c.execute('SELECT 1 FROM users WHERE email=?',(email,)).fetchone():
                raise Problem('Création impossible avec ces informations. Essayez de vous connecter.')
            invite = None
            if invitation:
                invite = c.execute('SELECT * FROM invitations WHERE digest=? AND email=? AND expires>?', (self.digest(invitation),email,time.time())).fetchone()
                if not invite: raise Problem('Invitation invalide ou expirée.')
                tid = invite['tenant']
            else:
                c.execute('INSERT INTO tenants VALUES(?,?)',(tid,company.strip()))
                self.store(tid, company.strip(), email)
            c.execute('INSERT INTO users VALUES(?,?,?,?)',(uid,email,salt,encoded))
            c.execute('INSERT INTO members VALUES(?,?,?)',(uid,tid,invite['role'] if invite else 'owner'))
            if invite: c.execute('DELETE FROM invitations WHERE digest=?',(self.digest(invitation),))
        return self.login(email,password)

    @staticmethod
    def digest(token):
        return hashlib.sha256(token.encode()).hexdigest()

    def login(self,email,password):
        if not isinstance(email,str) or not isinstance(password,str) or len(password)>256:
            raise Problem('Identifiants incorrects.')
        with self.db() as c:
            u = c.execute('SELECT * FROM users WHERE email=?',(email.strip().lower(),)).fetchone()
            encoded = password_hash(password,u['salt'] if u else self.dummy_salt)
            if not hmac.compare_digest(encoded,u['password'] if u else self.dummy_hash) or not u:
                raise Problem('Identifiants incorrects.')
            member = c.execute('SELECT tenant FROM members WHERE user=? ORDER BY tenant LIMIT 1',(u['id'],)).fetchone()
            if not member: raise Problem('Aucun espace accessible.')
            token, csrf = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
            c.execute('DELETE FROM sessions WHERE expires<?',(time.time(),))
            c.execute('INSERT INTO sessions VALUES(?,?,?,?,?)',(self.digest(token),u['id'],member['tenant'],csrf,time.time()+43200))
            return token

    def session(self,token):
        with self.db() as c:
            row = c.execute('''SELECT s.*,m.role,u.email,t.name FROM sessions s
                JOIN members m ON m.user=s.user AND m.tenant=s.tenant
                JOIN users u ON u.id=s.user JOIN tenants t ON t.id=s.tenant
                WHERE s.digest=? AND s.expires>?''',(self.digest(token),time.time())).fetchone()
            return dict(row) if row else None

    def store(self,tid,name=None,email=None):
        with self.lock:
            if tid not in self.stores:
                path = self.root / 'tenants' / tid / 'crm.sqlite3'
                fresh = not path.exists()
                store = Store(path,seed=[],recover=True)
                if fresh:
                    with store.db() as c:
                        import json
                        settings=store.settings()
                        settings.update(sender=email or '',name=name or '',commercial_intro='Je vous contacte au nom de '+(name or 'notre entreprise')+'.',commercial_proposal='Si un échange sur vos besoins et nos prestations vous est utile, je suis disponible pour en discuter.',business={'trade_name':name or ''})
                        c.execute('UPDATE settings SET data=? WHERE id=1',(json.dumps(settings),))
                self.stores[tid] = store
            return self.stores[tid]

    def modules(self,tid):
        import json
        import profiles
        config=profiles.current(self.store(tid))
        if config['applied']:return config['data']['modules']
        with self.db() as c:
            row=c.execute('SELECT enabled FROM modules WHERE tenant=?',(tid,)).fetchone()
            return [key for key in json.loads(row[0]) if key in MODULES] if row else list(MODULES)

    def personal(self,user):
        import json
        with self.db() as c:
            row=c.execute('SELECT data FROM personal_profiles WHERE user=?',(user,)).fetchone()
            return json.loads(row[0]) if row else {'name':'','phone':'','timezone':'Europe/Paris'}

    def details(self,s):
        with self.db() as c:
            spaces=[dict(r) for r in c.execute('SELECT t.id,t.name,m.role FROM tenants t JOIN members m ON t.id=m.tenant WHERE m.user=?',(s['user'],))]
            members=[dict(r) for r in c.execute('SELECT u.id,u.email,m.role FROM users u JOIN members m ON u.id=m.user WHERE m.tenant=?',(s['tenant'],))] if s['role']=='owner' else []
        return dict(email=s['email'],company=s['name'],role=s['role'],spaces=spaces,members=members,modules=self.modules(s['tenant']),personal=self.personal(s['user']))

    def action(self,s,path,x):
        with self.db() as c:
            if path.startswith('profession-'):
                if s['role']!='owner':raise Problem('Configuration réservée au propriétaire.')
                import profiles
                store=self.store(s['tenant'],s['name'],s['email'])
                if path=='profession-preview':return profiles.preview(store,x['data'],self.modules(s['tenant']))
                if path=='profession-draft':return profiles.save_draft(store,x)
                if path in ('profession-restore','profession-apply'):
                    result=profiles.restore(store,x['revision'],x['version']) if path=='profession-restore' else profiles.apply(store,x['data'],x['version'])
                    with store.db() as business:business.execute('DELETE FROM profession_draft WHERE id=1')
                    name=result['data']['identity']['name']
                    if name:c.execute('UPDATE tenants SET name=? WHERE id=?',(name,s['tenant']))
                    return result
                raise Problem('Action inconnue.')
            elif path=='personal':
                import profiles,json
                from zoneinfo import ZoneInfo,ZoneInfoNotFoundError
                values={k:profiles.short(x.get(k,''),k,200) for k in ('name','phone','timezone')}
                try:ZoneInfo(values['timezone'])
                except (ValueError,ZoneInfoNotFoundError):raise Problem('Fuseau horaire invalide.')
                c.execute('INSERT INTO personal_profiles VALUES(?,?) ON CONFLICT(user) DO UPDATE SET data=excluded.data',(s['user'],json.dumps(values)))
            elif path=='logout':
                c.execute('DELETE FROM sessions WHERE digest=?',(s['digest'],))
            elif path=='password':
                validate_password(x.get('password'))
                u=c.execute('SELECT * FROM users WHERE id=?',(s['user'],)).fetchone()
                old=x.get('current','')
                if not isinstance(old,str) or len(old)>256 or not hmac.compare_digest(password_hash(old,u['salt']),u['password']):
                    raise Problem('Mot de passe actuel incorrect.')
                salt=secrets.token_hex(16)
                c.execute('UPDATE users SET salt=?,password=? WHERE id=?',(salt,password_hash(x['password'],salt),s['user']))
                c.execute('DELETE FROM sessions WHERE user=?',(s['user'],))
            elif path=='switch':
                if not c.execute('SELECT 1 FROM members WHERE user=? AND tenant=?',(s['user'],x.get('tenant'))).fetchone(): raise Problem('Espace inaccessible.')
                c.execute('UPDATE sessions SET tenant=?,csrf=? WHERE digest=?',(x['tenant'],secrets.token_urlsafe(32),s['digest']))
            elif path=='accept':
                digest=self.digest(x.get('invitation',''))
                invite=c.execute('SELECT * FROM invitations WHERE digest=? AND email=? AND expires>?',(digest,s['email'],time.time())).fetchone()
                if not invite: raise Problem('Invitation invalide ou expirée.')
                c.execute('INSERT OR IGNORE INTO members VALUES(?,?,?)',(s['user'],invite['tenant'],invite['role']))
                c.execute('DELETE FROM invitations WHERE digest=?',(digest,))
            elif path in ('invite','member','rename','modules'):
                if s['role']!='owner': raise Problem('Action réservée au propriétaire.')
                if path=='modules':
                    import json
                    enabled=x.get('enabled')
                    if not isinstance(enabled,list) or any(not isinstance(k,str) or k not in MODULES for k in enabled):raise Problem('Modules invalides.')
                    import profiles
                    store=self.store(s['tenant']);config=profiles.current(store)
                    if config['applied']:
                        data=config['data'];data['modules']=list(dict.fromkeys(enabled));profiles.apply(store,data,config['version'])
                    else:c.execute('INSERT INTO modules VALUES(?,?) ON CONFLICT(tenant) DO UPDATE SET enabled=excluded.enabled',(s['tenant'],json.dumps(sorted(set(enabled)))))
                elif path=='rename':
                    name=x.get('name','')
                    if not isinstance(name,str) or not 1<=len(name.strip())<=120: raise Problem('Nom invalide.')
                    c.execute('UPDATE tenants SET name=? WHERE id=?',(name.strip(),s['tenant']))
                elif path=='invite':
                    email=x.get('email','').strip().lower();role=x.get('role')
                    if not valid_email(email) or role not in ('editor','viewer'):raise Problem('Email ou rôle invalide.')
                    code=secrets.token_urlsafe(32)
                    c.execute('DELETE FROM invitations WHERE expires<? OR (tenant=? AND email=?)',(time.time(),s['tenant'],email))
                    c.execute('INSERT INTO invitations VALUES(?,?,?,?,?)',(self.digest(code),s['tenant'],email,role,time.time()+604800))
                    return {'invitation':code,'expires_days':7}
                else:
                    uid=x.get('user');role=x.get('role')
                    if uid==s['user'] or role not in ('editor','viewer','remove'):raise Problem('Modification interdite.')
                    if c.execute("SELECT 1 FROM members WHERE user=? AND tenant=? AND role='owner'",(uid,s['tenant'])).fetchone():raise Problem('Propriétaire protégé.')
                    if role=='remove':c.execute('DELETE FROM members WHERE user=? AND tenant=?',(uid,s['tenant']))
                    else:c.execute('UPDATE members SET role=? WHERE user=? AND tenant=?',(role,uid,s['tenant']))
                    c.execute('DELETE FROM sessions WHERE user=? AND tenant=?',(uid,s['tenant']))
            else:raise Problem('Action inconnue.')
        return {'ok':True}
