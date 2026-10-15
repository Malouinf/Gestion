<?php
declare(strict_types=1);
ini_set('display_errors','0');umask(0077);
header('Content-Type: application/json; charset=utf-8');header('Cache-Control: no-store');header('Referrer-Policy: no-referrer');header('X-Content-Type-Options: nosniff');header("Content-Security-Policy: default-src 'none'; frame-ancestors 'none'");
function respond(int $status,array $value): never {http_response_code($status);echo json_encode($value,JSON_UNESCAPED_UNICODE|JSON_THROW_ON_ERROR);exit;}
function text_length(string $s): int {return preg_match_all('/./us',$s);}
function validate_data($data): array {
 $keys=['name','trade_name','activity','contact','contact_role','email','phone','website','address','postcode','city','country','siren','siret','vat_number'];
 if(!is_array($data)||array_diff(array_keys($data),$keys))throw new RuntimeException('Champs non autorisés.');
 $out=[];foreach($keys as $k){$v=$data[$k]??'';if(!is_string($v)||text_length($v)>($k==='address'?1000:300)||preg_match('/[\x00-\x08\x0B\x0C\x0E-\x1F]/',$v))throw new RuntimeException('Champ invalide ou trop long.');$out[$k]=trim($v);}
 if($out['name']===''||text_length($out['name'])>200||str_contains($out['name'],"\n")||!filter_var($out['email'],FILTER_VALIDATE_EMAIL))throw new RuntimeException('Nom et email valides requis.');
 if($out['website']!==''&&(!filter_var($out['website'],FILTER_VALIDATE_URL)||!in_array(strtolower((string)parse_url($out['website'],PHP_URL_SCHEME)),['http','https'],true)))throw new RuntimeException('Adresse de site invalide.');
 $out['country']=strtoupper($out['country']?:'FR');if(!preg_match('/^[A-Z]{2}$/',$out['country']))throw new RuntimeException('Code pays invalide.');
 foreach(['siren'=>9,'siret'=>14] as $k=>$n){$out[$k]=preg_replace('/\s/','',$out[$k]);if($out[$k]!==''&&!preg_match('/^[0-9]{'.$n.'}$/',$out[$k]))throw new RuntimeException('Identifiant invalide.');}
 if($out['siren']!==''&&$out['siret']!==''&&!str_starts_with($out['siret'],$out['siren']))throw new RuntimeException('SIREN et SIRET incohérents.');return $out;
}
try {
 if(PHP_VERSION_ID<80100)throw new RuntimeException();
 $private=realpath(__DIR__.'/../../devma-client-private');$root=realpath($_SERVER['DOCUMENT_ROOT']??dirname(__DIR__));
 if(!$private||!$root||$private===$root||str_starts_with($private,$root.DIRECTORY_SEPARATOR)||!is_writable($private)||!is_file($private.'/config.php'))throw new RuntimeException();
 $cfg=require $private.'/config.php';if(!is_array($cfg)||strlen($cfg['admin_key']??'')<40||empty($cfg['controller'])||empty($cfg['privacy']))throw new RuntimeException();
 if(($_SERVER['HTTPS']??'')!=='on'&&($_SERVER['HTTPS']??'')!=='1')throw new RuntimeException();
 if($_SERVER['REQUEST_METHOD']!=='POST')respond(405,['ok'=>false,'error'=>'Requête POST requise.']);
 if((int)($_SERVER['CONTENT_LENGTH']??0)>20000||!str_starts_with($_SERVER['CONTENT_TYPE']??'','application/json'))respond(400,['ok'=>false,'error'=>'Requête invalide.']);
 $x=json_decode(file_get_contents('php://input',false,null,0,20001),true,30,JSON_THROW_ON_ERROR);if(!is_array($x))throw new RuntimeException();
 $action=$x['action']??'';$admin=in_array($action,['health','create','revoke','submissions','ack'],true);
 if($admin){$auth=$_SERVER['HTTP_AUTHORIZATION']??'';if(!hash_equals('Bearer '.$cfg['admin_key'],$auth))respond(403,['ok'=>false,'error'=>'Accès refusé.']);}
 elseif(!in_array($action,['check','submit'],true)||($_SERVER['HTTP_ORIGIN']??'')!==$cfg['origin'])respond(403,['ok'=>false,'error'=>'Accès refusé.']);
 $lock=fopen($private.'/intake.lock','c');if(!$lock||!flock($lock,LOCK_EX))throw new RuntimeException();
 $path=$private.'/intake-store.json';$state=is_file($path)?json_decode(file_get_contents($path),true,30,JSON_THROW_ON_ERROR):['invites'=>[],'submissions'=>[],'rates'=>[]];$now=time();
 if(!is_array($state)||!isset($state['invites'],$state['submissions'],$state['rates']))throw new RuntimeException();
 foreach($state['rates'] as $k=>$r)if($r['started']<$now-900)unset($state['rates'][$k]);
 foreach($state['submissions'] as $k=>$r)if($r['created']<$now-30*86400)unset($state['submissions'][$k]);
 foreach($state['invites'] as $k=>$r)if($r['expires']<$now-30*86400)unset($state['invites'][$k]);
 $status=200;$answer=['schema'=>'devma-client-intake/v1','ok'=>true];
 if($admin){
  if($action==='create'){
   $i=$x['invitation']??null;
   if(!is_array($i)||!preg_match('/^[A-Za-z0-9_-]{32}$/',$i['id']??'')||!preg_match('/^[a-f0-9]{32}$/',$i['salt']??'')||!preg_match('/^[a-f0-9]{64}$/',$i['code_hash']??'')||!is_int($i['expires']??null)||$i['expires']<=$now||$i['expires']>$now+8*86400||!is_string($i['client_ref']??null)||strlen($i['client_ref'])>100)throw new RuntimeException();
   if(count($state['invites'])>=2000)throw new RuntimeException();
   if(isset($state['invites'][$i['id']]))throw new RuntimeException();
   $state['invites'][$i['id']]=['salt'=>$i['salt'],'code_hash'=>$i['code_hash'],'expires'=>$i['expires'],'client_ref'=>$i['client_ref'],'state'=>'active','attempts'=>0,'locked_until'=>0];
  }elseif($action==='revoke'){if(isset($state['invites'][$x['id']??'']))$state['invites'][$x['id']]['state']='revoked';}
  elseif($action==='submissions'){$answer['submissions']=array_slice(array_values($state['submissions']),0,100);}
  elseif($action==='ack'){unset($state['submissions'][$x['id']??'']);}
 }else{
  $token=$x['id']??'';$code=$x['code']??'';$bucket=hash_hmac('sha256',$_SERVER['REMOTE_ADDR']??'unknown',$cfg['admin_key']);$rate=$state['rates'][$bucket]??['started'=>$now,'attempts'=>0];
  if($rate['attempts']>=30){$status=429;$answer=['ok'=>false,'error'=>'Trop d’essais. Réessayez dans quinze minutes.'];}
  else {
   $rate['attempts']++;$state['rates'][$bucket]=$rate;$i=is_string($token)?($state['invites'][$token]??null):null;
   if(!is_string($token)||!is_string($code)||strlen($code)>40||!$i||$i['state']!=='active'||$i['expires']<=$now||$i['locked_until']>$now){$status=400;$answer=['ok'=>false,'error'=>'Invitation indisponible, expirée, déjà utilisée ou temporairement bloquée.'];}
   elseif(!hash_equals($i['code_hash'],hash('sha256',$i['salt'].strtoupper(preg_replace('/[\s-]/','',$code))))){$n=$i['attempts']+1;$state['invites'][$token]['attempts']=$n>=5?0:$n;$state['invites'][$token]['locked_until']=$n>=5?$now+900:0;$status=400;$answer=['ok'=>false,'error'=>'Code incorrect. Après cinq erreurs, patienter quinze minutes.'];}
   elseif($action==='check'){$answer['privacy']=$cfg['privacy'];}
   else {
    try {$data=validate_data($x['data']??null);if(count($state['submissions'])>=500)throw new RuntimeException('Le portail est temporairement complet. Contactez Devma.');$id=bin2hex(random_bytes(16));$state['submissions'][$id]=['id'=>$id,'invite'=>$token,'created'=>$now,'data'=>$data];$state['invites'][$token]['state']='used';}
    catch(Throwable $e){$status=400;$answer=['ok'=>false,'error'=>'Informations invalides ou portail indisponible. Vérifiez les champs ou contactez Devma.'];}
   }
  }
 }
 $serialized=json_encode($state,JSON_UNESCAPED_UNICODE|JSON_THROW_ON_ERROR);if(strlen($serialized)>12000000)throw new RuntimeException();$tmp=$path.'.tmp.'.bin2hex(random_bytes(8));if(file_put_contents($tmp,$serialized,LOCK_EX)!==strlen($serialized))throw new RuntimeException();chmod($tmp,0600);if(!rename($tmp,$path))throw new RuntimeException();flock($lock,LOCK_UN);fclose($lock);respond($status,$answer);
}catch(Throwable $e){respond(503,['ok'=>false,'error'=>'Formulaire indisponible. Contactez Devma.']);}
