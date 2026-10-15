"""PDF worker: JSON on stdin, PDF on stdout. All fonts and processing are local."""
import io,json,sys
from datetime import date
from decimal import Decimal
from pathlib import Path
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT,TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle,getSampleStyleSheet
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle,PageBreak,KeepTogether

ROOT=Path(__file__).resolve().parent
for family,file in [('Devma','Poppins-Regular.ttf'),('DevmaBold','Poppins-SemiBold.ttf')]:pdfmetrics.registerFont(TTFont(family,str(ROOT/'web/assets'/file)))
pdfmetrics.registerFontFamily('Devma',normal='Devma',bold='DevmaBold',italic='Devma',boldItalic='DevmaBold')
INK=colors.HexColor('#151d48');PURPLE=colors.HexColor('#5d5fef');MUTED=colors.HexColor('#737791');LINE=colors.HexColor('#e9edf4');PALE=colors.HexColor('#f5f4ff')
WIDTH=A4[0]-80
STYLES={
 'body':ParagraphStyle('body',fontName='Devma',fontSize=8.3,leading=12,textColor=INK,spaceAfter=5,splitLongWords=True),
 'small':ParagraphStyle('small',fontName='Devma',fontSize=7.2,leading=10.4,textColor=MUTED,spaceAfter=4,splitLongWords=True),
 'title':ParagraphStyle('title',fontName='DevmaBold',fontSize=19,leading=25,textColor=INK,spaceAfter=12),
 'section':ParagraphStyle('section',fontName='DevmaBold',fontSize=11,leading=16,textColor=INK,spaceBefore=13,spaceAfter=7,keepWithNext=True),
 'table':ParagraphStyle('table',fontName='Devma',fontSize=7.4,leading=10.5,textColor=INK,splitLongWords=True),
 'tablehead':ParagraphStyle('tablehead',fontName='DevmaBold',fontSize=7.1,leading=10,textColor=INK),
 'right':ParagraphStyle('right',fontName='Devma',fontSize=8,leading=11,textColor=INK,alignment=TA_RIGHT),
 'total':ParagraphStyle('total',fontName='DevmaBold',fontSize=10,leading=15,textColor=PURPLE,alignment=TA_RIGHT)}
def clean(v):return str(v or '').replace('\u2011','-').replace('\u2013','-').replace('\u2014','-').replace('\u202f',' ').replace('\xa0',' ')
def para(v,style='body'):return Paragraph(escape(clean(v)).replace('\n','<br/>'),STYLES[style])
def eur(v):return 'A confirmer' if v is None else f'{Decimal(v):,.2f}'.replace(',',' ').replace('.',',')+' €'
def when(v):
 try:return date.fromisoformat(v[:10]).strftime('%d/%m/%Y')
 except (ValueError,TypeError):return 'A renseigner'
def value(v):return clean(v) or 'A compléter'

class Pages(Canvas):
 def __init__(self,*args,**kwargs):super().__init__(*args,**kwargs);self._states=[]
 def showPage(self):self._states.append(dict(self.__dict__));self._startPage()
 def save(self):
  count=len(self._states)
  for state in self._states:
   self.__dict__.update(state);self.setFont('Devma',7);self.setFillColor(MUTED);self.drawRightString(A4[0]-40,22,f'Page {self._pageNumber} / {count}');super().showPage()
  super().save()

def build(s):
 out=io.BytesIO();d=s['data'];p=s['supplier'];t=s['totals'];draft=s.get('draft',False)
 ref=s.get('number') or 'BROUILLON - SANS NUMERO';doc=SimpleDocTemplate(out,pagesize=A4,rightMargin=40,leftMargin=40,topMargin=58,bottomMargin=47,title=(p.get('trade_name') or p.get('legal_name') or 'Devis')+' - '+ref,author=value(p['legal_name']))
 def frame(c,doc):
  c.saveState();c.setFillColor(PURPLE);c.setFont('DevmaBold',14);c.drawString(40,A4[1]-33,clean(p.get('trade_name') or p.get('legal_name') or 'Devis')[:40]);c.setFillColor(MUTED);c.setFont('Devma',7);c.drawRightString(A4[0]-40,A4[1]-30,'DEVIS DE PRESTATIONS')
  c.setStrokeColor(LINE);c.line(40,A4[1]-42,A4[0]-40,A4[1]-42);c.line(40,38,A4[0]-40,38);c.setFont('Devma',6.4);c.drawString(40,24,clean(ref)+'  |  '+s['legal_version'])
  if draft:
   c.saveState();c.translate(A4[0]/2,A4[1]/2);c.rotate(40);c.setFillColor(colors.HexColor('#eeeef5'));c.setFont('DevmaBold',49);c.drawCentredString(0,0,'BROUILLON');c.restoreState()
  c.restoreState()
 flow=[para('Devis sur mesure','title'),para(ref+'  |  Date : '+when(s['date'])+'  |  Valable jusqu’au '+when(d['valid_until']),'small')]
 if draft:
  banner=Table([[para('BROUILLON NON EMIS - ne constitue pas une proposition définitive. Informations professionnelles ou contractuelles à compléter.','body')]],colWidths=[WIDTH]);banner.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),PALE),('BOX',(0,0),(-1,-1),.5,LINE),('TOPPADDING',(0,0),(-1,-1),9),('BOTTOMPADDING',(0,0),(-1,-1),9)]));flow+=[banner,Spacer(1,10)]
 name=value(p['legal_name'])+(' - Entrepreneur individuel (EI)' if p['entity']=='EI' else (' - '+p['legal_form'] if p['legal_form'] else ''))
 seller=[name,('Nom commercial : '+p['trade_name']) if p['trade_name'] else '',value(p['address']),value(p['postcode'])+' '+value(p['city'])+' - '+value(p['country']), 'SIREN : '+value(p['siren'])+' | SIRET : '+value(p['siret']),value(p['registration']),('Capital : '+p['capital']) if p['entity']=='company' else '',('TVA : '+p['vat_number']) if p['vat_number'] else '',value(p['email'])+' | '+value(p['phone'])]
 client=d['customer'];buyer=[value(client['name']),value(client['address']),value(client['postcode'])+' '+value(client['city'])+' - '+value(client['country']),('SIREN : '+client['siren']) if client['siren'] else '',('TVA : '+client['vat_number']) if client['vat_number'] else '',('Interlocuteur : '+client['contact']) if client['contact'] else '',value(client['email'])]
 parties=Table([[para('PRESTATAIRE','tablehead'),para('CLIENT PARTICULIER' if d['client_kind']=='consumer' else 'CLIENT / ORGANISME' if d['client_kind']=='protected' else 'CLIENT PROFESSIONNEL','tablehead')],[para('\n'.join(x for x in seller if x)),para('\n'.join(x for x in buyer if x))]],colWidths=[WIDTH/2,WIDTH/2],hAlign='LEFT',splitInRow=1)
 parties.setStyle(TableStyle([('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),0),('RIGHTPADDING',(0,0),(-1,-1),15),('BOTTOMPADDING',(0,0),(-1,-1),6)]));flow.extend([parties,Spacer(1,8),para(d['title'],'section')])
 if s.get('parent_number'):flow.append(para('Nouvelle proposition faisant référence au devis '+s['parent_number']+'. Son remplacement éventuel requiert l’accord des parties.','small'))
 rows=[[para(x,'tablehead') for x in ['Prestation / livrable','Qté','Unité','PU HT','Remise','TVA','Total HT']]]
 selected=[r for r in t['rows'] if not r['optional']];options=[r for r in t['rows'] if r['optional']]
 for r in selected:
  label=value(r['label'])+('\n'+r['detail'] if r['detail'] else '')
  rows.append([para(label,'table'),para(r['quantity'],'right'),para(r['unit'],'table'),para(eur(r['unit_price']),'right'),para(r['discount_percent']+' %','right'),para((r['vat_rate']+' %') if r['vat_rate'] is not None else '?','right'),para(eur(r['total_ht']),'right')])
 if len(rows)==1:rows.append([para('Aucune prestation retenue - compléter le devis','table')]+['']*6)
 widths=[WIDTH-284,29,36,62,39,43,75]
 table=Table(rows,colWidths=widths,repeatRows=1,hAlign='LEFT',splitInRow=1);table.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),PALE),('VALIGN',(0,0),(-1,-1),'TOP'),('LINEBELOW',(0,0),(-1,0),.7,LINE),('LINEBELOW',(0,1),(-1,-1),.3,LINE),('LEFTPADDING',(0,0),(-1,-1),5),('RIGHTPADDING',(0,0),(-1,-1),5),('TOPPADDING',(0,0),(-1,-1),8),('BOTTOMPADDING',(0,0),(-1,-1),8)]));flow.extend([table,Spacer(1,9)])
 if Decimal(d['discount_percent']):flow.append(para('Remise générale de '+d['discount_percent']+' % appliquée aux lignes. Réductions déjà déduites des totaux.','small'))
 summary=[['Total HT',eur(t['total_ht'])],['TVA'+(' '+t['vat_rate']+' %' if t['vat_rate'] is not None else ' non confirmée'),eur(t['vat'])],['Total TTC',eur(t['total_ttc'])],['Acompte TTC prévu ('+d['advance_percent']+' %)',eur(t['advance'])],['Solde TTC prévu',eur(t['balance'])]]
 totals_table=Table([[para(a),para(b,'total' if a=='Total TTC' else 'right')] for a,b in summary],colWidths=[180,112],hAlign='RIGHT');totals_table.setStyle(TableStyle([('BACKGROUND',(0,2),(-1,2),PALE),('LINEABOVE',(0,2),(-1,2),.5,LINE),('TOPPADDING',(0,0),(-1,-1),5),('BOTTOMPADDING',(0,0),(-1,-1),5)]));flow.extend([totals_table,Spacer(1,6)])
 if s.get('vat_notice'):flow.append(para(s['vat_notice'],'small'))
 if not d['vat_mode']:flow.append(para('TVA non confirmée : seul le montant HT peut être retenu pour préparer ce brouillon.','small'))
 if options:
  flow.append(para('Options non comprises dans les totaux','section'))
  for r in options:flow.append(para(r['label']+' - '+r['quantity']+' '+r['unit']+' - '+eur(r['total_ht'])+' HT / '+eur(r['total_ttc'])+' TTC. '+r['detail']))
  flow.append(para('Une option nécessite un accord chiffré distinct ; la seule signature de ce devis ne la rend pas incluse.','small'))
 flow.append(PageBreak())
 flow.append(para('Périmètre et exécution','title'))
 for title,key in [('Périmètre exact','scope'),('Livrables remis','deliverables'),('Exclusions et frais tiers','exclusions'),('Date ou délai de livraison','delivery'),('Conditions de démarrage','start_conditions')]:flow.extend([para(title,'section'),para(value(d[key]))])
 flow.extend([para('Conditions contractuelles','section')])
 for title,body in s['clauses']:flow.extend([para(title,'section'),para(body)])
 if p.get('insurance'):flow.extend([para('Assurance déclarée par le prestataire','section'),para(p['insurance'])])
 if d.get('additional_terms'):flow.extend([para('Conditions particulières convenues','section'),para(d['additional_terms'])])
 if d['data_processing']=='processor' and d['dpa_terms']:flow.extend([PageBreak(),para('Annexe - traitement de données personnelles','title'),para(d['dpa_terms'])])
 agreement=[para('Acceptation de la proposition','section'),para('Bon pour accord sur le devis '+(s.get('number') or '(brouillon non émis)')+', son périmètre et les conditions reproduites dans ce document. Les parties conservent chacune leur exemplaire. Aucune signature n’a été apposée par l’application.'),Spacer(1,8)]
 signature=Table([[para('Le prestataire','tablehead'),para('Le client - représentant habilité','tablehead')],[para('Nom, qualité, date, lieu et signature :'),para('Nom, qualité, date, lieu et signature :')],['','']],colWidths=[WIDTH/2,WIDTH/2],rowHeights=[20,28,55]);signature.setStyle(TableStyle([('BOX',(0,0),(0,-1),.5,LINE),('BOX',(1,0),(1,-1),.5,LINE),('VALIGN',(0,0),(-1,-1),'TOP'),('TOPPADDING',(0,0),(-1,-1),7)]));agreement.append(signature);flow.append(KeepTogether(agreement))
 doc.build(flow,onFirstPage=frame,onLaterPages=frame,canvasmaker=Pages)
 return out.getvalue()

if __name__=='__main__':sys.stdout.buffer.write(build(json.load(sys.stdin)))
