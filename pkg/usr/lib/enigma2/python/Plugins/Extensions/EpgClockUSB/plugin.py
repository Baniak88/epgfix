import os, subprocess, json, time, select
from enigma import eTimer
from Plugins.Plugin import PluginDescriptor
from Screens.MessageBox import MessageBox

worker=os.path.join(os.path.dirname(__file__),'epg_fix.py')
timer=None
session=None
proc=None
seen=set()
waiting=False
def media():
    found=set()
    with open('/proc/mounts') as f:
        for line in f:
            dev,path=line.split()[:2]
            if not dev.startswith('/dev/') or not path.startswith(('/media/','/mnt/')): continue
            path=path.replace('\\040',' ')
            mark=os.path.join(path,'EPG-USB.KEY')
            if os.path.isfile(mark) and not os.path.islink(mark) and os.path.getsize(mark)<=40:
                with open(mark,'rb') as k:
                    if k.read(41).strip()==b'EPG-CLOCK-USB-1': found.add(path)
    return found
due=0
action=''
def log(msg):
    try:
        with open('/run/epgfix-status','w') as f:
            f.write(time.strftime('%Y-%m-%d %H:%M:%S')+' '+msg+'\n')
    except OSError: pass
    print('[EPG Fix]',msg)

def standby():
    import Screens.Standby
    return bool(Screens.Standby.inStandby)

def unsafe(reference=None):
    try:
        nav=session.nav
        rt=nav.RecordTimer
        if nav.getRecordings() or rt.isRecording():
            return 'Trwa nagrywanie lub odbiór strumienia.'
        clocks=[time.time()]
        if reference is not None: clocks.append(reference)
        for event in rt.timer_list:
            if getattr(event,'disabled',False): continue
            if any(event.begin<=now+900 and event.end>=now-60 for now in clocks):
                return 'Nagranie lub timer w ciągu 15 minut.'
        svc=nav.getCurrentService()
        if svc is not None:
            ts=svc.timeshift()
            if ts is not None:
                enabled=getattr(ts,'isTimeshiftEnabled',None)
                if enabled is None:
                    from Screens.InfoBar import InfoBar
                    enabled=InfoBar.instance.timeshiftEnabled
            if ts is not None and (ts.isTimeshiftActive() or enabled()):
                return 'Aktywny timeshift.'
        elif not standby():
            return 'Nie można sprawdzić timeshiftu.'
    except Exception as e:
        return 'Nie udało się sprawdzić nagrań: '+str(e)
    return ''

def show(msg):
    log(msg)
    if not standby():
        session.open(MessageBox,'EPG Fix 2.0\n'+msg,type=MessageBox.TYPE_INFO,timeout=18)

def launch(mode):
    global proc,started,action
    if proc is not None: return
    action=mode
    started=time.monotonic()
    proc=subprocess.Popen(['/usr/bin/python3',worker,mode],stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,start_new_session=True)

def answer(value):
    global waiting,due
    waiting=False
    if not value:
        due=time.monotonic()+1800
        log('Anulowano. Bez zmian.')
        return
    reason=unsafe()
    if reason: return show(reason)
    launch('automatic' if action=='monitor' else 'manual')

def finish(kind,msg):
    global waiting,due
    if kind!='ask':
        if action in ('monitor','automatic'):
            log(msg)
            if kind=='error' and action=='monitor': due=time.monotonic()+300
        else: show(msg)
        return
    reason=unsafe()
    if reason:
        if action=='monitor': log(reason)
        else: show(reason)
        return
    automatic=action=='monitor'
    if automatic and standby():
        answer(True)
        return
    if not getattr(session,'in_exec',True):
        log('Odłożono. GUI zajęte.')
        return
    notice=('Za 60 s nastąpi naprawa i restart. Wybierz NIE lub EXIT, aby anulować.'
            if automatic else 'Naprawić zegar i zrestartować dekoder?')
    waiting=True
    session.openWithCallback(answer,MessageBox,'EPG Fix 2.0\n'+msg+'\n'+notice,
        type=MessageBox.TYPE_YESNO,default=automatic,timeout=60)

def poll():
    global proc,seen,waiting,due
    try:
        now=time.monotonic()
        if proc is not None:
            if proc.poll() is None:
                if action in ('automatic','manual'):
                    if select.select([proc.stdout],[],[],0)[0]:
                        line=proc.stdout.readline()
                        if line.startswith(b'READY '):
                            reason=unsafe(int(line.split()[1]))
                            if reason: log(reason)
                            proc.stdin.write(b'NO\n' if reason else b'OK\n')
                            proc.stdin.flush()
                        elif line:
                            # The final result can arrive just before process exit.
                            proc.final_line=line
                elif now-started>45: proc.kill()
                return
            finished=proc
            proc=None
            data=getattr(finished,'final_line',b'')+finished.communicate()[0]
            if not data: return log('Brak odpowiedzi skryptu. Sprawdź sieć i Python 3.')
            finish(*json.loads(data.decode()))
            return
        if waiting: return
        try: devices=media()
        except OSError: devices=seen
        new=devices-seen
        seen=devices
        if now>=due:
            due=now+1800
            launch('monitor')
        elif new and not standby() and getattr(session,'in_exec',True):
            launch('check')
    except Exception as e:
        waiting=False
        log(str(e))

def auto(reason,**kw):
    global session,timer,due
    if reason==0 and kw.get('session') is not None:
        session=kw['session']
        if timer is not None: timer.stop()
        timer=eTimer()
        timer.callback.append(poll)
        due=time.monotonic()+90
        timer.start(2000,False)
    elif reason and timer is not None:
        timer.stop()

def main(session,**kw):
    globals()['session']=session
    if timer is None: auto(0,session=session)
    if proc is not None or waiting: return show('Kontrola w toku.')
    launch('check')

def Plugins(**kw):
    return [PluginDescriptor(where=PluginDescriptor.WHERE_SESSIONSTART,fnc=auto,needsRestart=True),
            PluginDescriptor(name='EPG Fix 2.0',description='Automatyczna kontrola zegara co 30 minut',where=PluginDescriptor.WHERE_PLUGINMENU,fnc=main)]
