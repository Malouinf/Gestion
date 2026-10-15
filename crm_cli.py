#!/usr/bin/env python3
"""Shared local bridge for Codex: read/update drafts and qualify; cannot send mail."""
import argparse,json
from pathlib import Path
from core import Store
p=argparse.ArgumentParser();p.add_argument('--db',type=Path);sub=p.add_subparsers(dest='cmd',required=True)
sub.add_parser('status');sub.add_parser('requests');sub.add_parser('list')
f=sub.add_parser('show');f.add_argument('id',type=int)
f=sub.add_parser('draft');f.add_argument('id',type=int);f.add_argument('kind',choices=['initial','relance1','relance2']);f.add_argument('file',type=Path)
f=sub.add_parser('update');f.add_argument('id',type=int);f.add_argument('file',type=Path)
f=sub.add_parser('review-handoff');f.add_argument('file',type=Path)
f=sub.add_parser('complete-request');f.add_argument('id',type=int)
a=p.parse_args();s=Store(a.db)
if a.cmd=='status':
 snap=s.snapshot();result={k:v for k,v in snap.items() if k in ['settings','requests','batches']}
elif a.cmd=='list':result=s.rows()
elif a.cmd=='requests':
 with s.db() as c:result=[dict(r) for r in c.execute("SELECT * FROM requests WHERE state='À traiter'")]
elif a.cmd=='show':result=dict(prospect=s.get(a.id),drafts=s.drafts(a.id),history=s.history(a.id))
elif a.cmd=='draft':
 x=json.loads(a.file.read_text());s.write_draft(a.id,a.kind,x['subject'],x['body']);result={'ok':True}
elif a.cmd=='update':result=s.save_prospect(a.id,json.loads(a.file.read_text()))
elif a.cmd=='review-handoff':result=s.review_handoff(json.loads(a.file.read_text()))
else:
 with s.db() as c:c.execute("UPDATE requests SET state='Traité' WHERE id=?",(a.id,))
 result={'ok':True}
print(json.dumps(result,ensure_ascii=False,indent=2))
