<?php
/* Private, CLI-only retention job. No mail sending, no database credentials. */
declare(strict_types=1);
if(PHP_SAPI!=='cli'){http_response_code(403);exit;}
umask(0077);
$lock=fopen(__DIR__.'/intake.lock','c');
if(!$lock||!flock($lock,LOCK_EX)){fwrite(STDERR,"Purge indisponible.\n");exit(1);}
try {
 $path=__DIR__.'/intake-store.json';
 if(!is_file($path)){flock($lock,LOCK_UN);fclose($lock);exit(0);}
 $s=json_decode(file_get_contents($path),true,30,JSON_THROW_ON_ERROR);$now=time();
 if(!is_array($s)||!isset($s['rates'],$s['submissions'],$s['invites']))throw new RuntimeException();
 foreach($s['rates'] as $k=>$r)if($r['started']<$now-900)unset($s['rates'][$k]);
 foreach($s['submissions'] as $k=>$r)if($r['created']<$now-30*86400)unset($s['submissions'][$k]);
 foreach($s['invites'] as $k=>$r)if($r['expires']<$now-30*86400)unset($s['invites'][$k]);
 $s['purged_at']=$now;$body=json_encode($s,JSON_UNESCAPED_UNICODE|JSON_THROW_ON_ERROR);$tmp=$path.'.tmp.'.bin2hex(random_bytes(8));
 if(file_put_contents($tmp,$body,LOCK_EX)!==strlen($body)||!rename($tmp,$path))throw new RuntimeException();
 flock($lock,LOCK_UN);fclose($lock);echo "Purge terminée.\n";
}catch(Throwable $e){fwrite(STDERR,"Purge interrompue : vérifier le dossier privé.\n");exit(1);}
