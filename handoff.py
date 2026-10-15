"""A private, inert export for a later user-requested Brevo handoff. Never sends."""
import hashlib,json,secrets
from datetime import datetime,timedelta,timezone

SCHEMA='devma.brevo-handoff.v1'
POLICY='https://help.brevo.com/hc/fr/articles/213405965'
FIELDS=['id','entreprise','metier','zone','site','interlocuteur','email','email_source','email_checked','source','observation','offre','angle','statut','permission','permission_note','brevo_origin','brevo_consent_date']

def validate_ids(ids):
 if not isinstance(ids,list) or not 1<=len(ids)<=100 or any(type(i) is not int or i<1 for i in ids) or len(ids)!=len(set(ids)):raise ValueError('Sélectionnez de 1 à 100 entreprises distinctes.')

def canonical(x):
 # JSON.stringify emits 49 for Python's 49.0. Equivalent finite JSON numbers
 # must keep the same digest across the browser download and Python reread.
 def normal(value):
  if isinstance(value,dict):return {k:normal(v) for k,v in value.items()}
  if isinstance(value,list):return [normal(v) for v in value]
  if type(value) is float and value.is_integer():return int(value)
  return value
 return json.dumps(normal(x),sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False)
def digest(x):return hashlib.sha256(canonical(x).encode()).hexdigest()

def recipients(store,ids,kind):
 validate_ids(ids)
 if kind not in ('initial','relance1','relance2'):raise ValueError('Type de message invalide.')
 settings=store.settings();result=[];seen=set()
 for id in ids:
  p=store.get(id);draft=next((d for d in store.drafts(id) if d['kind']==kind),None)
  reasons=store.eligibility(p,kind)
  if p.get('brevo_origin')!='opt_in':reasons.append('Origine à qualifier pour Brevo : une adresse copiée sur un site public ne suffit pas.')
  consent=p.get('brevo_consent_date','')
  try:
   d=datetime.fromisoformat(consent).date();today=datetime.now(timezone.utc).date()
   if d>today or (today-d).days>730:raise ValueError()
  except (ValueError,TypeError):reasons.append('Date de l’accord vérifiable à renseigner ou à renouveler pour Brevo.')
  if not draft:reasons.append('Brouillon manquant')
  if not settings['signature'] or not settings['privacy']:reasons.append('Identité, signature et information sur les données à compléter.')
  email=p.get('email','').lower()
  if email and email in seen:reasons.append('Adresse répétée dans la sélection')
  seen.add(email)
  result.append(dict(prospect={key:p.get(key,'') for key in FIELDS},estimate=p.get('estimation'),message=dict(kind=kind,subject=draft['subject'] if draft else '',body=store.rendered_body(draft['body']) if draft else '',draft_version=draft['version'] if draft else None),local_checks=dict(ready=not reasons,reasons=list(dict.fromkeys(reasons)))))
 return result

def export_bundle(store,ids,kind):
 validate_ids(ids)
 with store.db() as c:
  # Existing human-written drafts are preserved. Preparation makes no connection.
  store.prepare(ids,kind)
  rows=recipients(store,ids,kind);settings=store.settings();stamp=datetime.now(timezone.utc)
  bundle=dict(schema=SCHEMA,export_id=secrets.token_urlsafe(16),created_at=stamp.isoformat(),review_before=(stamp+timedelta(days=7)).isoformat(),provider='brevo',send_performed=False,connection_required=True,sender=dict(email=settings['sender'],name=settings['name']),policy=dict(checked_on='2026-10-14',source=POLICY),recipients=rows,summary=dict(selected=len(rows),locally_ready=sum(r['local_checks']['ready'] for r in rows),to_review=sum(not r['local_checks']['ready'] for r in rows)),workflow='Joindre ce fichier au chat pour demander le traitement du lot. Recontrôler les coordonnées, oppositions, réponses, contenus et le compte Brevo avant tout envoi. Ce fichier est un dossier de préparation, pas une liste à importer directement dans Brevo.')
  bundle['sha256']=digest(bundle)
  c.execute('INSERT INTO campaign_exports(id,created,payload) VALUES(?,?,?)',(bundle['export_id'],bundle['created_at'],canonical(bundle)))
  return bundle

def review_bundle(store,bundle):
 if not isinstance(bundle,dict) or bundle.get('schema')!=SCHEMA or not isinstance(bundle.get('export_id'),str):raise ValueError('Fichier de contact Devma non reconnu.')
 with store.db() as c:
  row=c.execute('SELECT payload FROM campaign_exports WHERE id=?',(bundle['export_id'],)).fetchone()
  if not row:raise ValueError('Export absent de cette base locale. Reconstituer et vérifier la sélection avant tout envoi.')
  expected=json.loads(row[0])
  if canonical(bundle)!=canonical(expected):raise ValueError('Le fichier diffère de l’export enregistré. Télécharger un nouveau lot.')
  body=dict(bundle);supplied=body.pop('sha256',None)
  if digest(body)!=supplied:raise ValueError('Intégrité du fichier invalide.')
  checks=[];old_rows=bundle['recipients'];ids=[r['prospect']['id'] for r in old_rows]
  fresh=recipients(store,ids,old_rows[0]['message']['kind'])
  expired=datetime.now(timezone.utc)>=datetime.fromisoformat(bundle['review_before'])
  sender=store.settings()
  sender_changed=bundle['sender']!=dict(email=sender['sender'],name=sender['name'])
  for old,new in zip(old_rows,fresh):
   reasons=new['local_checks']['reasons'][:]
   # Compare content/facts as well as new suppressions; no replay from a stale file.
   if any(canonical(old[k])!=canonical(new[k]) for k in ('prospect','estimate','message')):reasons.append('Fiche, estimation ou message modifié depuis l’export : recréer le fichier.')
   if expired:reasons.append('Export de plus de sept jours : recréer le fichier après vérification.')
   if sender_changed:reasons.append('Expéditeur modifié : recréer le fichier.')
   checks.append(dict(id=new['prospect']['id'],entreprise=new['prospect']['entreprise'],locally_ready=not reasons,reasons=reasons))
  return dict(export_id=bundle['export_id'],send_performed=False,connection_required=True,selected=len(checks),locally_ready=sum(x['locally_ready'] for x in checks),checks=checks)
