"""Reusable operational records with immutable profession schemas and typed field values."""
import json
import secrets
from datetime import datetime
from zoneinfo import ZoneInfo
from decimal import Decimal, InvalidOperation
from core import Problem, now
import profiles

KINDS={'projects','tasks','expenses','offers'}
STATES={'projects':{'planned','active','done','cancelled'},'tasks':{'todo','doing','done'},'expenses':{'unpaid','paid'},'offers':{'active','archived'}}

def init(store):
    with store.db() as c:
        c.execute('CREATE TABLE IF NOT EXISTS operations(id TEXT PRIMARY KEY,kind TEXT NOT NULL,data TEXT NOT NULL,version INTEGER NOT NULL,updated TEXT NOT NULL)')
        columns={r[1] for r in c.execute('PRAGMA table_info(operations)')}
        for name,sqltype in [('profile_id','TEXT'),('profile_version','INTEGER'),('schema_snapshot','TEXT'),('workflow_step','TEXT')]:
            if name not in columns:c.execute('ALTER TABLE operations ADD COLUMN '+name+' '+sqltype)
        c.execute('''CREATE TABLE IF NOT EXISTS operation_values(record_id TEXT NOT NULL,field_id TEXT NOT NULL,field_type TEXT NOT NULL,text_value TEXT,number_value TEXT,bool_value INTEGER,PRIMARY KEY(record_id,field_id))''')
        c.execute('CREATE INDEX IF NOT EXISTS operation_field_search ON operation_values(field_id,text_value)')
        c.execute('CREATE TABLE IF NOT EXISTS operation_events(id INTEGER PRIMARY KEY,record_id TEXT NOT NULL,event TEXT NOT NULL,created TEXT NOT NULL,detail TEXT NOT NULL)')
        c.execute('CREATE TABLE IF NOT EXISTS automation_runs(record_id TEXT NOT NULL,rule_id TEXT NOT NULL,state TEXT NOT NULL,created TEXT NOT NULL,detail TEXT NOT NULL,PRIMARY KEY(record_id,rule_id))')

def normalize(kind,x):
    if kind not in KINDS or not isinstance(x,dict):raise Problem('Type de fiche invalide.')
    d={}
    for key,limit in [('title',200),('description',6000),('client',200),('assignee',254),('category',100),('reference',200),('unit',40),('variant',300)]:
        value=x.get(key,'')
        if not isinstance(value,str) or len(value)>limit:raise Problem('Champ texte invalide.')
        d[key]=value.strip()
    if not d['title']:raise Problem('Un intitulé est obligatoire.')
    d['status']=x.get('status')
    if d['status'] not in STATES[kind]:raise Problem('Statut invalide.')
    d['due']=x.get('due','')
    if not isinstance(d['due'],str):raise Problem('Date invalide.')
    if d['due']:
        try:datetime.fromisoformat(d['due'])
        except (TypeError,ValueError):raise Problem('Date invalide.')
    d['item_type']=x.get('item_type','service')
    if d['item_type'] not in ('service','product','time','fixed','rental','subscription'):raise Problem('Type de prestation invalide.')
    d['amount_cents']=0
    if kind in ('expenses','offers','projects'):
        try:
            amount=Decimal(str(x.get('amount','0')).replace(',','.'))
            if not amount.is_finite() or amount<0 or amount>100000000 or amount.as_tuple().exponent < -2:raise InvalidOperation
            d['amount_cents']=int(amount*100)
        except (InvalidOperation,ValueError,TypeError):raise Problem('Montant invalide, deux décimales maximum.')
    return d

def values(c,rid):
    result={}
    for r in c.execute('SELECT * FROM operation_values WHERE record_id=?',(rid,)):
        result[r['field_id']]=bool(r['bool_value']) if r['field_type']=='checkbox' else r['number_value'] if r['field_type'] in ('number','amount','duration') else json.loads(r['text_value']) if r['field_type']=='multiselect' else r['text_value']
    return result

def listing(store,role='owner'):
    init(store);config=profiles.current(store);effective=profiles.effective(config)
    with store.db() as c:
        records=[dict(r) for r in c.execute('SELECT * FROM operations ORDER BY updated DESC,id')]
        for r in records:
            r['data']=json.loads(r['data']);r['schema']=json.loads(r.pop('schema_snapshot')) if r['schema_snapshot'] else None
            custom=values(c,r['id']);fields=r['schema']['fields'] if r['schema'] else []
            readable={f['id'] for f in fields if role in f.get('read_roles',['owner','editor','viewer'])}
            r['custom']={k:v for k,v in custom.items() if k in readable}
            if r['schema']:r['schema']['fields']=[f for f in fields if f['id'] in readable]
        runs=[dict(r) for r in c.execute('SELECT * FROM automation_runs ORDER BY created DESC LIMIT 50')] if role=='owner' else []
    today=datetime.now(ZoneInfo(effective['identity']['timezone'])).date().isoformat()
    return {'records':records,'profile':profiles.for_role(effective,role),'activity_profiles':[profiles.for_role(effective,role)]+[profiles.profile(pid) for pid in effective['secondary']],'configuration_applied':config['applied'],'automation_runs':runs,'summary':{
        'active_projects':sum(r['kind']=='projects' and r['data']['status']=='active' for r in records),
        'overdue_projects':sum(r['kind']=='projects' and r['data']['status'] not in ('done','cancelled') and bool(r['data']['due']) and r['data']['due']<today for r in records),
        'waiting_parts':sum(r['kind']=='projects' and r['workflow_step']=='parts' for r in records),
        'open_tasks':sum(r['kind']=='tasks' and r['data']['status']!='done' for r in records),
        'overdue_tasks':sum(r['kind']=='tasks' and r['data']['status']!='done' and bool(r['data']['due']) and r['data']['due']<today for r in records),
        'paid_expenses_cents':sum(r['data']['amount_cents'] for r in records if r['kind']=='expenses' and r['data']['status']=='paid'),
        'unpaid_expenses_cents':sum(r['data']['amount_cents'] for r in records if r['kind']=='expenses' and r['data']['status']=='unpaid')}}

def record_profile(store,config,pid):
    if not pid or pid==config['profile_id']:return profiles.effective(config)
    if pid not in config['data']['activity']['secondary']:raise Problem('Cette activité n’est pas configurée dans cette entreprise.')
    p=profiles.profile(pid);p['config_version']=config['version'];p['automation']=config['data']['automation'];return p

def save(store,x,role='owner'):
    if role=='viewer':raise Problem('Accès en lecture seule.')
    kind=x.get('kind');d=normalize(kind,x.get('data'));init(store);config=profiles.current(store)
    rid=x.get('id')
    with store.db() as c:
        if not c.in_transaction:c.execute('BEGIN IMMEDIATE')
        old=c.execute('SELECT * FROM operations WHERE id=? AND kind=?',(rid,kind)).fetchone() if rid else None
        if rid and (not old or type(x.get('version')) is not int or old['version']!=x['version']):raise Problem('Cette fiche a changé ou n’existe plus. Actualisez avant de réessayer.')
        schema=json.loads(old['schema_snapshot']) if old and old['schema_snapshot'] else None
        if not old and kind=='projects' and config['applied']:
            p=record_profile(store,config,x.get('profile_id'));schema={k:p[k] for k in ('id','name','version','config_version','fields','workflow','vocabulary','units','task_templates','automation')}
        step=old['workflow_step'] if old else None
        if schema:
            workflow=schema['workflow'];steps={s['id']:s for s in workflow['steps']}
            target=x.get('workflow_step') or step or workflow['steps'][0]['id']
            if target not in steps:raise Problem('Étape inconnue.')
            if step and target!=step and target not in steps[step]['next']:raise Problem('Transition non autorisée depuis cette étape.')
            if not old and target!=workflow['steps'][0]['id']:raise Problem('Un dossier commence à la première étape.')
            d['status']=steps[target]['state']
        else:target=None
        custom=x.get('custom',{})
        if not isinstance(custom,dict):raise Problem('Champs métier invalides.')
        definitions={f['id']:f for f in schema['fields']} if schema else {}
        if set(custom)-set(definitions):raise Problem('Champ métier inconnu pour ce dossier.')
        existing=values(c,rid) if old else {};clean={}
        for key,f in definitions.items():
            v=custom.get(key,existing.get(key,f.get('default','')))
            if role not in f.get('write_roles',['owner','editor']) and key in custom and custom[key]!=existing.get(key):raise Problem('Modification interdite du champ '+f['label']+'.')
            clean[key]=profiles.validate_value(f,v)
            if f['type']=='relation' and clean[key] and not c.execute('SELECT 1 FROM operations WHERE id=?',(clean[key],)).fetchone():raise Problem('La fiche liée n’existe pas dans cet espace.')
        if rid:
            c.execute('UPDATE operations SET data=?,version=version+1,updated=?,workflow_step=? WHERE id=?',(json.dumps(d),now(),target,rid))
        else:
            rid=secrets.token_hex(16)
            c.execute('INSERT INTO operations(id,kind,data,version,updated,profile_id,profile_version,schema_snapshot,workflow_step) VALUES(?,?,?,1,?,?,?,?,?)',(rid,kind,json.dumps(d),now(),schema['id'] if schema else None,schema['config_version'] if schema else None,json.dumps(schema) if schema else None,target))
        for key,v in clean.items():
            f=definitions[key];kind_field=f['type'];text_value=json.dumps(v) if kind_field=='multiselect' else str(v) if v is not None and kind_field not in ('number','amount','duration','checkbox') else None
            c.execute('INSERT INTO operation_values VALUES(?,?,?,?,?,?) ON CONFLICT(record_id,field_id) DO UPDATE SET field_type=excluded.field_type,text_value=excluded.text_value,number_value=excluded.number_value,bool_value=excluded.bool_value',(rid,key,kind_field,text_value,v if kind_field in ('number','amount','duration') else None,int(v) if kind_field=='checkbox' and v is not None else None))
        c.execute('INSERT INTO operation_events(record_id,event,created,detail) VALUES(?,?,?,?)',(rid,'updated' if old else 'created',now(),json.dumps({'step':target})))
        if not old and schema and schema['automation'].get('checklist'):
            if 'tasks' not in config['data']['modules']:raise Problem('Activez le module Tâches avant la création automatique de checklists.')
            c.execute('INSERT OR IGNORE INTO automation_runs VALUES(?,?,?, ?,?)',(rid,'creation_checklist','running',now(),''))
            for title in schema['task_templates']:
                task={'title':title,'description':'Dossier : '+d['title'],'client':d['client'],'assignee':d['assignee'],'category':schema['name'],'reference':rid,'status':'todo'}
                save(store,{'kind':'tasks','data':task},role)
            c.execute("UPDATE automation_runs SET state='done',detail=? WHERE record_id=? AND rule_id='creation_checklist'",(str(len(schema['task_templates']))+' tâche(s) créée(s), sans notification externe',rid))
    return {'id':rid,'workflow_step':target}

def remove(store,x):
    init(store)
    with store.db() as c:
        cur=c.execute('DELETE FROM operations WHERE id=? AND kind=? AND version=?',(x.get('id'),x.get('kind'),x.get('version')))
        if cur.rowcount!=1:raise Problem('Cette fiche a changé ou n’existe plus. Actualisez avant de réessayer.')
        c.execute('DELETE FROM operation_values WHERE record_id=?',(x['id'],))
    return {'ok':True}
