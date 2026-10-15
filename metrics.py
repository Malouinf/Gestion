"""Read-only dashboard projections from all CRM records, never sample data."""
from collections import Counter
from datetime import datetime,timedelta,timezone
from decimal import Decimal,InvalidOperation
from zoneinfo import ZoneInfo
PARIS=ZoneInfo('Europe/Paris')
def at(value):
    try:
        d=datetime.fromisoformat(value)
        return d.replace(tzinfo=timezone.utc) if d.tzinfo is None else d
    except (ValueError,TypeError):return None

def build_dashboard(prospects,drafts,history,settings,clock=None):
    clock=clock or datetime.now(timezone.utc);today=clock.astimezone(PARIS).date()
    accepted=[h for h in history if h['state']=='accepted']
    reached={h['prospect'] for h in accepted}
    verified=[p for p in prospects if p.get('email') and p.get('email_source') and p.get('email_checked')]
    quotes=[p for p in prospects if p.get('devis')]
    total=Decimal(0);unknown=0
    for p in quotes:
        try:
            value=Decimal(str(p.get('montant','')).replace(',','.'))
            if not value.is_finite() or value<0:raise InvalidOperation
            total+=value
        except InvalidOperation:unknown+=1
    stages=Counter(p.get('statut','À qualifier') for p in prospects)
    sectors=Counter(p.get('metier') or 'Métier non renseigné' for p in prospects)
    series=[]
    for offset in range(6,-1,-1):
        day=today-timedelta(days=offset);counts=Counter(h['state'] for h in history if at(h.get('sent')) and at(h['sent']).astimezone(PARIS).date()==day)
        series.append(dict(date=day.isoformat(),accepted=counts['accepted'],failed=counts['failed'],uncertain=counts['incertain']))
    due=[]
    for p in prospects:
        if any(p.get(k) for k in ('opposition','replied','bounced')) or p['statut'] in ('Gagné','Perdu','Opposition'):continue
        email=p.get('email','').lower()
        related=[h for h in accepted if h['email']==email];related.sort(key=lambda h:h['id'],reverse=True)
        if not related:continue
        latest=related[0];stamp=at(latest.get('sent'))
        if latest['kind']=='relance2' or not stamp:continue
        if stamp+timedelta(days=settings['followup_days'])<=clock:due.append(p['id'])
    return dict(generated_at=clock.isoformat(),source='Base locale Devma · ensemble des enregistrements',total=len(prospects),email_verified=len(verified),missing_email=len(prospects)-len(verified),drafts=len(drafts),reached=len(reached),accepted=len(accepted),meetings=sum(bool(p.get('rdv')) for p in prospects),quotes=len(quotes),quote_amount=str(total),quotes_without_amount=unknown,won=stages['Gagné'],replies=sum(bool(p.get('replied')) for p in prospects),oppositions=sum(bool(p.get('opposition')) for p in prospects),permissions=sum(p.get('permission')=='sollicité' and bool(p.get('permission_note')) and not p.get('opposition') for p in prospects),stages=[dict(name=k,count=v) for k,v in stages.items()],sectors=[dict(name=k,count=v) for k,v in sectors.most_common()],daily=series,due=due,overdue=[p['id'] for p in prospects if p.get('date_action') and p['date_action']<today.isoformat() and p['statut'] not in ('Gagné','Perdu','Opposition') and not p.get('opposition')])
