"""Internal, editable Devma pricing assumptions. Never a market quote or invoice."""
from decimal import Decimal,InvalidOperation,ROUND_CEILING,ROUND_HALF_UP

VERSION='devma-2026-10-v1'
PROJECTS={
 'landing':dict(label='Site une page',pages=1,hours=[12,18],scope='Une page, contenus fournis, intégration et tests.'),
 'vitrine':dict(label='Site vitrine',pages=5,hours=[24,36],scope='Jusqu’à cinq pages, formulaire simple, contenus fournis et tests.'),
 'cms':dict(label='Site avec gestion de contenus',pages=7,hours=[40,60],scope='Jusqu’à sept pages, deux types de contenus et prise en main.'),
 'boutique':dict(label='Boutique en ligne',pages=5,hours=[60,100],scope='Petit catalogue, panier, paiement à configurer et tests ; cadrage technique préalable.'),
 'application':dict(label='Application web',pages=5,hours=[80,140],scope='Petit périmètre métier, cinq écrans au plus ; cadrage technique préalable.')}
OPTIONS={
 'booking':dict(label='Réservation / prise de rendez-vous',hours=[6,12]),
 'accounts':dict(label='Comptes et espace client',hours=[10,20]),
 'multilingual':dict(label='Une langue supplémentaire (traductions fournies)',hours=[6,12]),
 'copywriting':dict(label='Aide à la rédaction des contenus',hours=[4,10]),
 'migration':dict(label='Reprise de contenus existants',hours=[4,12]),
 'integration':dict(label='Connexion à un service externe',hours=[8,20])}
DEFAULT=dict(project='vitrine',extra_pages=0,features=[],hourly_rate=50,direct_costs=0,maintenance=49)

def catalog():return dict(version=VERSION,projects=PROJECTS,options=OPTIONS,defaults=DEFAULT)

def calculate(x):
 if not isinstance(x,dict):raise ValueError('Paramètres de simulation attendus.')
 if x.get('mode')=='generic':return generic_calculate(x)
 c={**DEFAULT,**x};kind=c['project'];features=c['features'];extra=c['extra_pages']
 if not isinstance(kind,str) or kind not in PROJECTS:raise ValueError('Type de projet inconnu.')
 if isinstance(extra,bool) or not isinstance(extra,int) or not 0<=extra<=50:raise ValueError('Choisissez de 0 à 50 pages supplémentaires.')
 if not isinstance(features,list) or len(features)>len(OPTIONS) or any(not isinstance(f,str) or f not in OPTIONS for f in features) or len(features)!=len(set(features)):raise ValueError('Options de simulation invalides.')
 values={}
 for key,lo,hi in [('hourly_rate',10,500),('direct_costs',0,100000),('maintenance',0,10000)]:
  try:
   if isinstance(c[key],bool):raise InvalidOperation
   n=Decimal(str(c[key]))
   if not n.is_finite() or not Decimal(lo)<=n<=Decimal(hi) or n.as_tuple().exponent < -2:raise InvalidOperation
  except (InvalidOperation,ValueError,TypeError):raise ValueError('Montant invalide : '+key)
  values[key]=n
 hours=list(PROJECTS[kind]['hours']);lines=[dict(label=PROJECTS[kind]['label'],hours=hours[:])]
 if extra:
  addition=[extra*2,extra*4];lines.append(dict(label=f'{extra} page(s) / écran(s) supplémentaire(s)',hours=addition))
  hours=[a+b for a,b in zip(hours,addition)]
 for f in features:
  lines.append(dict(label=OPTIONS[f]['label'],hours=OPTIONS[f]['hours']))
  hours=[a+b for a,b in zip(hours,OPTIONS[f]['hours'])]
 prices=[int(((Decimal(h)*values['hourly_rate']+values['direct_costs'])/10).to_integral_value(rounding=ROUND_CEILING)*10) for h in hours]
 config=dict(project=kind,extra_pages=extra,features=features[:],**{k:float(v) for k,v in values.items()})
 return dict(version=VERSION,config=config,label=PROJECTS[kind]['label'],scope=PROJECTS[kind]['scope'],included_pages=PROJECTS[kind]['pages'],hours_min=hours[0],hours_max=hours[1],price_min=prices[0],price_max=prices[1],maintenance_monthly=float(values['maintenance']),currency='EUR',tax='HT',lines=lines,notice='Estimation indicative selon le périmètre saisi ; ce n’est pas un devis. Hébergement, domaine, licences et abonnements tiers exclus sauf coûts saisis. Aucun besoin client n’est présumé.')

GENERIC_DEFAULT=dict(mode='generic',label='Prestation',scope='',min_hours=0,max_hours=0,hourly_rate=0,direct_costs=0,maintenance=0,quantity=1,unit_price=0,unit='unité',markup_percent=0)
def generic_catalog():return dict(mode='generic',defaults=GENERIC_DEFAULT)
def generic_calculate(x):
 c={**GENERIC_DEFAULT,**x};numbers={}
 for k in ['min_hours','max_hours','hourly_rate','direct_costs','maintenance','quantity','unit_price','markup_percent']:
  try:
   if isinstance(c[k],bool):raise InvalidOperation
   n=Decimal(str(c[k]))
   if not n.is_finite() or not 0<=n<=1000000 or n.as_tuple().exponent < -2:raise InvalidOperation
   numbers[k]=n
  except (InvalidOperation,TypeError,ValueError):raise ValueError('Nombre invalide : '+k)
 if numbers['max_hours']<numbers['min_hours']:raise ValueError('Le temps maximum doit être supérieur ou égal au minimum.')
 for k,limit in [('label',200),('scope',3000),('unit',40)]:
  if not isinstance(c[k],str) or len(c[k])>limit:raise ValueError('Texte de simulation invalide.')
 if not c['label'].strip() or not c['unit'].strip():raise ValueError('Intitulé et unité obligatoires.')
 costs=numbers['direct_costs']+numbers['quantity']*numbers['unit_price'];factor=1+numbers['markup_percent']/100
 prices=[((numbers[k]*numbers['hourly_rate']+costs)*factor).quantize(Decimal('.01'),rounding=ROUND_HALF_UP) for k in ('min_hours','max_hours')]
 if prices[1]>100000000:raise ValueError('Estimation trop élevée.')
 config={**{k:float(v) for k,v in numbers.items()},'mode':'generic','label':c['label'].strip(),'scope':c['scope'].strip(),'unit':c['unit'].strip()}
 return dict(version='gestrivo-generic-v1',config=config,label=config['label'],scope=config['scope'],hours_min=float(numbers['min_hours']),hours_max=float(numbers['max_hours']),price_min=float(prices[0]),price_max=float(prices[1]),maintenance_monthly=float(numbers['maintenance']),currency='EUR',tax='HT',included_pages=0,lines=[],notice='Estimation indicative d’après vos temps, quantités et coûts. La majoration est un coefficient sur le prix de base, pas une marge réelle. Le montant récurrent reste séparé. Aucun tarif de marché ni revenu encaissé n’est présumé.')
