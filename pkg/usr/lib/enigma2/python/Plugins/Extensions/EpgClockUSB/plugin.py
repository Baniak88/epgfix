import os, subprocess, json, time
from enigma import eTimer
from Plugins.Plugin import PluginDescriptor
from Screens.MessageBox import MessageBox

worker=os.path.join(os.path.dirname(__file__),'epg_fix.py')
pending='/etc/epg-clock-usb/pending'
timer=None
session=None
proc=None
seen=set()
verify=True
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
def show(msg):
    session.open(MessageBox,'EPG USB\n'+msg,type=MessageBox.TYPE_INFO,timeout=18)
def launch(mode):
    global proc,started,action
    if proc is not None: return
    action=mode
    started=time.monotonic()
    proc=subprocess.Popen(['/usr/bin/python3',worker,mode],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,start_new_session=True)
def answer(value):
    global waiting
    waiting=False
    if not value: return
    try:
        if session.nav.getRecordings() or session.nav.RecordTimer.isRecording():
            return show('Trwa nagrywanie. Przerwano.')
        launch('apply')
    except Exception as e: show(str(e))
def poll():
    global proc,seen,verify,waiting
    try:
        if proc is not None:
            if proc.poll() is None:
                if action!='apply' and time.monotonic()-started>45: proc.kill()
                return
            data=proc.communicate()[0]
            proc=None
            mode,msg=json.loads(data.decode())
            if mode=='ask':
                waiting=True
                session.openWithCallback(answer,MessageBox,'EPG USB\n'+msg+'\nNaprawić czas i zrestartować dekoder?\nWybierz NIE przy nagrywaniu, timeshifcie lub zaplanowanym nagraniu.',type=MessageBox.TYPE_YESNO,default=False,timeout=60)
            else: show(msg)
            return
        if waiting or not getattr(session,'in_exec',True): return
        import Screens.Standby
        if Screens.Standby.inStandby: return
        now=media()
        new=now-seen
        seen=now
        if verify and os.path.exists(pending):
            verify=False
            launch('verify')
        elif new: launch('check')
    except Exception as e:
        waiting=False
        print('[EPG USB]',e)
def auto(reason,**kw):
    global session,timer
    if reason==0 and kw.get('session') is not None:
        session=kw['session']
        timer=eTimer()
        timer.callback.append(poll)
        timer.start(5000,False)
def main(session,**kw):
    globals()['session']=session
    if timer is None: auto(0,session=session)
    if proc is not None or waiting: return show('Kontrola w toku.')
    launch('verify' if os.path.exists(pending) else 'check')
def Plugins(**kw):
    return [PluginDescriptor(where=PluginDescriptor.WHERE_SESSIONSTART,fnc=auto,needsRestart=True),
            PluginDescriptor(name='EPG USB',description='Sprawdź zegar i napraw datę z przyszłości',where=PluginDescriptor.WHERE_PLUGINMENU,fnc=main)]
