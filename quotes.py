"""Local, versioned French B2B web-services quotations. No signature or sending."""
import copy,hashlib,importlib.util,json,re,secrets,subprocess
from datetime import date,datetime,timedelta,timezone
from decimal import Decimal,InvalidOperation,ROUND_HALF_UP
from pathlib import Path
from zoneinfo import ZoneInfo

LEGAL_VERSION='FR-B2B-LICENCE-2026-10-15'
ROOT=Path(__file__).resolve().parent
CENT=Decimal('.01')
def today():return datetime.now(ZoneInfo('Europe/Paris')).date()
def stamp():return datetime.now(timezone.utc).isoformat()
def money(n):return str(Decimal(n).quantize(CENT,rounding=ROUND_HALF_UP))
def text(v,limit=6000):
 if not isinstance(v,str) or len(v)>limit or any(ord(c)<32 and c not in '\n\t' for c in v):raise ValueError('Champ texte invalide ou trop long.')
 return v.strip()
def num(v,lo=0,hi=1000000,places=2):
 try:
  if isinstance(v,bool):raise InvalidOperation
  n=Decimal(str(v))
  if not n.is_finite() or not Decimal(str(lo))<=n<=Decimal(str(hi)) or n.as_tuple().exponent < -places:raise InvalidOperation
  return n
 except (InvalidOperation,TypeError,ValueError):raise ValueError('Nombre ou montant invalide.')
def identifier(v,length):
 value=re.sub(r'\s','',v)
 if not value.isdigit() or len(value)!=length or int(value)==0:return False
 digits=list(map(int,value));total=0
 for i,d in enumerate(reversed(digits)):
  d=d*2 if i%2 else d;total+=d-9 if d>9 else d
 return total%10==0
def init_schema(c):
 c.executescript('''CREATE TABLE IF NOT EXISTS quotes(id TEXT PRIMARY KEY,prospect INTEGER,state TEXT NOT NULL,version INTEGER NOT NULL,created TEXT NOT NULL,updated TEXT NOT NULL,number TEXT UNIQUE,issued_at TEXT,data TEXT NOT NULL,snapshot TEXT,pdf BLOB,parent TEXT,decision TEXT);
 CREATE TABLE IF NOT EXISTS quote_sequences(year INTEGER PRIMARY KEY,last_value INTEGER NOT NULL);
 CREATE TABLE IF NOT EXISTS quote_events(id INTEGER PRIMARY KEY,quote_id TEXT NOT NULL,created TEXT NOT NULL,event TEXT NOT NULL,detail TEXT NOT NULL);''')

PROFILE_FIELDS=['legal_name','trade_name','entity','legal_form','capital','address','postcode','city','country','siren','siret','registration','email','phone','vat_mode','vat_number','insurance']
def profile(store):
 p=dict.fromkeys(PROFILE_FIELDS,'');p.update(trade_name='Devma',country='FR',email=store.settings()['sender'],registered=False,confirmed=False)
 p.update(store.settings().get('business',{}));return p
def save_profile(store,x):
 if not isinstance(x,dict):raise ValueError('Profil professionnel attendu.')
 p=profile(store)
 for k in PROFILE_FIELDS:
  if k in x:p[k]=text(x[k],2000)
 for k in ('registered','confirmed'):
  if k in x:
   if type(x[k]) is not bool:raise ValueError('Case de validation invalide.')
   p[k]=x[k]
 if p['entity'] not in ('','EI','company') or p['vat_mode'] not in ('','franchise','standard'):raise ValueError('Statut ou régime de TVA inconnu.')
 p['siren']=re.sub(r'\s','',p['siren']);p['siret']=re.sub(r'\s','',p['siret']);p['vat_number']=re.sub(r'\s','',p['vat_number']).upper()
 for key,length in [('siren',9),('siret',14)]:
  if p[key] and not identifier(p[key],length):raise ValueError(key.upper()+' : format ou clé de contrôle invalide.')
 if p['siren'] and p['siret'] and not p['siret'].startswith(p['siren']):raise ValueError('Le SIRET doit commencer par le SIREN du prestataire.')
 p['updated_at']=stamp()
 with store.db() as c:
  s=store.settings();s['business']=p;c.execute('UPDATE settings SET data=? WHERE id=1',(json.dumps(s,ensure_ascii=False),))
 return dict(profile=p,errors=profile_errors(p))
def profile_errors(p):
 errors=[]
 for k,label in [('legal_name','Nom légal complet'),('entity','Statut juridique'),('address','Adresse professionnelle'),('postcode','Code postal professionnel'),('city','Ville du prestataire'),('siren','SIREN'),('siret','SIRET'),('registration','Immatriculation applicable (RNE/RCS)'),('email','Email professionnel'),('phone','Téléphone professionnel'),('vat_mode','Régime de TVA')]:
  if not p.get(k):errors.append(label+' à renseigner.')
 if not p.get('registered'):errors.append('Immatriculation du prestataire non confirmée.')
 if not p.get('confirmed'):errors.append('Informations professionnelles et régime fiscal à vérifier puis confirmer.')
 if p.get('country')!='FR' or p.get('postcode','').startswith(('97','98')):errors.append('Profil hors France métropolitaine : traitement fiscal à adapter avant émission.')
 if p.get('postcode') and not re.fullmatch(r'\d{5}',p['postcode']):errors.append('Code postal professionnel invalide.')
 if p.get('siren') and not identifier(p['siren'],9):errors.append('SIREN invalide.')
 if p.get('siret') and (not identifier(p['siret'],14) or not p['siret'].startswith(p.get('siren',''))):errors.append('SIRET incohérent.')
 if p.get('email') and not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',p['email']):errors.append('Email du prestataire invalide.')
 if p.get('entity')=='company' and (not p.get('legal_form') or not p.get('capital')):errors.append('Forme sociale et capital social à renseigner.')
 if p.get('vat_mode')=='standard' and not re.fullmatch(r'FR[A-Z0-9]{2}\d{9}',p.get('vat_number','')):errors.append('Numéro de TVA intracommunautaire français à renseigner.')
 if p.get('vat_mode')=='standard' and p.get('vat_number') and not p['vat_number'].endswith(p.get('siren','')):errors.append('Numéro de TVA incohérent avec le SIREN.')
 return errors

# Conditions réutilisées ; le périmètre et la qualification RGPD restent propres à chaque mission.
COMMON_CONDITIONS={
 'exclusions': 'Sauf prestation expressément décrite et chiffrée au devis, sont exclus : achat et renouvellement du domaine, hébergement, messagerie, licences et abonnements tiers, rédaction ou traduction des contenus, création de logo, prises de vue, rédaction juridique, migration de données et fonctionnalités absentes du périmètre. Les frais tiers sont approuvés avant tout engagement et souscrits dans les comptes du client. Aucun trafic, classement SEO, volume de contacts ou résultat commercial n’est garanti. La remise du dépôt et des sources de développement privés est exclue, sous réserve des obligations légales et licences tierces applicables.',
 'start_conditions': 'Démarrage après acceptation écrite du devis dans sa période de validité, encaissement de l’acompte convenu lorsque légalement possible, réception des contenus et informations nécessaires, accès délégués indispensables et validation écrite du calendrier. La structure puis la direction visuelle sont validées par écrit. La mise en ligne nécessite une autorisation écrite distincte du client.',
 'revisions': 'Une direction visuelle et deux séries de retours groupés sont comprises pour le périmètre retenu. Le client désigne un interlocuteur habilité et transmet ses retours sous trois jours ouvrés, hors période de recette. Un retard donne lieu à un calendrier révisé convenu par écrit. Tout ajout ou changement hors périmètre fait l’objet d’un accord écrit préalable précisant son contenu, son prix et son délai ; aucun supplément n’est exécuté sans cet accord.',
 'acceptance': 'Une version privée de recette est présentée au client, qui dispose de sept jours ouvrés pour signaler des anomalies décrites et reproductibles par rapport au périmètre convenu. Les anomalies bloquantes sont corrigées avant réception ; les corrections sont représentées au client. La réception fait l’objet d’un accord écrit explicite : le silence seul ne vaut pas réception. Une demande d’évolution est distincte d’une anomalie.',
 'ip_purpose': 'Après paiement intégral du prix convenu, le prestataire accorde au client une licence d’exploitation non exclusive, pour utiliser et présenter au public le site ou l’application décrit au devis dans le cadre de son activité, ainsi que pour gérer ses contenus par les interfaces prévues. Cette licence autorise l’exécution et les reproductions techniques nécessaires à cet usage. Elle ne transfère pas la propriété intellectuelle et ne confère aucun droit contractuel d’obtenir le dépôt de développement, le code source original non public, le code serveur privé, les fichiers de conception ou les outils de construction du prestataire. Hors accord écrit distinct, aucune modification de ce code privé, revente, sous-licence ou réutilisation pour un autre projet n’est autorisée, sous réserve des dispositions légales impératives et des licences tierces applicables.',
 'ip_territory': 'Monde entier',
 'ip_duration': 'Pour toute la durée légale de protection des droits patrimoniaux applicable aux créations originales concernées, sous réserve des droits effectivement détenus par le prestataire.',
 'ip_compensation': 'La rémunération de la licence d’exploitation est incluse dans le prix des lignes de conception et de développement du devis. Elle ne comprend ni cession de propriété intellectuelle ni remise du code source privé. Aucun abonnement de licence ou de maintenance n’est ajouté automatiquement. La licence demeure utilisable pendant la durée prévue, sous réserve de ses conditions ; l’hébergement, les services tiers et leur continuité sont définis séparément. Une extension de droits nécessite un accord écrit distinct.',
 'third_party': 'Le prestataire conserve son dépôt, son historique, ses fichiers de développement et son code source original non public ; leur remise et les accès techniques qui les exposeraient sont exclus de la livraison. Le client reçoit les accès fonctionnels, la documentation d’utilisation et les exports de ses contenus ou données prévus au devis. Les composants tiers, logiciels libres, contenus du client et éléments non protégeables ne deviennent pas la propriété du prestataire ; leurs licences et droits demeurent applicables et sont inventoriés. Toute obligation de mise à disposition de sources imposée par une licence tierce ou une disposition légale impérative prévaut sur cette exclusion. Les fichiers HTML, CSS et JavaScript transmis au navigateur restent techniquement consultables : cette visibilité ne vaut pas remise du dépôt privé ni autorisation d’un usage hors licence. Les modalités d’hébergement, d’accès et de sortie doivent être compatibles avec ces engagements.',
 'maintenance': 'Aucune maintenance récurrente, astreinte, surveillance permanente, prestation d’hébergement ou renouvellement tiers n’est inclus dans le prix du projet, sauf ligne et annexe expresses. Les non-conformités au périmètre signalées dans les trente jours suivant la réception sont corrigées sans supplément, sans limitation des garanties légales applicables. Les évolutions, interventions ultérieures et forfaits de maintenance facultatifs font l’objet d’un accord distinct précisant prix, durée, tâches, temps inclus, support et résiliation. Aucun abonnement n’est activé automatiquement.',
 'additional_terms': 'Aucune autre condition particulière convenue à ce stade. Toute dérogation à ces conditions ou modification du périmètre doit être décrite et acceptée par écrit par les parties. Aucune utilisation du nom, du logo ou du projet du client en portfolio n’est autorisée sans son accord écrit distinct.'}
DEFAULTS=dict(document_scope='web',title='Création de site sur mesure',client_kind='b2b',conclusion_mode='',context_confirmed=False,project_terms_confirmed=False,vat_mode='',valid_until='',discount_percent='0',advance_percent='40',payment_days=15,
 scope='',deliverables='',delivery='Délai à convenir après cadrage.',ip_assets='',data_processing='assess',dpa_terms='',**COMMON_CONDITIONS)

def common_conditions(store):
 base=COMMON_CONDITIONS
 import profiles
 config=profiles.current(store)
 if config['applied'] and config['profile_id']!='web_agency':base={key:'À compléter : conditions propres à votre activité pour '+key+'.' for key in COMMON_CONDITIONS}
 saved=store.settings().get('quote_conditions_by_profile',{}).get(config['profile_id'],{}) if config['applied'] else store.settings().get('quote_conditions',{})
 if config['applied'] and config['profile_id']=='web_agency' and not saved:saved=store.settings().get('quote_conditions',{})
 return dict(values={**base,**{k:v for k,v in saved.get('values',{}).items() if k in COMMON_CONDITIONS}},version=saved.get('version',1),updated_at=saved.get('updated_at'))
def save_common_conditions(store,values,expected_version):
 if not isinstance(values,dict) or set(values)!=set(COMMON_CONDITIONS):raise ValueError('Renseigner toutes les conditions communes attendues.')
 clean={k:text(values[k]) for k in COMMON_CONDITIONS}
 if any(not v or re.search(r'\[.*?\]|à compléter|à définir|à convenir',v,re.I) for v in clean.values()):raise ValueError('Les conditions communes doivent être complètes, sans champ à compléter.')
 with store.db() as c:
  c.execute('BEGIN IMMEDIATE');settings=json.loads(c.execute('SELECT data FROM settings WHERE id=1').fetchone()[0]);import profiles
  config=profiles.current(store);saved=common_conditions(store)
  if type(expected_version) is not int or expected_version!=saved.get('version',1):raise ValueError('Les conditions communes ont changé. Fermer puis rouvrir avant de modifier.')
  entry=dict(values=clean,version=expected_version+1,updated_at=stamp())
  if config['applied']:settings.setdefault('quote_conditions_by_profile',{})[config['profile_id']]=entry
  else:settings['quote_conditions']=entry
  c.execute('UPDATE settings SET data=? WHERE id=1',(json.dumps(settings,ensure_ascii=False),))
 return common_conditions(store)
CUSTOMER_FIELDS=['name','address','postcode','city','country','email','siren','vat_number','contact']
def templates():
 result=[dict(key='custom',label='Sur mesure',items=[dict(label='Prestation à définir',detail='',quantity='1',unit='forfait',unit_price='0',discount_percent='0',optional=False)]),
 dict(key='artisan',label='Présence artisan - 790 € HT',items=[line('Cadrage et structure',150),line('Création du site une page',480),line('Tests, mise en ligne et transmission',160)],scope='Site une page, six sections, six visuels fournis. Contact par téléphone ou email ; sans CMS ni formulaire serveur.',deliverables='Site responsive opérationnel sous licence d’exploitation, guide d’utilisation et inventaire des composants et licences. Sans remise du dépôt de développement ni du code source privé ; les fichiers transmis au navigateur restent consultables.'),
 dict(key='vitrine',label='Vitrine devis - 1 490 € HT',items=[line('Cadrage et architecture',250),line('Direction visuelle',300),line('Développement de cinq pages et formulaire simple',700),line('Tests, mise en ligne et prise en main',240)],scope='Cinq pages, douze visuels fournis, formulaire simple. Aucun paiement ni espace client inclus.',deliverables='Site responsive opérationnel sous licence d’exploitation, formulaire testé, notice d’utilisation, inventaire des composants et licences et prise en main. Sans remise du dépôt de développement ni du code source privé ; les fichiers transmis au navigateur restent consultables.'),
 dict(key='cms',label='Vitrine autonome - 2 490 € HT',items=[line('Cadrage et architecture',350),line('Direction visuelle',400),line('Développement de sept pages et gestion de contenus',1300),line('Tests, mise en ligne et formation de 90 minutes',440)],scope='Sept pages, deux types de contenus gérables. Sans boutique ni application métier.',deliverables='Site responsive opérationnel sous licence d’exploitation, accès de gestion des contenus, documentation d’utilisation, inventaire des composants et licences et formation de 90 minutes. Sans remise du dépôt de développement ni du code source privé, sous réserve des droits imposés par les licences du CMS et des composants retenus. Compatibilité des licences et des accès à vérifier au cadrage.')]
 project_terms={
  'artisan':('Version privée de recette présentée sous cinq à sept jours ouvrés après réalisation des conditions de démarrage. La recette de sept jours ouvrés et les retards imputables à la remise des contenus ou validations du client ne sont pas inclus dans ce délai ; un calendrier révisé est convenu par écrit si nécessaire.','Maquette originale, styles spécifiques et code original développés pour la page artisan, dans la limite de six sections décrites au périmètre, hors contenus du client et composants tiers.'),
  'vitrine':('Version privée de recette présentée sous dix à quinze jours ouvrés après réalisation des conditions de démarrage. La recette de sept jours ouvrés et les retards imputables à la remise des contenus ou validations du client ne sont pas inclus dans ce délai ; un calendrier révisé est convenu par écrit si nécessaire.','Maquettes originales, styles spécifiques et code original des cinq pages de contenu et du formulaire simple décrits au périmètre, hors contenus du client et composants tiers.'),
  'cms':('Version privée de recette présentée sous quinze à vingt-cinq jours ouvrés après réalisation des conditions de démarrage et validation du CMS retenu. La recette de sept jours ouvrés et les retards imputables à la remise des contenus ou validations du client ne sont pas inclus dans ce délai ; un calendrier révisé est convenu par écrit si nécessaire.','Maquettes originales, styles spécifiques et code original développé pour les sept pages et les deux types de contenus décrits au périmètre, hors CMS, extensions, contenus du client et autres composants tiers.')}
 for t in result:
  if t['key'] in project_terms:t['delivery'],t['ip_assets']=project_terms[t['key']]
 return result
def line(label,price):return dict(label=label,detail='',quantity='1',unit='forfait',unit_price=str(price),discount_percent='0',optional=False)
def normalize(x):
 if not isinstance(x,dict):raise ValueError('Contenu de devis attendu.')
 d=copy.deepcopy(DEFAULTS)
 for k in DEFAULTS:
  if k in x:
   if k in ('context_confirmed','project_terms_confirmed'):
    if type(x[k]) is not bool:raise ValueError('Contexte client à confirmer.')
    d[k]=x[k]
   elif k=='payment_days':d[k]=int(num(x[k],0,60,0))
   elif k in ('discount_percent','advance_percent'):d[k]=str(num(x[k],0,100))
   else:d[k]=text(x[k],20000 if k=='dpa_terms' else 6000)
 if d['client_kind'] not in ('b2b','consumer','protected') or d['conclusion_mode'] not in ('','remote','premises','offpremises') or d['vat_mode'] not in ('','franchise','standard') or d['data_processing'] not in ('assess','none','processor'):raise ValueError('Choix de contexte ou de TVA invalide.')
 if d['valid_until']:
  try:date.fromisoformat(d['valid_until'])
  except ValueError:raise ValueError('Date de validité invalide.')
 customer=x.get('customer',{})
 if not isinstance(customer,dict):raise ValueError('Client invalide.')
 d['customer']={k:text(customer.get(k,''),2000) for k in CUSTOMER_FIELDS}
 items=x.get('items',[])
 if not isinstance(items,list) or not 1<=len(items)<=100:raise ValueError('Un devis doit avoir de 1 à 100 lignes.')
 d['items']=[]
 for row in items:
  if not isinstance(row,dict):raise ValueError('Ligne de devis invalide.')
  optional=row.get('optional',False)
  if type(optional) is not bool:raise ValueError('Option de ligne invalide.')
  item=dict(label=text(row.get('label',''),500),detail=text(row.get('detail',''),4000),unit=text(row.get('unit','forfait'),40),quantity=str(num(row.get('quantity','1'),'.001',1000,3)),unit_price=money(num(row.get('unit_price','0'))),discount_percent=str(num(row.get('discount_percent','0'),0,100)),optional=optional)
  if Decimal(item['quantity'])*Decimal(item['unit_price'])>10000000:raise ValueError('Montant de ligne trop élevé.')
  d['items'].append(item)
 return d

def totals(data):
 d=normalize(data);rows=[];ht=Decimal(0);tax=Decimal(0);discount=Decimal(0);options=Decimal(0);known=bool(d['vat_mode'])
 rate=Decimal(20) if d['vat_mode']=='standard' else Decimal(0)
 for item in d['items']:
  gross=(Decimal(item['quantity'])*Decimal(item['unit_price'])).quantize(CENT,rounding=ROUND_HALF_UP)
  before=(gross*(1-Decimal(item['discount_percent'])/100)).quantize(CENT,rounding=ROUND_HALF_UP)
  net=(before*(1-Decimal(d['discount_percent'])/100)).quantize(CENT,rounding=ROUND_HALF_UP)
  vat=(net*rate/100).quantize(CENT,rounding=ROUND_HALF_UP)
  rows.append(dict(**item,total_ht=money(net),vat=money(vat) if known else None,total_ttc=money(net+vat) if known else None,vat_rate=money(rate) if known else None))
  if item['optional']:options+=net
  else:ht+=net;tax+=vat;discount+=gross-net
 if ht>10000000:raise ValueError('Montant du devis trop élevé.')
 ttc=ht+tax;advance=(ttc*Decimal(d['advance_percent'])/100).quantize(CENT,rounding=ROUND_HALF_UP)
 return dict(rows=rows,total_ht=money(ht),discount=money(discount),vat=money(tax) if known else None,total_ttc=money(ttc) if known else None,advance=money(advance) if known else None,balance=money(ttc-advance) if known else None,options_ht=money(options),vat_rate=money(rate) if known else None)

def checks(p,d):
 errors=profile_errors(p);c=d['customer'];t=totals(d)
 for k,label in [('title','Intitulé du projet'),('scope','Périmètre exact'),('deliverables','Livrables'),('exclusions','Exclusions'),('delivery','Date ou délai de livraison'),('start_conditions','Conditions de démarrage'),('revisions','Retours et changements'),('acceptance','Recette et corrections'),('third_party','Licences et transmission'),('maintenance','Maintenance et support'),('ip_assets','Créations originales visées par la licence'),('ip_purpose','Destination des droits'),('ip_territory','Territoire des droits'),('ip_duration','Durée des droits'),('ip_compensation','Rémunération des droits')]:
  if not d[k] or re.search(r'\[.*?\]|à compléter|à définir|à convenir',d[k],re.I):errors.append(label+' à renseigner précisément.')
 for k,label in [('name','Nom légal du client'),('address','Adresse de facturation'),('postcode','Code postal client'),('city','Ville du client'),('email','Email client')]:
  if not c[k]:errors.append(label+' à renseigner.')
 if c['country']!='FR' or c['postcode'].startswith(('97','98')):errors.append('Client hors France métropolitaine : régime fiscal et contrat à adapter.')
 if c['postcode'] and not re.fullmatch(r'\d{5}',c['postcode']):errors.append('Code postal client invalide.')
 if c['siren'] and not identifier(c['siren'],9):errors.append('SIREN client invalide.')
 if c['email'] and not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',c['email']):errors.append('Email client invalide.')
 if not d.get('project_terms_confirmed',False):errors.append('Vérifier et confirmer le périmètre, les livrables, le délai et les créations propres à cette mission.')
 if not d['context_confirmed']:errors.append('Vérifier et confirmer le contexte réel du client et de la conclusion du contrat.')
 if d['client_kind']!='b2b':errors.append('Consommateur ou petit professionnel protégé : annexes et garanties spécifiques à adapter ; émission désactivée dans ce module B2B.')
 if d['conclusion_mode'] not in ('remote','premises'):errors.append('Conclusion hors établissement ou mode non renseigné : vérifier les protections, la rétractation et les encaissements ; émission désactivée.')
 if not d['vat_mode'] or d['vat_mode']!=p.get('vat_mode'):errors.append('Le régime de TVA du devis doit correspondre au profil professionnel confirmé.')
 if not d['valid_until'] or date.fromisoformat(d['valid_until'])<today():errors.append('Renseigner une validité au moins égale à la date du jour.')
 if any(not r['label'] or not r['unit'] or re.search(r'à définir|à compléter',r['label'],re.I) for r in d['items']):errors.append('Désignation précise et unité de chaque ligne à renseigner.')
 if Decimal(t['total_ht'])<=0:errors.append('Le total des prestations retenues doit être positif.')
 if d['data_processing']=='assess':errors.append('Qualifier le traitement des données personnelles prévu pour cette mission.')
 if d['data_processing']=='processor' and (len(d['dpa_terms'])<300 or re.search(r'\[.*?\]|à compléter',d['dpa_terms'],re.I)):errors.append('Joindre le texte complet et adapté de l’annexe de sous-traitance RGPD avant émission.')
 return dict(errors=list(dict.fromkeys(errors)),warnings=['Le contrôle de format des identifiants ne prouve ni l’immatriculation ni le régime fiscal.','Ce devis est distinct d’une facture et n’est pas une signature électronique.'],legal_version=LEGAL_VERSION)

def exemption(on):
 return 'TVA non applicable, article L. 223-3 du code des impositions sur les biens et services (CIBS).' if on>=date(2026,9,1) else 'TVA non applicable, article 293 B du code général des impôts.'
def clauses(d):
 if d.get('document_scope')=='general':
  return [('Objet et périmètre',d['scope']),('Livrables et fournitures',d['deliverables']),('Délai et réalisation',d['delivery']+' '+d['start_conditions']),('Exclusions',d['exclusions']),('Validation et corrections',d['acceptance']+' '+d['revisions']),('Droits et éléments remis',d['ip_assets']+' '+d['ip_purpose']+' '+d['third_party']),('Suivi et maintenance',d['maintenance']),('Conditions particulières',d['additional_terms']),('Portée du document','Proposition à vérifier selon la clientèle, le pays et les obligations propres à la prestation. Ce document ne constate aucun paiement et ne vaut pas signature.')]
 advance=f"Acompte de {d['advance_percent']} % du total TTC à l’acceptation, avant démarrage, puis solde à la livraison conformément au périmètre. Il s’agit d’un acompte, et non d’arrhes." if Decimal(d['advance_percent']) else 'Aucune avance prévue ; règlement du prix à la livraison conformément au périmètre.'
 due=f"à {d['payment_days']} jours de sa date d’émission" if d['payment_days'] else 'comptant à réception de la facture'
 processing={'none':'Seules des données fictives ou anonymisées sont prévues pour la réalisation ; aucun traitement pour le compte du client n’est inclus.','processor':'Le traitement pour le compte du client est limité aux instructions et conditions de l’annexe RGPD reproduite ci-après.','assess':'Les traitements, accès et services restent à qualifier pour cette mission. Aucune annexe de sous-traitance n’est réputée convenue tant qu’elle n’a pas été adaptée et acceptée.'}[d['data_processing']]
 return [
 ('Documents et portée','Le devis, son périmètre et les annexes reproduites dans ce document décrivent la proposition. Les options sont exclues des totaux et nécessitent un accord distinct chiffré. Toute modification d’un devis accepté suppose un accord des deux parties.'),
 ('Collaboration et changements',d['revisions']+' Le client fournit les contenus et droits nécessaires, les informations légales et un interlocuteur habilité. Un retard de remise des éléments donne lieu à un calendrier révisé proposé par écrit ; aucun supplément n’est exécuté sans accord préalable.'),
 ('Recette et corrections',d['acceptance']+' Les non-conformités au périmètre signalées dans les trente jours suivant la réception sont corrigées sans supplément, sans restriction des garanties légales applicables. Aucun résultat commercial ni rang SEO n’est garanti.'),
 ('Règlement',f"Devis gratuit. Paiement par virement, coordonnées transmises séparément. {advance} Chaque facture est payable {due}. Aucun escompte pour paiement anticipé. Un échéancier différent exige un accord écrit."),
 ('Retard de paiement B2B','Pour le client professionnel dans le cadre légal applicable : pénalités au taux de trois fois le taux d’intérêt légal applicable, dues dès le lendemain de l’échéance, sans rappel préalable ; indemnité forfaitaire pour frais de recouvrement de 40 euros par facture payée en retard (articles L. 441-10 et D. 441-5 du code de commerce). Ces conditions ne visent pas un consommateur.'),
 ('Licence d’exploitation et code source réservé',f"Sous réserve des droits effectivement détenus et du paiement intégral, licence d’exploitation non exclusive sur les seuls éléments originaux suivants : {d['ip_assets']}. Destination : {d['ip_purpose']}. Territoire : {d['ip_territory']}. Durée : {d['ip_duration']}. {d['ip_compensation']} Les droits moraux demeurent à leurs titulaires. Aucun droit exclusif n’est promis sur des éléments tiers ou non protégeables, notamment issus d’outils génératifs."),
 ('Livraison, accès et composants tiers',d['third_party']+' Seuls les livrables et accès fonctionnels expressément prévus sont remis. Le client reste titulaire de ses contenus, données et comptes personnels. Aucun nouveau coût tiers n’est engagé sans accord.'),
 ('Données et confidentialité','Confidentialité réciproque des informations reçues pour la mission. Les accès sont limités aux besoins de la prestation et retirés après transmission, sauf maintenance convenue. Aucun secret ni donnée personnelle réelle n’est transmis à un outil d’IA sans cadre et autorisation convenus. '+processing),
 ('Maintenance',d['maintenance']),
 ('Responsabilités et fin de mission','Chaque partie répond de ses obligations et fautes dans le cadre du droit applicable. Aucun plafond général de responsabilité ni confiscation automatique de l’acompte n’est prévu. En cas de manquement, une mise en demeure expose les mesures attendues et laisse un délai de quinze jours pour y remédier, sauf règle impérative ou urgence. En cas de fin anticipée, les prestations réalisées et exploitables sont détaillées, les avances régularisées et les éléments dus restitués.'),
 ('Litiges','Droit français sous réserve des règles impératives. Réclamation auprès du prestataire aux coordonnées figurant au devis, puis recherche d’une solution amiable. Compétence déterminée selon les règles de droit commun ; aucune compétence exclusive n’est imposée.')]

def pdf_bytes(snapshot,draft=False):
 payload=dict(snapshot,draft=draft)
 if importlib.util.find_spec('reportlab'):
  from quote_pdf import build
  return build(payload)
 raise ValueError('Génération PDF indisponible : installer reportlab depuis requirements.txt dans l’environnement Python du serveur.')

def event(c,id,kind,detail):c.execute('INSERT INTO quote_events(quote_id,created,event,detail) VALUES(?,?,?,?)',(id,stamp(),kind,json.dumps(detail,ensure_ascii=False)))
def raw(store,id):
 if not isinstance(id,str) or not re.fullmatch(r'[a-f0-9]{24}',id):raise ValueError('Identifiant de devis invalide.')
 with store.db() as c:r=c.execute('SELECT * FROM quotes WHERE id=?',(id,)).fetchone()
 if not r:raise ValueError('Devis introuvable.')
 return dict(r)
def get(store,id):
 r=raw(store,id);d=json.loads(r['data']);p=profile(store)
 if r['snapshot']:
  snapshot=json.loads(r['snapshot']);d=snapshot['data'];p=snapshot['supplier']
 else:snapshot=None
 with store.db() as c:events=[dict(x) for x in c.execute('SELECT created,event,detail FROM quote_events WHERE quote_id=? ORDER BY id',(id,))]
 return dict(id=id,prospect=r['prospect'],state=r['state'],version=r['version'],number=r['number'],issued_at=r['issued_at'],updated=r['updated'],parent=r['parent'],data=d,supplier=p,totals=snapshot['totals'] if snapshot else totals(d),checks=checks(p,d) if r['state']=='draft' else dict(errors=[],warnings=[],legal_version=snapshot['legal_version']),decision=json.loads(r['decision']) if r['decision'] else None,pdf_sha256=hashlib.sha256(r['pdf']).hexdigest() if r['pdf'] else None,events=events)
def create(store,prospect=None,template='custom',parent=None,client=None):
 chosen=next((t for t in templates() if t['key']==template),None)
 if not chosen:raise ValueError('Modèle de devis inconnu.')
 d=copy.deepcopy(DEFAULTS);d.update(common_conditions(store)['values']);d.update({k:copy.deepcopy(chosen[k]) for k in ['items','scope','deliverables','delivery','ip_assets'] if k in chosen})
 import profiles
 config=profiles.current(store)
 if config['applied'] and config['profile_id']!='web_agency':
  d.update(document_scope='general',title='Proposition de prestations et fournitures',scope='',deliverables='',delivery='Délai à convenir.',ip_assets='À préciser selon la prestation.',advance_percent='0',items=[line('Prestation ou fourniture à définir',0)])
 d['customer']=dict.fromkeys(CUSTOMER_FIELDS,'');d['customer']['country']='FR';d['valid_until']=(today()+timedelta(days=30)).isoformat();d['vat_mode']=profile(store)['vat_mode']
 if prospect is not None:
  if type(prospect) is not int:raise ValueError('Entreprise invalide.')
  p=store.get(prospect);d['customer'].update(name=p['entreprise'],email=p.get('email',''),contact=p.get('interlocuteur',''))
  if template=='custom' and p.get('estimation'):d['scope']=p['estimation']['scope'];d['items'][0]['label']=p['estimation']['label']+' - prix ferme à définir'
 if client is not None:
  import clients
  customer=clients.get(store,client)['data'];d['customer'].update({k:customer.get(k,'') for k in CUSTOMER_FIELDS})
  d['client_kind']='consumer' if customer.get('kind')=='individual' else 'b2b' if customer.get('kind','company')=='company' else 'protected'
 if prospect is not None and p.get('customer_kind')=='individual':d['client_kind']='consumer'
 if parent:
  old=get(store,parent)
  if old['state']=='accepted':raise ValueError('Un devis accepté exige un avenant adapté ; la révision automatique est désactivée.')
  d=copy.deepcopy(old['data']);d['project_terms_confirmed']=False;d['valid_until']=(today()+timedelta(days=30)).isoformat();prospect=old['prospect']
 id=secrets.token_hex(12);time=stamp()
 with store.db() as c:
  c.execute('INSERT INTO quotes(id,prospect,state,version,created,updated,data,parent) VALUES(?,?,?,?,?,?,?,?)',(id,prospect,'draft',1,time,time,json.dumps(normalize(d),ensure_ascii=False),parent));event(c,id,'created',dict(template=template,parent=parent))
 return get(store,id)
def save(store,id,data,expected_version):
 d=normalize(data)
 with store.db() as c:
  if not c.in_transaction:c.execute('BEGIN IMMEDIATE')
  r=raw(store,id)
  if r['state']!='draft':raise ValueError('Un devis émis est figé. Créer une nouvelle version.')
  if type(expected_version) is not int or r['version']!=expected_version:raise ValueError('Ce devis a changé depuis son ouverture. Recharger avant de modifier.')
  c.execute('UPDATE quotes SET data=?,version=version+1,updated=? WHERE id=?',(json.dumps(d,ensure_ascii=False),stamp(),id));event(c,id,'saved',dict(previous_version=expected_version))
 return get(store,id)
def issue(store,id,expected_version):
 with store.db() as c:
  if not c.in_transaction:c.execute('BEGIN IMMEDIATE')
  r=raw(store,id)
  if r['state']!='draft':return get(store,id)
  if type(expected_version) is not int or r['version']!=expected_version:raise ValueError('Le devis a changé. Recharger avant émission.')
  d=json.loads(r['data']);p=profile(store);validation=checks(p,d)
  if validation['errors']:raise ValueError('Émission impossible : '+' ; '.join(validation['errors']))
  year=today().year;c.execute('INSERT OR IGNORE INTO quote_sequences VALUES(?,0)',(year,));c.execute('UPDATE quote_sequences SET last_value=last_value+1 WHERE year=?',(year,));sequence=c.execute('SELECT last_value FROM quote_sequences WHERE year=?',(year,)).fetchone()[0]
  number=f'DEV-{year}-{sequence:04d}';issued=stamp()
  parent_number=raw(store,r['parent'])['number'] if r['parent'] else None
  snapshot=dict(number=number,issued_at=issued,date=today().isoformat(),data=d,supplier=p,totals=totals(d),legal_version=LEGAL_VERSION,parent_number=parent_number,vat_notice=exemption(today()) if d['vat_mode']=='franchise' else '',clauses=clauses(d))
  pdf=pdf_bytes(snapshot)
  c.execute('UPDATE quotes SET state=?,number=?,issued_at=?,snapshot=?,pdf=?,version=version+1,updated=? WHERE id=?',('issued',number,issued,json.dumps(snapshot,ensure_ascii=False),pdf,issued,id));event(c,id,'issued',dict(number=number,sha256=hashlib.sha256(pdf).hexdigest()))
 return get(store,id)
def pdf(store,id):
 with store.db() as c:
  r=raw(store,id)
  if r['pdf']:return bytes(r['pdf']),r['number']+'.pdf'
  q=get(store,id);d=q['data'];snapshot=dict(number=None,date=today().isoformat(),issued_at=None,data=d,supplier=q['supplier'],totals=q['totals'],legal_version=LEGAL_VERSION,parent_number=None,vat_notice=exemption(today()) if d['vat_mode']=='franchise' else '',clauses=clauses(d),errors=q['checks']['errors'])
  return pdf_bytes(snapshot,True),'BROUILLON-'+id[:8]+'.pdf'
def decide(store,id,state,detail):
 if state not in ('accepted','declined','cancelled'):raise ValueError('Décision inconnue.')
 if not isinstance(detail,dict):raise ValueError('Preuve de décision attendue.')
 with store.db() as c:
  if not c.in_transaction:c.execute('BEGIN IMMEDIATE')
  r=raw(store,id)
  if r['state']!='issued':raise ValueError('Seul un devis émis sans décision peut recevoir cette décision ; un devis accepté ne se résilie pas par ce bouton.')
  proof=text(detail.get('proof',''),2000);name=text(detail.get('name',''),300);on=text(detail.get('date',''),10)
  if not proof:raise ValueError('Renseigner la référence ou l’emplacement de la preuve réelle de décision.')
  try:when=date.fromisoformat(on)
  except ValueError:raise ValueError('Date de décision invalide.')
  d=json.loads(r['data'])
  if when>today() or when<datetime.fromisoformat(r['issued_at']).astimezone(ZoneInfo('Europe/Paris')).date():raise ValueError('Date de décision incohérente.')
  if state=='accepted' and (not name or when>date.fromisoformat(d['valid_until'])):raise ValueError('Signataire requis et acceptation dans la validité du devis ; sinon préparer une nouvelle proposition.')
  decision=dict(name=name,date=on,proof=proof,recorded_at=stamp(),note='Décision déclarée par l’utilisateur ; aucune signature électronique effectuée par l’application.')
  c.execute('UPDATE quotes SET state=?,decision=?,updated=?,version=version+1 WHERE id=?',(state,json.dumps(decision,ensure_ascii=False),stamp(),id));event(c,id,state,decision)
 return get(store,id)
def listing(store):
 with store.db() as c:rows=[dict(r) for r in c.execute('SELECT id,prospect,state,version,number,issued_at,updated,data,parent,snapshot FROM quotes ORDER BY created DESC,id')]
 result=[]
 for r in rows:
  d=json.loads(r.pop('data'));snapshot=r.pop('snapshot');t=json.loads(snapshot)['totals'] if snapshot else totals(d);r.update(title=d['title'],client_name=d['customer']['name'],valid_until=d['valid_until'],total_ht=t['total_ht'],total_ttc=t['total_ttc']);result.append(r)
 return result
