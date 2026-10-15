"""Tenant-scoped operational records; expense tracking is not statutory accounting."""
import json
import secrets
from datetime import date
from decimal import Decimal, InvalidOperation
from core import Problem, now

KINDS={'projects','tasks','expenses','offers'}
STATES={'projects':{'planned','active','done','cancelled'},'tasks':{'todo','doing','done'},'expenses':{'unpaid','paid'},'offers':{'active','archived'}}

def init(store):
    with store.db() as c:
        c.execute('''CREATE TABLE IF NOT EXISTS operations(id TEXT PRIMARY KEY,kind TEXT NOT NULL,data TEXT NOT NULL,version INTEGER NOT NULL,updated TEXT NOT NULL)''')

def normalize(kind,x):
    if kind not in KINDS or not isinstance(x,dict):raise Problem('Type de fiche invalide.')
    d={}
    for key,limit in [('title',200),('description',6000),('client',200),('assignee',254),('category',100),('reference',200)]:
        value=x.get(key,'')
        if not isinstance(value,str) or len(value)>limit:raise Problem('Champ texte invalide.')
        d[key]=value.strip()
    if not d['title']:raise Problem('Un intitulé est obligatoire.')
    d['status']=x.get('status')
    if d['status'] not in STATES[kind]:raise Problem('Statut invalide.')
    d['due']=x.get('due','')
    if d['due']:
        try:date.fromisoformat(d['due'])
        except (TypeError,ValueError):raise Problem('Date invalide.')
    if not isinstance(d['due'],str):raise Problem('Date invalide.')
    d['amount_cents']=0
    if kind in ('expenses','offers','projects'):
        try:
            amount=Decimal(str(x.get('amount','0')).replace(',','.'))
            if not amount.is_finite() or amount<0 or amount>100000000 or amount.as_tuple().exponent < -2:raise InvalidOperation
            d['amount_cents']=int(amount*100)
        except (InvalidOperation,ValueError,TypeError):raise Problem('Montant invalide, deux décimales maximum.')
    return d

def listing(store):
    init(store)
    with store.db() as c:
        records=[dict(r) for r in c.execute('SELECT * FROM operations ORDER BY updated DESC,id')]
    for r in records:r['data']=json.loads(r['data'])
    today=date.today().isoformat()
    return {'records':records,'summary':{
        'active_projects':sum(r['kind']=='projects' and r['data']['status']=='active' for r in records),
        'open_tasks':sum(r['kind']=='tasks' and r['data']['status']!='done' for r in records),
        'overdue_tasks':sum(r['kind']=='tasks' and r['data']['status']!='done' and bool(r['data']['due']) and r['data']['due']<today for r in records),
        'paid_expenses_cents':sum(r['data']['amount_cents'] for r in records if r['kind']=='expenses' and r['data']['status']=='paid'),
        'unpaid_expenses_cents':sum(r['data']['amount_cents'] for r in records if r['kind']=='expenses' and r['data']['status']=='unpaid')}}

def save(store,x):
    kind=x.get('kind');d=normalize(kind,x.get('data'));init(store)
    rid=x.get('id')
    with store.db() as c:
        if rid:
            cur=c.execute('UPDATE operations SET data=?,version=version+1,updated=? WHERE id=? AND kind=? AND version=?',(json.dumps(d),now(),rid,kind,x.get('version')))
            if cur.rowcount!=1:raise Problem('Cette fiche a changé ou n’existe plus. Actualisez avant de réessayer.')
        else:
            rid=secrets.token_hex(16)
            c.execute('INSERT INTO operations VALUES(?,?,?,1,?)',(rid,kind,json.dumps(d),now()))
    return {'id':rid}

def remove(store,x):
    init(store)
    with store.db() as c:
        cur=c.execute('DELETE FROM operations WHERE id=? AND kind=? AND version=?',(x.get('id'),x.get('kind'),x.get('version')))
        if cur.rowcount!=1:raise Problem('Cette fiche a changé ou n’existe plus. Actualisez avant de réessayer.')
    return {'ok':True}
