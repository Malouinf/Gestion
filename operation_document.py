"""Internal administrative sheet. Never a contract, invoice or proof of payment."""
import io
from html import escape
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
import operations
import profiles
from core import Problem

def pdf(store,rid,role):
    row=next((r for r in operations.listing(store,role)['records'] if r['id']==rid),None)
    if not row:raise Problem('Dossier introuvable.')
    schema=row['schema'];data=row['data'];config=profiles.current(store)
    out=io.BytesIO();doc=SimpleDocTemplate(out,title='Gestrivo — fiche interne',author=config['data']['identity']['name'],leftMargin=42,rightMargin=42,topMargin=42,bottomMargin=42)
    styles=getSampleStyleSheet();styles.add(ParagraphStyle(name='Detail',fontName='Helvetica',fontSize=10,leading=15,spaceAfter=10,textColor=colors.HexColor('#323044')))
    def para(value,style='Detail'):return Paragraph(escape(str(value)).replace('\n','<br/>'),styles[style])
    workflow=schema['workflow'] if schema else None
    step=next((s['label'] for s in workflow['steps'] if s['id']==row['workflow_step']),data['status']) if workflow else data['status']
    story=[para('Gestrivo — '+(schema['vocabulary']['record'] if schema else 'Fiche de suivi'),'Title'),para('Fiche administrative interne · ne vaut ni contrat, ni facture, ni signature.'),para(data['title'],'Heading1'),para('Référence : '+rid),para('Activité / configuration historique : '+(schema['name']+' / '+str(row['profile_version']) if schema else 'Dossier antérieur au moteur métier')),para('État : '+step)]
    for key,label in [('client','Contact'),('due','Échéance'),('assignee','Responsable'),('description','Description'),('reference','Référence associée')]:
        if data.get(key):story += [para(label,'Heading3'),para(data[key])]
    for f in schema['fields'] if schema else []:
        value=row['custom'].get(f['id'])
        if value is not None and value!='':story += [para(f['label'],'Heading3'),para(', '.join(value) if isinstance(value,list) else 'Oui' if value is True else 'Non' if value is False else value)]
    story += [Spacer(1,18),para('Gestrivo · Conçu par Devma Digital Studio')]
    doc.build(story);return out.getvalue()
