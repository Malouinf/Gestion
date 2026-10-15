"""WSGI entry point sharing the local gateway's routing and authorization rules."""
import io
import os
from email.message import Message
from http import HTTPStatus
from types import SimpleNamespace
from urllib.parse import urlsplit
from core import ROOT
from saas import SaaSHandler
from saas_auth import Accounts

class WSGIHandler(SaaSHandler):
    def send_response(self,code,message=None):
        self.status_code=code
    def send_header(self,key,value):
        self.response_headers.append((key,str(value)))
    def end_headers(self):
        if getattr(self,'cookie',None):self.send_header('Set-Cookie',self.cookie)
        if self.gateway.origin.startswith('https:'):self.send_header('Strict-Transport-Security','max-age=31536000')

class Application:
    def __init__(self,root,origin,registration=False):
        parsed=urlsplit(origin)
        if parsed.scheme not in ('http','https') or not parsed.netloc or parsed.path or parsed.query or parsed.fragment or parsed.username:
            raise ValueError('Origine invalide : URL sans chemin requise.')
        if parsed.scheme=='http' and parsed.hostname not in ('127.0.0.1','localhost'):
            raise ValueError('HTTPS obligatoire hors développement local.')
        self.gateway=SimpleNamespace(origin=origin,accounts=Accounts(root),registration=registration,server_port=parsed.port or (443 if parsed.scheme=='https' else 80))

    def __call__(self,environ,start_response):
        handler=WSGIHandler.__new__(WSGIHandler)
        handler.server=self.gateway
        handler.headers=Message()
        for key,value in environ.items():
            if key.startswith('HTTP_'):handler.headers[key[5:].replace('_','-')]=value
        for key in ('CONTENT_TYPE','CONTENT_LENGTH'):
            if environ.get(key):handler.headers[key.replace('_','-')]=environ[key]
        handler.path=environ.get('PATH_INFO','/')+('?' + environ['QUERY_STRING'] if environ.get('QUERY_STRING') else '')
        handler.client_address=(environ.get('REMOTE_ADDR','unknown'),0)
        handler.rfile=environ['wsgi.input'];handler.wfile=io.BytesIO();handler.response_headers=[];handler.status_code=500
        try:
            method=environ.get('REQUEST_METHOD','GET')
            if method=='GET':handler.do_GET()
            elif method=='POST':handler.do_POST()
            else:handler.output(405,{'error':'Méthode non autorisée.'})
        except Exception:
            handler.response_headers=[];handler.wfile=io.BytesIO();handler.output(500,{'error':'Opération interrompue. Réessayez ultérieurement.'})
        start_response(f'{handler.status_code} {HTTPStatus(handler.status_code).phrase}',handler.response_headers)
        return [handler.wfile.getvalue()]

def create_application():
    return Application(os.environ.get('SAAS_DATA',str(ROOT/'data'/'saas')),os.environ.get('SAAS_ORIGIN','http://127.0.0.1:8767'),os.environ.get('SAAS_REGISTRATION')=='open')

if __name__=='__main__':
    from waitress import serve
    options=dict(host=os.environ.get('SAAS_HOST','127.0.0.1'),port=int(os.environ.get('PORT','8767')),threads=8,connection_limit=100,max_request_body_size=2000000,max_request_header_size=16384,channel_timeout=30,expose_tracebacks=False)
    proxy=os.environ.get('SAAS_TRUSTED_PROXY')
    if proxy:
        if proxy=='*':raise ValueError('Indiquez une adresse exacte de proxy de confiance.')
        options.update(trusted_proxy=proxy,trusted_proxy_count=1,trusted_proxy_headers={'x-forwarded-for','x-forwarded-proto'})
    serve(create_application(),**options)
