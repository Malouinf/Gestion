"""Versioned profession registry and company-specific configuration. No external AI."""
import copy
import hashlib
import json
import re
import unicodedata
from datetime import datetime, date, time
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from urllib.parse import urlsplit
from core import Problem, now, ROOT

VERSION=1
AVAILABLE={'clients':'Clients','prospects':'Prospects','quotes':'Devis','projects':'Dossiers métier','tasks':'Tâches','expenses':'Dépenses','offers':'Catalogue','campaigns':'Campagnes','estimator':'Simulateur','messages':'Messagerie','reports':'Indicateurs'}
UNAVAILABLE={'invoices':'Facturation','payments':'Paiements','signature':'Signature électronique','stock':'Stock','booking':'Réservation et ressources','calendar':'Planning partagé','contracts':'Contrats juridiques','files':'Stockage sécurisé de fichiers','portal':'Portail client','time_tracking':'Chronométrage'}
TYPES={'text','textarea','number','amount','date','time','duration','select','multiselect','checkbox','address','phone','email','url','reference','relation'}
CUSTOMER_KINDS={'individual':'Particulier','company':'Entreprise','association':'Association','public':'Organisme public','other':'Autre structure'}
UNITS=['unité','heure','jour','forfait','m','m²','m³','kg','litre','participant','séance','nuit','déplacement','équipement','période','mois']

def field(key,label,kind='text',required=False,options=None,**kwargs):
    d=dict(id=key,label=label,type=kind,required=required,help='',default=False if kind=='checkbox' else [] if kind=='multiselect' else '',order=0,visible=True,searchable=True,read_roles=['owner','editor','viewer'],write_roles=['owner','editor'])
    if options:d['options']=options
    d.update(kwargs)
    return d

def workflow(key,labels):
    return dict(id=key,name=key,steps=[dict(id=k,label=v,state=state,next=([labels[i+1][0]] if i+1<len(labels) else [])) for i,(k,v,state) in enumerate(labels)])
WORKFLOWS={
 'project':workflow('project',[('request','Demande','planned'),('qualified','Qualification','planned'),('quoted','Devis préparé','planned'),('accepted','Accord enregistré','planned'),('scheduled','Planifié','planned'),('working','En cours','active'),('review','En validation','active'),('done','Terminé','done'),('archived','Archivé','done')]),
 'intervention':workflow('intervention',[('reported','Signalée','planned'),('qualified','Qualifiée','planned'),('to_plan','À planifier','planned'),('scheduled','Planifiée','planned'),('travelling','En déplacement','active'),('working','En cours','active'),('waiting','En attente','active'),('done','Terminée','done'),('closed','Clôturée','done')]),
 'repair':workflow('repair',[('received','Reçu','planned'),('diagnosis','Diagnostic','active'),('approval','Attente d’accord','planned'),('parts','Attente de pièces','planned'),('repairing','Réparation','active'),('checking','Contrôle','active'),('ready','Prêt','done'),('returned','Restitué','done')]),
 'appointment':workflow('appointment',[('requested','Demandé','planned'),('confirmed','Confirmé','planned'),('arrived','Arrivé','active'),('working','En cours','active'),('done','Terminé','done')]),
 'training':workflow('training',[('preparation','Préparation','planned'),('registration','Inscriptions ouvertes','planned'),('full','Complète','planned'),('confirmed','Confirmée','planned'),('working','En cours','active'),('done','Terminée','done'),('closed','Clôturée','done')]),
 'rental':workflow('rental',[('request','Demande','planned'),('option','Option','planned'),('confirmed','Confirmée','planned'),('handed','Remis','active'),('rented','En location','active'),('returned','Retourné','active'),('checked','Contrôlé','done'),('closed','Clôturé','done')]),
 'order':workflow('order',[('request','Demande','planned'),('confirmed','Confirmée','planned'),('preparing','Préparation','active'),('ready','Prête','active'),('delivered','Livrée','done'),('closed','Clôturée','done')]),
 'membership':workflow('membership',[('request','Demande','planned'),('review','À vérifier','planned'),('active','Active','active'),('renew','À renouveler','active'),('closed','Clôturée','done')])}
# Every workflow supports a cancellation and explicit waiting/backtracking paths.
for w in WORKFLOWS.values():
    w['steps'].append(dict(id='cancelled',label='Annulé',state='cancelled',next=[w['steps'][0]['id']]))
    for step in w['steps'][:-1]:
        step['next']=list(dict.fromkeys(step['next']+['cancelled']+([w['steps'][0]['id']] if step['state']=='done' else [])))
for name,step_id,additional in [('intervention','scheduled',['working']),('intervention','working',['done']),('repair','approval',['repairing']),('training','registration',['confirmed']),('project','qualified',['accepted'])]:
    selected=next(s for s in WORKFLOWS[name]['steps'] if s['id']==step_id);selected['next']=list(dict.fromkeys(selected['next']+additional))
FAMILIES={
 'project':dict(label='Prestations sur projet',object='Projet',people='Clients',place='Site',workflow='project',fields=[field('scope','Périmètre','textarea'),field('deliverables','Livrables','textarea')],tasks=['Confirmer le besoin','Préparer les livrables','Vérifier la livraison'],items=['Prestation à définir']),
 'intervention':dict(label='Interventions chez le client',object='Intervention',people='Clients',place='Lieu d’intervention',workflow='intervention',fields=[field('service_address','Adresse d’intervention','address'),field('site_contact','Contact sur place'),field('access','Accès et consignes','textarea'),field('equipment','Équipement / installation')],tasks=['Confirmer l’accès au lieu','Préparer le matériel','Compléter le compte rendu'],items=['Main-d’œuvre','Fournitures','Déplacement']),
 'repair':dict(label='Maintenance et réparation',object='Réparation',people='Clients',place='Atelier',workflow='repair',fields=[field('asset','Véhicule ou équipement'),field('registration','Immatriculation / référence'),field('brand','Marque'),field('model','Modèle'),field('mileage','Kilométrage','number'),field('symptom','Symptôme signalé','textarea'),field('diagnosis','Diagnostic technique','textarea'),field('parts','Pièces à prévoir','textarea')],tasks=['Contrôler la réception','Vérifier l’accord sur les travaux','Effectuer le contrôle final'],items=['Main-d’œuvre atelier','Pièce à définir']),
 'appointment':dict(label='Rendez-vous individuels',object='Prestation',people='Clients',place='Lieu',workflow='appointment',fields=[field('duration','Durée prévue en minutes','duration'),field('professional','Professionnel'),field('service','Prestation demandée'),field('requested_date','Date souhaitée','date'),field('requested_time','Heure souhaitée','time')],tasks=['Confirmer la demande','Préparer la prestation'],items=['Séance à définir']),
 'training':dict(label='Formation',object='Session',people='Apprenants',place='Lieu de formation',workflow='training',fields=[field('course','Formation'),field('trainer','Intervenant'),field('capacity','Capacité','number'),field('participants','Participants / références','textarea'),field('start_date','Date de début','date'),field('end_date','Date de fin','date'),field('program','Programme','textarea')],tasks=['Préparer le programme','Confirmer les participants','Vérifier les documents administratifs'],items=['Session de formation','Accompagnement individuel']),
 'event':dict(label='Événementiel',object='Événement',people='Clients',place='Lieu de l’événement',workflow='project',fields=[field('event_date','Date de l’événement','date'),field('venue','Lieu','address'),field('participants_count','Nombre de participants','number'),field('suppliers','Prestataires','textarea'),field('setup','Installation / démontage','textarea')],tasks=['Valider le déroulé','Confirmer les prestataires','Vérifier le matériel'],items=['Organisation','Prestation événementielle']),
 'retail':dict(label='Commerce de produits',object='Commande',people='Clients',place='Point de livraison',workflow='order',fields=[field('delivery_address','Adresse de livraison','address'),field('order_reference','Référence de commande','reference'),field('variants','Variantes demandées','textarea')],tasks=['Vérifier la demande','Préparer la commande','Confirmer la remise'],items=['Produit à définir']),
 'rental':dict(label='Location',object='Dossier de location',people='Locataires',place='Lieu de remise',workflow='rental',fields=[field('asset','Bien ou matériel'),field('start_date','Début souhaité','date'),field('end_date','Fin souhaitée','date'),field('condition_out','État au départ','textarea'),field('condition_in','État au retour','textarea'),field('deposit','Caution suivie, sans encaissement','amount')],tasks=['Vérifier la disponibilité hors Gestrivo','Préparer la remise','Contrôler le retour'],items=['Location à définir']),
 'membership':dict(label='Adhésions associatives',object='Adhésion',people='Adhérents',place='Lieu d’activité',workflow='membership',fields=[field('period','Période d’adhésion'),field('activity','Activité'),field('volunteer','Bénévole','checkbox'),field('fee','Cotisation suivie, sans paiement','amount')],tasks=['Vérifier les informations','Préparer les documents d’adhésion'],items=['Cotisation à définir']),
 'recurring':dict(label='Prestations récurrentes',object='Passage',people='Clients',place='Site',workflow='intervention',fields=[field('service_address','Adresse du site','address'),field('frequency','Fréquence prévue'),field('instructions','Consignes','textarea'),field('report','Compte rendu','textarea'),field('next_date','Prochaine échéance','date')],tasks=['Vérifier les consignes','Préparer le passage','Rédiger le compte rendu'],items=['Passage à définir','Forfait périodique']),
 'case':dict(label='Gestion de dossiers',object='Dossier',people='Clients',place='Établissement',workflow='project',fields=[field('reference','Référence interne','reference'),field('purpose','Objet du dossier','textarea')],tasks=['Vérifier la demande','Préparer le dossier'],items=['Accompagnement à définir']),
 'manufacturing':dict(label='Fabrication sur commande',object='Commande',people='Clients',place='Atelier',workflow='order',fields=[field('specification','Spécifications','textarea'),field('materials','Matières / matériaux','textarea'),field('quantity','Quantité','number')],tasks=['Valider les spécifications','Préparer la fabrication','Vérifier la livraison'],items=['Fabrication à définir']),
 'transport':dict(label='Transport',object='Mission',people='Donneurs d’ordre',place='Point de livraison',workflow='intervention',fields=[field('pickup','Point de départ','address'),field('destination','Destination','address'),field('load','Chargement','textarea')],tasks=['Confirmer le trajet','Vérifier les documents'],items=['Transport à définir']),
 'accommodation':dict(label='Hébergement',object='Séjour',people='Voyageurs',place='Hébergement',workflow='rental',fields=[field('start_date','Arrivée souhaitée','date'),field('end_date','Départ souhaité','date'),field('guests','Nombre de voyageurs','number')],tasks=['Vérifier la disponibilité hors Gestrivo','Préparer l’accueil'],items=['Nuitée à définir']),
 'agriculture':dict(label='Production agricole',object='Intervention',people='Clients',place='Parcelle',workflow='intervention',fields=[field('plot','Parcelle / unité'),field('production','Culture / production'),field('lot','Lot','reference'),field('quantity','Quantité','number')],tasks=['Préparer l’intervention','Renseigner le suivi'],items=['Production à définir'])}
SPECS=[
 ('general','Généraliste','Autres activités',['project'],['indépendant','entrepreneur']),
 ('plumber','Plombier','Bâtiment et travaux',['intervention'],['plomberie','sanitaire','chauffagiste']),
 ('electrician','Électricien','Bâtiment et travaux',['intervention'],['électricité','électricien bâtiment']),
 ('painter','Peintre en bâtiment','Bâtiment et travaux',['intervention','project'],['peinture','peintre']),
 ('landscaper','Paysagiste','Jardin et extérieur',['intervention','recurring','project'],['jardinier','espaces verts']),
 ('cleaning','Entreprise de nettoyage','Nettoyage et services',['recurring','intervention'],['ménage','propreté','nettoyeur']),
 ('garage','Garage automobile','Automobile et mobilité',['repair'],['garagiste','mécanicien','mécanique automobile']),
 ('web_agency','Agence web','Numérique et informatique',['project','recurring'],['développeur','création de sites','freelance web']),
 ('consultant','Consultant','Conseil et services',['case','project'],['conseil','consultant indépendant']),
 ('photographer','Photographe','Communication et création',['project','appointment','event'],['photographie','photo','vidéaste']),
 ('beauty','Coiffure et beauté','Beauté et esthétique',['appointment','retail'],['coiffeur','coiffure','esthéticienne','salon de beauté']),
 ('trainer','Formateur','Formation et accompagnement',['training','case'],['formation','organisme de formation','professeur']),
 ('event_planner','Organisateur d’événements','Événementiel et spectacle',['event','project'],['wedding planner','événementiel']),
 ('retailer','Commerce','Commerce et distribution',['retail'],['boutique','commerçant','magasin','e-commerce']),
 ('rental','Location','Autres activités',['rental'],['loueur','location de matériel']),
 ('association','Association','Associations et collectifs',['membership','event'],['club','association culturelle','collectif'])]

REPRESENTATIVE_IDS={s[0] for s in SPECS}
_sector_family={'Bâtiment Et Travaux':'intervention','Habitat, Conception Et Immobilier':'case','Jardin, Extérieur Et Environnement':'intervention','Nettoyage Et Services Aux Locaux':'recurring','Automobile Et Mobilité':'repair','Transport Et Logistique':'transport','Numérique Et Informatique':'project','Communication, Marketing Et Création':'project','Conseil Et Services Aux Entreprises':'case','Professions Juridiques Et Financières':'case','Formation Et Accompagnement':'training','Sport Et Loisirs':'appointment','Beauté Et Esthétique':'appointment','Santé Et Accompagnement':'appointment','Services À La Personne':'recurring','Événementiel Et Spectacle':'event','Restauration Et Alimentation':'retail','Commerce Et Distribution':'retail','Artisanat Et Fabrication':'manufacturing','Industrie Et Maintenance':'repair','Agriculture Et Production':'agriculture','Animaux':'appointment','Tourisme Et Hébergement':'accommodation','Associations Et Structures Collectives':'membership'}
def normalized(value):return ''.join(c for c in unicodedata.normalize('NFKD',value.lower()) if not unicodedata.combining(c))
_known={normalized(name) for _,name,*rest in SPECS}
_sector_display={normalized(s[2]):s[2] for s in SPECS}
CATALOG_EXTRAS=json.loads((ROOT/'professions_catalog.json').read_text())
for entry in CATALOG_EXTRAS:
    if normalized(entry['name']) in _known:continue
    SPECS.append((entry['id'],entry['name'],_sector_display.get(normalized(entry['sector']),entry['sector']),[_sector_family.get(entry['sector'],'case')],[]))

def profile(key):
    spec=next((s for s in SPECS if s[0]==key),None)
    if spec is None:raise Problem('Profil métier inconnu.')
    pid,name,sector,families,aliases=spec;family=FAMILIES[families[0]]
    fields=copy.deepcopy(family['fields'])
    if pid=='painter':fields += [field('surface','Surface à traiter (m²)','number'),field('support','État du support'),field('materials','Peintures / matériaux','textarea')]
    if pid=='landscaper':fields += [field('surface','Surface (m²)','number'),field('plants','Végétaux / matériaux','textarea')]
    if pid=='web_agency':fields += [field('milestones','Jalons','textarea'),field('content_expected','Contenus attendus','textarea'),field('hours_planned','Temps prévu (h)','number'),field('hours_spent','Temps passé déclaré (h)','number')]
    templates_by_profile={'web_agency':[('Site vitrine','forfait'),('Développement sur mesure','jour'),('Maintenance prévue','mois')],'photographer':[('Prise de vue','séance'),('Retouche photo','unité'),('Prestation événementielle','forfait')],'painter':[('Préparation des supports','m²'),('Application de peinture','m²'),('Fournitures','unité')],'landscaper':[('Création paysagère','forfait'),('Entretien d’espaces verts','heure'),('Végétaux et fournitures','unité')],'consultant':[('Mission de conseil','jour'),('Accompagnement','heure')],'beauty':[('Prestation à détailler','séance'),('Produit à détailler','unité')],'event_planner':[('Organisation de l’événement','forfait'),('Installation et démontage','heure')]}
    catalog_items=[dict(title=n,unit=u,price=None) for n,u in templates_by_profile.get(pid,[(n,'unité' if 'retail' in families else 'heure' if 'Main-d’œuvre' in n else 'forfait') for n in family['items']])]
    missing=['invoices','payments','signature','files','portal']
    if any(f in families for f in ('appointment','rental','training','accommodation')):missing+=['booking','calendar']
    if 'retail' in families or 'repair' in families:missing+=['stock']
    return dict(coverage='representative' if pid in REPRESENTATIVE_IDS else 'family',administrative_only='Santé' in sector or 'Juridiques' in sector,id=pid,name=name,sector=sector,synonyms=aliases,description='Gestion administrative '+name.lower()+', sur le socle commun Gestrivo.',families=families,version=VERSION,modules=['clients','prospects','quotes','projects','tasks','offers','expenses','reports'],optional_modules=['campaigns','estimator','messages'],unavailable_modules=missing,vocabulary={'people':family['people'],'record':family['object'],'records':'Dossiers de location' if family['object']=='Dossier de location' else family['object']+'s','place':family['place']},fields=fields,workflow=copy.deepcopy(WORKFLOWS[family['workflow']]),views=['list','by_step'],indicators=['active_records','overdue_records','open_tasks','accepted_quotes','expenses'],task_templates=family['tasks'],document_templates=['internal_sheet','quote_draft'],catalog_templates=catalog_items,units=UNITS,pricing_modes=['unit','hour','day','fixed'],planning={'available':False,'timezone':'Europe/Paris'},suggested_roles=['owner','editor','viewer'])

def search(query='',sector=''):
    def norm(s):return ''.join(c for c in unicodedata.normalize('NFKD',s.lower()) if not unicodedata.combining(c))
    query=norm(query)
    candidates=[p for p in (profile(s[0]) for s in SPECS) if not sector or p['sector']==sector]
    matched=[p for p in candidates if not query or query in norm(' '.join([p['name'],p['sector'],*p['synonyms']]))]
    if query and not matched:
        from difflib import SequenceMatcher
        ranked=sorted(((max(SequenceMatcher(None,query,norm(v)).ratio() for v in [p['name'],*p['synonyms']]),p) for p in candidates),key=lambda pair:pair[0],reverse=True)
        matched=[p for score,p in ranked[:8] if score>=.48]
    return matched

def init(store):
    with store.db() as c:
        statements='''CREATE TABLE IF NOT EXISTS profession_config(id INTEGER PRIMARY KEY CHECK(id=1),version INTEGER NOT NULL,profile_id TEXT NOT NULL,applied INTEGER NOT NULL,data TEXT NOT NULL,updated TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS profession_history(version INTEGER PRIMARY KEY,profile_id TEXT NOT NULL,data TEXT NOT NULL,updated TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS profession_draft(id INTEGER PRIMARY KEY CHECK(id=1),version INTEGER NOT NULL,step INTEGER NOT NULL,data TEXT NOT NULL,updated TEXT NOT NULL);'''
        for statement in statements.split(';'):
            if statement.strip():c.execute(statement)

def default():return dict(identity={'name':'','logo_url':'','email':'','phone':'','address':'','website':'','country':'FR','language':'fr','currency':'EUR','timezone':'Europe/Paris'},activity={'profile_id':'general','specialty':'','secondary':[],'description':'','customer_type':'mixed'},organization={'type':'independent','headcount':1,'locations':'','work_modes':[]},sales_models=['services'],modules=profile('general')['modules'],overrides={},automation={'checklist':False})

def current(store):
    init(store)
    with store.db() as c:r=c.execute('SELECT * FROM profession_config WHERE id=1').fetchone()
    if not r:return dict(version=0,profile_id='general',applied=False,data=default(),updated=None)
    return dict(version=r['version'],profile_id=r['profile_id'],applied=bool(r['applied']),data=json.loads(r['data']),updated=r['updated'])

def effective(config):
    d=config['data'];pid=d['activity']['profile_id']
    base=profile('general' if pid=='custom' else pid)
    if pid=='custom':
        families=d['activity'].get('families') or ['project'];family=FAMILIES[families[0]]
        base.update(id='custom',name=d['activity'].get('custom_name') or 'Mon activité',families=families,fields=copy.deepcopy(family['fields']),workflow=copy.deepcopy(WORKFLOWS[family['workflow']]),task_templates=family['tasks'],catalog_templates=[dict(title=n,unit='forfait',price=None) for n in family['items']],vocabulary=dict(people=family['people'],record=family['object'],records='Dossiers de location' if family['object']=='Dossier de location' else family['object']+'s',place=family['place']))
    # Saved overrides have precedence over updated registry recommendations.
    overrides=copy.deepcopy(d.get('overrides',{}))
    vocabulary={**base['vocabulary'],**overrides.pop('vocabulary',{})}
    base.update(overrides);base['vocabulary']=vocabulary
    if pid=='custom':base['coverage']='custom';base['description']='Gestion de votre activité personnalisée.'
    if d['activity'].get('description'):base['description']=d['activity']['description']
    base['customer_type']=d['activity']['customer_type'];base['modules']=d['modules'];base['identity']=d['identity'];base['config_version']=config['version'];base['secondary']=d['activity']['secondary'];base['automation']=d['automation']
    return base

def for_role(profile,role):
    value=copy.deepcopy(profile)
    value['fields']=[f for f in value['fields'] if role in f.get('read_roles',['owner','editor','viewer'])]
    return value

def short(value,label,limit=300):
    if not isinstance(value,str) or len(value)>limit or any(ord(c)<32 and c not in '\n\t' for c in value):raise Problem(label+' invalide.')
    return value.strip()

def validate_fields(fields):
    if not isinstance(fields,list) or len(fields)>30:raise Problem('30 champs métier maximum.')
    result=[];ids=set()
    for i,f in enumerate(fields):
        if not isinstance(f,dict):raise Problem('Définition de champ invalide.')
        key=f.get('id');kind=f.get('type')
        if not isinstance(key,str) or not re.fullmatch('[a-z][a-z0-9_]{0,39}',key) or key in ids or kind not in TYPES:raise Problem('Identifiant ou type de champ invalide.')
        ids.add(key);label=short(f.get('label',''),'Libellé',120)
        if not label:raise Problem('Libellé de champ obligatoire.')
        d=field(key,label,kind);d.update(order=i,help=short(f.get('help',''),'Aide',500))
        for k in ('required','visible','searchable'):
            if k in f and type(f[k]) is not bool:raise Problem('Option de champ invalide.')
            d[k]=f.get(k,d[k])
        for k,allowed in [('read_roles',{'owner','editor','viewer'}),('write_roles',{'owner','editor'})]:
            values=f.get(k,d[k])
            if not isinstance(values,list) or not values or any(v not in allowed for v in values) or 'owner' not in values:raise Problem('Droits de champ invalides.')
            d[k]=list(dict.fromkeys(values))
        if kind in ('select','multiselect'):
            options=f.get('options',[])
            if not isinstance(options,list) or not 1<=len(options)<=30:raise Problem('Une liste doit proposer de 1 à 30 choix.')
            d['options']=[short(v,'Choix',100) for v in options]
            if any(not v for v in d['options']) or len(set(d['options']))!=len(d['options']):raise Problem('Choix vides ou dupliqués.')
        if kind in ('number','amount','duration'):
            for k in ('min','max'):
                if k in f:
                    v=Decimal(str(f[k]))
                    if not v.is_finite() or abs(v)>100000000:raise Problem('Borne de champ invalide.')
                    d[k]=str(v)
            if 'min' in d and 'max' in d and Decimal(d['min'])>Decimal(d['max']):raise Problem('Bornes inversées.')
        d['default']=f.get('default',d['default']);validate_value(d,d['default'],required=False)
        result.append(d)
    return result

def validate_workflow(w):
    if not isinstance(w,dict):raise Problem('Processus invalide.')
    steps=w.get('steps',[])
    if not isinstance(steps,list) or not 2<=len(steps)<=20:raise Problem('Processus : de 2 à 20 étapes.')
    ids=[]
    for s in steps:
        key=s.get('id')
        if not isinstance(key,str) or not re.fullmatch('[a-z][a-z0-9_]{0,39}',key) or key in ids or s.get('state') not in ('planned','active','done','cancelled'):raise Problem('Étape invalide.')
        ids.append(key)
        if not short(s.get('label',''),'Étape',100):raise Problem('Nom d’étape requis.')
    for s in steps:
        if not isinstance(s.get('next'),list) or any(k not in ids for k in s['next']):raise Problem('Transition invalide.')
    return dict(id=short(w.get('id','custom'),'Processus',40),name=short(w.get('name','Mon processus'),'Processus',100),steps=[dict(id=s['id'],label=s['label'].strip(),state=s['state'],next=list(dict.fromkeys(s['next']))) for s in steps])

def validate(x):
    if not isinstance(x,dict):raise Problem('Configuration attendue.')
    d=default()
    identity=x.get('identity',{})
    for k in d['identity']:d['identity'][k]=short(identity.get(k,d['identity'][k]),k,2000 if k=='address' else 500)
    if not 1<=len(d['identity']['name'])<=120:raise Problem('Nom de l’entreprise requis, 120 caractères maximum.')
    for k in ('logo_url','website'):
        value=d['identity'][k]
        if value and (urlsplit(value).scheme!='https' or not urlsplit(value).netloc):raise Problem('URL HTTPS requise pour '+k+'.')
    if d['identity']['language']!='fr' or d['identity']['currency']!='EUR':raise Problem('Cette livraison gère le français et l’euro. Autres langues et devises indisponibles.')
    if not re.fullmatch('[A-Z]{2}',d['identity']['country']):raise Problem('Code pays invalide.')
    try:ZoneInfo(d['identity']['timezone'])
    except (ValueError,ZoneInfoNotFoundError):raise Problem('Fuseau horaire inconnu.')
    if d['identity']['email'] and not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',d['identity']['email']):raise Problem('Email invalide.')
    activity=x.get('activity',{});pid=activity.get('profile_id','general')
    if pid!='custom':profile(pid)
    d['activity'].update(profile_id=pid,specialty=short(activity.get('specialty',''),'Spécialité'),description=short(activity.get('description',''),'Description',3000),customer_type=activity.get('customer_type','mixed'))
    if d['activity']['customer_type'] not in ('individual','business','mixed'):raise Problem('Clientèle invalide.')
    secondary=activity.get('secondary',[])
    if not isinstance(secondary,list) or len(secondary)>6 or len(set(secondary))!=len(secondary):raise Problem('Six activités secondaires distinctes maximum.')
    for key in secondary:
        profile(key)
        if key==pid:raise Problem('Le métier principal est déjà sélectionné.')
    d['activity']['secondary']=secondary
    if pid=='custom':
        d['activity']['custom_name']=short(activity.get('custom_name',''),'Métier personnalisé',150)
        if not d['activity']['custom_name']:raise Problem('Nommez votre métier.')
        families=activity.get('families',['project'])
        if not isinstance(families,list) or not families or any(f not in FAMILIES for f in families):raise Problem('Famille fonctionnelle invalide.')
        d['activity']['families']=list(dict.fromkeys(families))
    org=x.get('organization',{});d['organization'].update(type=org.get('type','independent'),locations=short(org.get('locations',''),'Lieux',2000),headcount=org.get('headcount',1),work_modes=org.get('work_modes',[]))
    if d['organization']['type'] not in ('independent','employees','collective','association','agency','network') or type(d['organization']['headcount']) is not int or not 1<=d['organization']['headcount']<=100000:raise Problem('Organisation invalide.')
    for values,allowed,label in [(d['organization']['work_modes'],{'remote','onsite','workshop','customer'},'Modes de travail'),(x.get('sales_models',['services']),{'services','products','time','fixed','subscriptions','rentals','reservations','interventions','projects'},'Modèles commerciaux')]:
        if not isinstance(values,list) or any(v not in allowed for v in values):raise Problem(label+' invalides.')
    d['sales_models']=x.get('sales_models',['services'])
    modules=x.get('modules',d['modules'])
    if not isinstance(modules,list) or any(m not in AVAILABLE for m in modules):raise Problem('Module indisponible ou inconnu.')
    d['modules']=list(dict.fromkeys(modules))
    overrides=x.get('overrides',{})
    if not isinstance(overrides,dict) or set(overrides)-{'vocabulary','fields','workflow','task_templates','units','catalog_templates'}:raise Problem('Personnalisation inconnue.')
    for k,v in overrides.items():
        if k=='fields':d['overrides'][k]=validate_fields(v)
        elif k=='workflow':d['overrides'][k]=validate_workflow(v)
        elif k=='vocabulary':
            if not isinstance(v,dict) or set(v)-{'people','record','records','place'}:raise Problem('Vocabulaire invalide.')
            d['overrides'][k]={name:short(value,'Vocabulaire',70) for name,value in v.items()}
            if any(not value for value in d['overrides'][k].values()):raise Problem('Vocabulaire vide.')
        elif k in ('task_templates','units'):
            if not isinstance(v,list) or len(v)>30:raise Problem('Liste trop longue.')
            d['overrides'][k]=[short(value,'Modèle',150) for value in v]
            if any(not value for value in d['overrides'][k]):raise Problem('Les modèles et unités doivent être renseignés.')
        else:raise Problem('Les modèles catalogue se gèrent depuis les suggestions du profil.')
    auto=x.get('automation',{'checklist':False})
    if not isinstance(auto,dict) or set(auto)-{'checklist'} or type(auto.get('checklist',False)) is not bool:raise Problem('Automatisation invalide.')
    d['automation']={'checklist':auto.get('checklist',False)}
    if d['automation']['checklist'] and 'tasks' not in d['modules']:raise Problem('La checklist automatique nécessite le module Tâches.')
    return d

def preview(store,data,active_modules=None):
    d=validate(data);old=current(store);before=effective(old);before['modules']=active_modules if active_modules is not None else before['modules'];after=effective(dict(version=old['version']+1,data=d))
    return dict(profile=after,changes={'modules_added':sorted(set(after['modules'])-set(before['modules'])),'modules_hidden':sorted(set(before['modules'])-set(after['modules'])),'fields_added':[f['label'] for f in after['fields'] if f['id'] not in {f['id'] for f in before['fields']}],'preserved':['Fiches et dossiers existants','Champs et processus historiques','PDF déjà émis','Tarifs et catalogue enregistrés'],'warnings':['Les recommandations ne créent ni réservation, ni stock, ni paiement.','Les nouveaux dossiers utilisent cette configuration ; les dossiers existants conservent leur processus.']},expected_version=old['version'])

def apply(store,data,version):
    d=validate(data);init(store)
    with store.db() as c:
        c.execute('BEGIN IMMEDIATE');old=current(store)
        if type(version) is not int or version!=old['version']:raise Problem('La configuration a changé. Rechargez l’aperçu avant d’appliquer.')
        v=version+1;pid=d['activity']['profile_id'];updated=now();payload=json.dumps(d,ensure_ascii=False)
        c.execute('INSERT INTO profession_history VALUES(?,?,?,?)',(v,pid,payload,updated))
        c.execute('INSERT INTO profession_config VALUES(1,?,?,1,?,?) ON CONFLICT(id) DO UPDATE SET version=excluded.version,profile_id=excluded.profile_id,applied=1,data=excluded.data,updated=excluded.updated',(v,pid,payload,updated))
    return current(store)

def save_draft(store,x):
    init(store);data=x.get('data');step=x.get('step');version=x.get('version')
    if not isinstance(data,dict) or len(json.dumps(data))>60000 or type(step) is not int or not 1<=step<=7:raise Problem('Brouillon de configuration invalide.')
    with store.db() as c:
        c.execute('BEGIN IMMEDIATE');row=c.execute('SELECT version FROM profession_draft WHERE id=1').fetchone();old=row[0] if row else 0
        if type(version) is not int or version!=old:raise Problem('Le brouillon a changé dans une autre session.')
        c.execute('INSERT INTO profession_draft VALUES(1,?,?,?,?) ON CONFLICT(id) DO UPDATE SET version=excluded.version,step=excluded.step,data=excluded.data,updated=excluded.updated',(old+1,step,json.dumps(data),now()))
    return {'version':old+1}

def settings(store):
    config=current(store)
    with store.db() as c:
        row=c.execute('SELECT * FROM profession_draft WHERE id=1').fetchone();history=[dict(r) for r in c.execute('SELECT version,profile_id,updated FROM profession_history ORDER BY version DESC LIMIT 20')]
    return dict(config=config,effective=effective(config),draft=dict(version=row['version'],step=row['step'],data=json.loads(row['data'])) if row else None,history=history,profiles=[profile(pid) for pid in REPRESENTATIVE_IDS],families=FAMILIES,workflows=WORKFLOWS,available=AVAILABLE,unavailable=UNAVAILABLE,sectors=sorted({s[2] for s in SPECS}),customer_kinds=CUSTOMER_KINDS,field_types=sorted(TYPES))

def restore(store,revision,version):
    init(store)
    with store.db() as c:r=c.execute('SELECT data FROM profession_history WHERE version=?',(revision,)).fetchone()
    if not r:raise Problem('Version de configuration introuvable.')
    return apply(store,json.loads(r[0]),version)

def validate_value(f,value,required=None):
    required=f['required'] if required is None else required
    empty=value is None or value=='' or value==[]
    if empty:
        if required:raise Problem(f['label']+' est obligatoire.')
        return None
    kind=f['type']
    if kind=='checkbox':
        if type(value) is not bool:raise Problem(f['label']+' : coche attendue.')
        return value
    if kind in ('number','amount','duration'):
        try:
            if isinstance(value,bool):raise InvalidOperation
            n=Decimal(str(value).replace(',','.'))
            if not n.is_finite() or abs(n)>100000000 or n.as_tuple().exponent < (-2 if kind=='amount' else -4):raise InvalidOperation
            if 'min' in f and n<Decimal(f['min']) or 'max' in f and n>Decimal(f['max']) or kind=='duration' and n<0:raise InvalidOperation
            return str(n)
        except (InvalidOperation,ValueError,TypeError):raise Problem(f['label']+' : nombre invalide.')
    if kind=='multiselect':
        if not isinstance(value,list) or any(v not in f['options'] for v in value) or len(set(value))!=len(value):raise Problem(f['label']+' : sélection invalide.')
        return value
    value=short(value,f['label'],4000 if kind in ('textarea','address') else 500)
    if kind=='select' and value not in f['options']:raise Problem(f['label']+' : choix invalide.')
    try:
        if kind=='date':date.fromisoformat(value)
        if kind=='time':time.fromisoformat(value)
    except ValueError:raise Problem(f['label']+' : date ou heure invalide.')
    if kind=='email' and not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',value):raise Problem(f['label']+' : email invalide.')
    if kind=='url' and (urlsplit(value).scheme not in ('https','http') or not urlsplit(value).netloc):raise Problem(f['label']+' : URL invalide.')
    if kind=='relation' and not re.fullmatch(r'[a-f0-9]{32}',value):raise Problem(f['label']+' : référence de dossier invalide.')
    return value
