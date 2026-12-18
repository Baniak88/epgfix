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

from pathlib import Path
import importlib.util
from types import SimpleNamespace
assert w.confirm(' tak ') and w.confirm('TAK') and not w.confirm('nie')
with tempfile.TemporaryDirectory() as d:
 w.STATE=d
 w.PENDING=d+'/pending'
 marker=Path(w.PENDING)
 with patch.object(w.time,'time',return_value=t+200000000),patch.object(w,'check',return_value=(True,'wrong')),patch.object(w,'repair') as fix:
    marker.write_text('older-boot')
    assert w.evaluate('automatic',t)[0]=='blocked'
    assert marker.exists()
    with patch.object(w.time,'time',return_value=t):
        assert w.evaluate('monitor',t)[0]=='info' and not marker.exists()
    Path(d,'last-auto').write_text(str(t-60))
    assert w.evaluate('automatic',t)[0]=='blocked'
    fix.assert_not_called()
    assert w.evaluate('monitor',t+86400)[0]=='ask'
    w.evaluate('automatic',t+86400)
    fix.assert_called_once_with(t+86400,w.permit)
print('automatic restart lock, cooldown, recovery and CLI OK')

for mod in ['enigma','Plugins.Plugin','Screens.MessageBox','Screens','Screens.Standby']:
 sys.modules[mod]=MagicMock()
sys.modules['Screens'].Standby.inStandby=None
spec=importlib.util.spec_from_file_location('plugin',next(Path('pkg').rglob('plugin.py')))
p=importlib.util.module_from_spec(spec);spec.loader.exec_module(p)
s=MagicMock()
nav=s.nav
nav.getRecordings.return_value=[]
nav.RecordTimer.isRecording.return_value=False
nav.RecordTimer.timer_list=[]
ts=nav.getCurrentService().timeshift()
ts.isTimeshiftEnabled.return_value=ts.isTimeshiftActive.return_value=False
p.log=MagicMock()
with patch.object(p,'media',return_value=set()),patch.object(p,'launch') as launch,patch.object(p.time,'monotonic',return_value=0) as mono:
 p.auto(0,session=s);p.poll();launch.assert_not_called()
 mono.return_value=90;p.poll();launch.assert_called_once_with('monitor')
 mono.return_value=1889;p.poll();assert launch.call_count==1
 mono.return_value=1890;p.poll();assert launch.call_count==2
 assert not p.unsafe()
 nav.getRecordings.return_value=[1]; assert p.unsafe()
 nav.getRecordings.return_value=[]
 ts.isTimeshiftEnabled.return_value=True;assert p.unsafe()
 ts.isTimeshiftEnabled.return_value=False
 nav.RecordTimer.timer_list=[SimpleNamespace(begin=t+100,end=t+1800)]
 assert p.unsafe(t)
 nav.RecordTimer.timer_list=[]
 p.action='monitor'
 p.finish('ask','test');assert p.waiting
 p.answer(False);assert not p.waiting and launch.call_count==2
 sys.modules['Screens'].Standby.inStandby=True
 p.finish('ask','test');launch.assert_called_with('automatic')
print('boot, 30 min schedule, recording, timer, timeshift, cancel, standby OK')
with tempfile.TemporaryDirectory() as d:
 child=Path(d)/'child.py'
 child.write_text("""import sys
for i in range(3):
 print('READY 1797630000',flush=True)
 assert input()=='OK'
print('["info","OK"]')
""")
 p.worker=str(child)
 p.launch('automatic')
 for _ in range(200):
    p.poll()
    if p.proc is None: break
    time.sleep(.02)
 assert p.proc is None
 p.log.assert_called_with('OK')
print('real subprocess safety handshake OK')
