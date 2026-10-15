export function customFields(container,definitions,values={},role='owner',records=[]){
 container.replaceChildren();
 for(const f of definitions){if(f.visible===false||!f.read_roles.includes(role))continue;const label=document.createElement('label');label.textContent=f.label+(f.required?' *':'');let input;
  if(f.type==='textarea'||f.type==='address'){input=document.createElement('textarea');input.rows=3;}
  else if(['select','multiselect','relation'].includes(f.type)){input=document.createElement('select');if(f.type==='multiselect'){input.multiple=true;input.size=Math.min(4,f.options.length);}else input.append(new Option('Choisir…',''));for(const v of f.type==='relation'?records.map(r=>({value:r.id,label:r.data.title})):f.options.map(v=>({value:v,label:v})))input.append(new Option(v.label,v.value));}
  else{input=document.createElement('input');input.type=({checkbox:'checkbox',number:'number',amount:'number',duration:'number',date:'date',time:'time',phone:'tel',email:'email',url:'url'})[f.type]||'text';if(input.type==='number'){input.step=f.type==='amount'?'0.01':'0.0001';if(f.min!==undefined)input.min=f.min;if(f.max!==undefined)input.max=f.max;}}
  input.dataset.field=f.id;input.required=f.required;input.disabled=!f.write_roles.includes(role);const value=values[f.id]??f.default??'';
  if(f.type==='checkbox'){input.checked=value===true;label.className='module-option';}
  else if(f.type==='multiselect')for(const o of input.options)o.selected=(value||[]).includes(o.value);
  else input.value=value;
  label.append(input);if(f.help){const help=document.createElement('small');help.textContent=f.help;label.append(help);}container.append(label);
 }
}
export function readCustom(container){const result={};for(const input of container.querySelectorAll('[data-field]')){if(input.disabled)continue;result[input.dataset.field]=input.type==='checkbox'?input.checked:input.multiple?[...input.selectedOptions].map(o=>o.value):input.value;}return result;}
