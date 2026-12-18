import sys,os,tempfile,time,shutil,struct
sys.path.insert(0,'usb')
import epg_fix as w
from unittest.mock import patch,MagicMock
with tempfile.TemporaryDirectory() as d:
 for s in ['FAKE','DRIFT','CONF','SERVICE','STATE','PENDING']: setattr(w,s,d+'/'+s)
 w.PENDING=w.STATE+'/pending'
 open(w.CONF,'w').write('driftfile /var/lib/chrony/drift\n')
 open(w.SERVICE,'w').close(); os.chmod(w.SERVICE,0o755)
 def setup():
    open(w.FAKE,'w').write('2026-12-18 21:31:00\n')
    open(w.DRIFT,'w').write('1.0 2.0')
    os.utime(w.DRIFT,(1996194241,1996194241))
 setup()
 t=1797630000
 with patch.object(w.time,'time',return_value=t): assert not w.check(t)[0]
 with patch.object(w.time,'time',return_value=1996194241):
    assert w.check(t)[0]
    os.utime(w.DRIFT,(t,t)); assert not w.check(t)[0]
    open(w.FAKE,'w').write('2033-03-26 09:00:53\n'); assert w.check(t)[0]
 with patch.object(w,'query',side_effect=[t,t+80,t+2]): assert w.reference()==t+2
 with patch.object(w,'query',side_effect=[t,t+80,t+130]):
    try: w.reference(); assert False
    except RuntimeError: pass
 for fail in [True,False]:
    setup(); calls=[]
    def mock(*cmd):
        calls.append(cmd)
        if fail and cmd[0]=='mount': raise RuntimeError('simulated')
    with patch.object(w,'run',mock),patch.object(w,'running',side_effect=[True,False,False]),patch.object(w.os.path,'samefile',side_effect=lambda a,b:b==w.FAKE and a.endswith('/clock')),patch.object(w.os,'geteuid',return_value=0),patch.object(w.time,'sleep'),patch.object(w.os,'sync'),patch.object(w.tempfile,'mkdtemp',side_effect=(lambda orig:lambda prefix,dir:orig(prefix=prefix,dir=d))(tempfile.mkdtemp)):
        try: w.repair(t)
        except RuntimeError as e: assert fail and str(e)=='simulated'
        if fail: assert int(os.stat(w.DRIFT).st_mtime)==1996194241 and calls[-1][-1]=='start' and not os.path.exists(w.PENDING)
        else: assert int(os.stat(w.DRIFT).st_mtime)==t and calls[-1]==('reboot',) and open(w.FAKE).read().strip()==w.stamp(t) and os.path.isfile(w.PENDING)
 print('clock checks, consensus, simulated rollback and repair OK')
