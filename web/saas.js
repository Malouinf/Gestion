const $=id=>document.getElementById(id);
let token='',register=false;
function status(message,error=false){$('status').textContent=message;$('status').classList.toggle('error',error);}
async function api(path,data){const r=await fetch('/api/'+path,{method:data===undefined?'GET':'POST',headers:{'Content-Type':'application/json','X-Devma-Token':token},...(data===undefined?{}:{body:JSON.stringify(data)})});const value=await r.json();if(r.status===401){location.assign('/login');throw Error('Session expirée.');}if(!r.ok)throw Error(value.error||'Opération impossible.');return value;}
function run(fn){return async e=>{e?.preventDefault();const buttons=[...document.querySelectorAll('button')];buttons.forEach(b=>b.disabled=true);try{status('');await fn(e);}catch(error){status(error.message,true);}finally{buttons.forEach(b=>b.disabled=false);}};}
function data(form){return Object.fromEntries(new FormData(form));}
if($('auth-form')){
 const mode=value=>{register=value;$('register-fields').hidden=!value;$('company').required=value;$('password').minLength=value?12:1;$('password').autocomplete=value?'new-password':'current-password';$('auth-title').textContent=value?'Votre prochain chapitre.':'Heureux de vous retrouver.';$('auth-description').textContent=value?'Créez votre espace ou rejoignez votre équipe.':'Connectez-vous à votre espace entreprise.';$('auth-submit').textContent=value?'Créer mon compte':'Se connecter';$('login-tab').setAttribute('aria-pressed',String(!value));$('register-tab').setAttribute('aria-pressed',String(value));status('');};
 $('login-tab').onclick=()=>mode(false);$('register-tab').onclick=()=>mode(true);
 $('auth-form').onsubmit=run(async()=>{await api('auth/'+(register?'register':'login'),{email:$('email').value,password:$('password').value,company:$('company').value,invitation:$('invitation').value.trim()});location.assign(register&&!$('invitation').value.trim()?'/setup':'/');});
 }else{
 const roleLabels={owner:'Propriétaire',editor:'Collaborateur',viewer:'Lecteur'};
 const text=(tag,value)=>{const el=document.createElement(tag);el.textContent=value;return el;};
 const pending=new Set();for(const f of document.querySelectorAll('form'))f.addEventListener('input',()=>pending.add(f.id));
 window.addEventListener('beforeunload',e=>{if(pending.size){e.preventDefault();e.returnValue='';}});
 for(const b of document.querySelectorAll('[data-pane]'))b.onclick=()=>{for(const panel of document.querySelectorAll('[data-panel]'))panel.hidden=panel.dataset.panel!==b.dataset.pane;for(const item of document.querySelectorAll('[data-pane]'))item.toggleAttribute('aria-current',item===b);status('');};
 async function refresh(initial=false){
  token=(await api('session')).token;const a=await api('account');$('company-title').textContent=a.company;$('identity').textContent=a.email+' · '+roleLabels[a.role];
  $('owner-panel').hidden=a.role!=='owner';$('rename-panel').hidden=a.role!=='owner';$('modules-panel').hidden=a.role!=='owner';$('team-readonly').hidden=a.role==='owner';$('modules-readonly').hidden=a.role==='owner';
  if(initial){$('space-name').value=a.company;$('account-email').value=a.email;for(const [k,v] of Object.entries(a.personal))if($('personal-form').elements[k])$('personal-form').elements[k].value=v;
   $('configure-activity').hidden=a.role!=='owner';if(a.role==='owner'){const config=await api('profession');$('profession-caption').textContent=config.config.applied?config.effective.name+' · configuration enregistrée':'Votre activité reste à configurer.';}else $('profession-caption').textContent='Le propriétaire gère la configuration métier de cet espace.';
   $('module-options').replaceChildren();for(const [key,label] of Object.entries({clients:'Clients et contacts',prospects:'Prospects',projects:'Dossiers métier',tasks:'Tâches',expenses:'Dépenses',offers:'Catalogue',campaigns:'Campagnes',estimator:'Simulateur',quotes:'Devis',messages:'Messagerie',reports:'Indicateurs'})){const line=text('label',label);line.className='module-option';const input=document.createElement('input');input.type='checkbox';input.name='enabled';input.value=key;input.checked=a.modules.includes(key);line.prepend(input);$('module-options').append(line);}
  }
  $('spaces').replaceChildren();for(const s of a.spaces){const row=text('div','');row.className='space';row.append(text('strong',s.name),text('p',roleLabels[s.role]));const b=text('button','Ouvrir cet espace');b.onclick=run(async()=>{if(pending.size&&!confirm('Abandonner les modifications non enregistrées ?'))return;await api('account/switch',{tenant:s.id});pending.clear();location.assign('/');});row.append(b);$('spaces').append(row);}
  $('members').replaceChildren();for(const m of a.members){const row=text('div','');row.className='member';row.append(text('strong',m.email));if(m.role==='owner')row.append(text('p','Propriétaire'));else{const select=document.createElement('select');select.setAttribute('aria-label','Accès de '+m.email);for(const [value,label] of [['editor','Collaborateur'],['viewer','Lecteur'],['remove','Retirer de l’équipe']]){const o=text('option',label);o.value=value;select.append(o);}select.value=m.role;select.onchange=run(async()=>{await api('account/member',{user:m.id,role:select.value});await refresh();status('Accès mis à jour.');});row.append(select);}$('members').append(row);}
 }
 $('personal-form').onsubmit=run(async()=>{await api('account/personal',data($('personal-form')));pending.delete('personal-form');status('Profil personnel enregistré.');});
 $('modules-form').onsubmit=run(async()=>{await api('account/modules',{enabled:new FormData($('modules-form')).getAll('enabled')});pending.delete('modules-form');status('Modules enregistrés.');});
 $('logout').onclick=run(async()=>{if(pending.size&&!confirm('Abandonner les modifications et se déconnecter ?'))return;await api('account/logout',{});pending.clear();location.assign('/login');});
 $('invite-form').onsubmit=run(async()=>{const r=await api('account/invite',data($('invite-form')));$('invite-result').hidden=false;$('invite-code').value=r.invitation;pending.delete('invite-form');status('Invitation créée.');});
 $('copy-code').onclick=run(async()=>{await navigator.clipboard.writeText($('invite-code').value);status('Code copié.');});
 $('accept-form').onsubmit=run(async()=>{await api('account/accept',data($('accept-form')));$('accept-form').reset();pending.delete('accept-form');await refresh();status('Équipe rejointe. Vous pouvez ouvrir cet espace.');});
 $('password-form').onsubmit=run(async()=>{await api('account/password',data($('password-form')));pending.clear();location.assign('/login');});
 $('rename-form').onsubmit=run(async()=>{await api('account/rename',data($('rename-form')));pending.delete('rename-form');await refresh();status('Nom enregistré.');});
 run(()=>refresh(true))();
}
