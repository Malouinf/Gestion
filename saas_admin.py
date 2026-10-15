"""Offline administration. Run on the server; never pass passwords on the command line."""
import argparse
import getpass
import os
import secrets
from pathlib import Path
from core import ROOT, Problem
from saas_auth import Accounts, password_hash, validate_password

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data',type=Path,default=Path(os.environ.get('SAAS_DATA',ROOT/'data'/'saas')))
    sub=p.add_subparsers(dest='action',required=True)
    create=sub.add_parser('create-owner');create.add_argument('email');create.add_argument('company')
    reset=sub.add_parser('reset-password');reset.add_argument('email')
    args=p.parse_args()
    try:
        password=getpass.getpass('Mot de passe (12 caractères minimum) : ')
        if password!=getpass.getpass('Confirmer : '):raise Problem('Les mots de passe diffèrent.')
        validate_password(password);accounts=Accounts(args.data)
        if args.action=='create-owner':
            token=accounts.register(args.email,password,args.company)
            with accounts.db() as c:c.execute('DELETE FROM sessions WHERE digest=?',(accounts.digest(token),))
            print('Compte propriétaire créé. Connectez-vous depuis le navigateur.')
        else:
            with accounts.db() as c:
                user=c.execute('SELECT id FROM users WHERE email=?',(args.email.strip().lower(),)).fetchone()
                if not user:raise Problem('Compte introuvable.')
                salt=secrets.token_hex(16)
                c.execute('UPDATE users SET salt=?,password=? WHERE id=?',(salt,password_hash(password,salt),user['id']))
                c.execute('DELETE FROM sessions WHERE user=?',(user['id'],))
            print('Mot de passe remplacé, toutes les sessions du compte révoquées.')
    except Problem as e:p.exit(1,str(e)+'\n')
