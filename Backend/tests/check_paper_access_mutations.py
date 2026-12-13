"""Compiling executable access-control mutations with disposable credentials only."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sqlite3
import pyotp
ROOT=Path(__file__).resolve().parents[2]
SOURCE=ROOT/'Backend/app/security/paper_access.py'
SECRET='JBSWY3DPEHPK3PXPJBSWY3DPEHPK3PXP'
PASSWORD='disposable-fixture-passphrase-123'
MUTATIONS=[
 ('password bypass','if not valid or username != self.username:', 'if False and (not valid or username != self.username):'),
 ('OTP bypass',"elif not self.consume_otp(db, code, now):\n                db.execute('UPDATE challenges","elif False and not self.consume_otp(db, code, now):\n                db.execute('UPDATE challenges"),
 ('OTP counter replay','if n>last and compare_digest','if n>=last and compare_digest'),
 ('session expiry','or now>=row[1] or now>=row[2]','or False'),
 ('fresh entry verification','now >= row[3]+FRESH_TTL','False'),
 ('stored boot context','row[0]!=self.boot','False'),
 ('logout server revocation',"db.execute('DELETE FROM sessions WHERE id=?', (self.token_id(token),))","db.execute('SELECT ?', (self.token_id(token),))"),
 ('password rate limit','return count < limit','return True'),
 ('security clock rollback','if now < last:', 'if False and now < last:'),
]
def check(source,root):
 ns={'__name__':'paper_access_probe','__file__':str(SOURCE)};exec(compile(source,str(SOURCE),'exec'),ns)
 clock=[1800000000];files=ns['provision'](root/'private','fixture-operator',PASSWORD,otp_secret=SECRET)
 store=ns['PaperAccess'](files['database'],files['key_file'],'https://paper.test',clock=lambda:clock[0]);Error=ns['AccessError']
 def refused(label,fn,status=None):
  try:fn()
  except Error as error:
   if status is not None:assert error.status==status,label
   return
  raise AssertionError(label)
 try:
  refused('wrong password',lambda:store.login('fixture-operator','wrong-fixture-passphrase'))
  challenge=store.login('fixture-operator',PASSWORD)
  code=pyotp.TOTP(SECRET).at(clock[0]);wrong='000000' if code!='000000' else '000001'
  refused('wrong authenticator',lambda:store.complete(challenge,wrong))
  token=store.complete(challenge,code)
  refused('replayed authenticator',lambda:store.reauthenticate(token,code))
  store.authorize(token,recent=True)
  clock[0]+=120;refused('stale freshness',lambda:store.authorize(token,recent=True))
  store.authorize(token) # keep session active without fresh arming
  clock[0]+=900;refused('expired idle session',lambda:store.authorize(token))
  clock[0]+=30;challenge=store.login('fixture-operator',PASSWORD);token=store.complete(challenge,pyotp.TOTP(SECRET).at(clock[0]))
  with sqlite3.connect(files['database']) as db:db.execute('UPDATE sessions SET boot=? WHERE id=?',('old-boot',store.token_id(token)))
  refused('wrong stored boot',lambda:store.authorize(token))
  with sqlite3.connect(files['database']) as db:db.execute('UPDATE sessions SET boot=? WHERE id=?',(store.boot,store.token_id(token)))
  store.logout(token);refused('revoked server session',lambda:store.authorize(token))
  for _ in range(9):
   try:store.login('fixture-operator','wrong-fixture-passphrase')
   except Error:pass
  try:store.login('fixture-operator',PASSWORD)
  except Error as error:assert error.status==429,'rate limit status'
  else:raise AssertionError('password rate limit')
  clock[0]-=1;refused('backward security clock',lambda:store.login('fixture-operator',PASSWORD),503)
 finally:store.close()
def main():
 source=SOURCE.read_text()
 with TemporaryDirectory(prefix='paper-access-mutations-') as folder:
  root=Path(folder);(root/'baseline').mkdir();check(source,root/'baseline')
  for i,(label,old,new) in enumerate(MUTATIONS):
   if source.count(old)!=1:raise AssertionError(label+' anchor')
   path=root/str(i);path.mkdir()
   try:check(source.replace(old,new,1),path)
   except AssertionError:print('ACCESS mutation detected:',label)
   else:raise AssertionError(label+' survived')
 print(f'ACCESS mutations {len(MUTATIONS)}/{len(MUTATIONS)} detected; no real credentials or broker capability')
if __name__=='__main__':main()
