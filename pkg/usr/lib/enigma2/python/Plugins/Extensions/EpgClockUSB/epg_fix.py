#!/usr/bin/env python3
"""EPG USB, OpenATV 7.x. Only repair a clock far in the future."""
import os, sys, time, socket, struct, tempfile, shutil, subprocess, calendar, re, json, fcntl
from datetime import datetime, timezone
import select
from pathlib import Path
VERSION="2.0.0"

FAKE='/etc/fake-hwclock.data'
DRIFT='/var/lib/chrony/drift'
SERVICE='/etc/init.d/chronyd'
CONF='/etc/chrony.conf'
STATE='/etc/epg-clock-usb'
PENDING=STATE+'/pending'
def stamp(t):
    return datetime.fromtimestamp(t, timezone.utc).strftime('%Y-%m-%d %H:%M:%S')
def query(host):
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as s:
        s.settimeout(3)
        s.connect((host,123))
        nonce=os.urandom(8)
        s.send(b'\x23'+bytes(39)+nonce)
        d=s.recv(512)
        if len(d)<48 or d[0]&7!=4 or d[0]>>6==3 or d[24:32]!=nonce or not 1<=d[1]<=15:
            raise ValueError('NTP')
        sec,frac=struct.unpack('!II',d[40:48])
        t=(sec-2208988800) % (2**32)+frac/4294967296.
        if not 1767225600<t<2145916800: raise ValueError('NTP range')
        return t
def reference():
    readings=[]
    for host in ('time.cloudflare.com','time.google.com','pool.ntp.org'):
        try: t=query(host)
        except (OSError,ValueError): continue
        now=time.monotonic()
        if any(abs(t-v-(now-m))<4 for v,m in readings): return t
        readings.append((t,now))
    raise RuntimeError('Brak dwóch zgodnych odpowiedzi NTP. Sprawdź internet i UDP 123.')
def check(t):
    delta=time.time()-t
    if abs(delta)<120: return False,'Zegar prawidłowy. Sprawdź EPG na kilku kanałach.'
    if delta<86400: return False,'Inny błąd czasu. Ten skrypt koryguje tylko zegar wyprzedzający o ponad dobę.'
    for f in (FAKE,DRIFT,CONF):
        if not os.path.isfile(f) or os.path.islink(f) or os.path.getsize(f)>65536:
            raise RuntimeError('Nieobsługiwany plik '+f)
    if not os.access(SERVICE,os.X_OK) or not re.search(r'(?m)^\s*driftfile\s+/var/lib/chrony/drift\s*(?:#.*)?$',open(CONF).read()):
        raise RuntimeError('Inna konfiguracja Chrony.')
    saved=calendar.timegm(time.strptime(open(FAKE).read().strip(),'%Y-%m-%d %H:%M:%S'))
    if max(saved,os.stat(DRIFT).st_mtime)<t+86400:
        return False,'Pliki startowe nie potwierdzają daty z przyszłości. Bez zmian.'
    return True,'Dekoder (UTC) '+stamp(time.time())+'\nInternet (UTC) '+stamp(t)
def run(*cmd):
    subprocess.run(cmd,timeout=15,check=True,stdout=subprocess.DEVNULL)
def running():
    v=subprocess.run(['pidof','chronyd'],stdout=subprocess.DEVNULL).returncode
    if v not in (0,1): raise RuntimeError('pidof')
    return v==0
def writefile(path,value):
    with tempfile.NamedTemporaryFile(dir=os.path.dirname(path),delete=False) as f:
        f.write(value.encode('ascii')); f.flush(); os.fsync(f.fileno())
    os.chmod(f.name,os.stat(path).st_mode & 0o777 if os.path.exists(path) else 0o600)
    os.replace(f.name,path)
def repair(t, approve=None):
    if os.geteuid()!=0: raise RuntimeError('Wymagany root.')
    if not running(): raise RuntimeError('Chrony nie działa.')
    os.makedirs(STATE,mode=0o700,exist_ok=True)
    if os.path.islink(STATE) or os.path.exists(PENDING) or os.path.ismount(FAKE):
        raise RuntimeError('Naprawa już oczekuje lub plik jest zamontowany.')
    if approve: approve(t)
    b=tempfile.mkdtemp(prefix='backup-',dir=STATE)
    shutil.copy2(FAKE,b+'/fake-hwclock.data')
    shutil.copy2(DRIFT,b+'/drift')
    mounted=changed=False
    try:
        if approve: writefile(STATE+'/last-auto',str(int(t)))
        run(SERVICE,'stop')
        time.sleep(2)
        if running(): raise RuntimeError('Nie udało się zatrzymać Chrony.')
        if approve: approve(t)
        changed=True
        writefile(FAKE,stamp(t)+'\n')
        os.utime(FAKE,(t,t)); os.utime(DRIFT,(t,t))
        tmp=tempfile.mkdtemp(prefix='epgclock-',dir='/tmp')+'/clock'
        shutil.copy2(FAKE,tmp)
        run('mount','-o','bind',tmp,FAKE)
        mounted=True
        if not os.path.samefile(tmp,FAKE): raise RuntimeError('Błąd montowania')
        writefile(PENDING,open('/proc/sys/kernel/random/boot_id').read().strip())
        os.sync()
        if approve: approve(t)
        run('reboot')
    except Exception:
        try:
            if mounted: run('umount',FAKE)
            if changed:
                shutil.copy2(b+'/fake-hwclock.data',FAKE); shutil.copy2(b+'/drift',DRIFT)
            if os.path.exists(PENDING): os.unlink(PENDING)
        finally:
            if not running(): run(SERVICE,'start')
        raise
def permit(t):
    # Ask the live Enigma2 session before each disruptive stage.
    print('READY '+str(int(t)),flush=True)
    if not select.select([sys.stdin],[],[],16)[0] or sys.stdin.readline().strip()!='OK':
        raise RuntimeError('Brak zgody GUI lub aktywne nagrywanie. Odłożono naprawę.')

def evaluate(mode,t):
    pending=Path(PENDING)
    last=Path(STATE,'last-auto')
    automatic=mode in ('monitor','automatic')
    if pending.exists():
        same=pending.read_text().strip()==Path('/proc/sys/kernel/random/boot_id').read_text().strip()
        if same:
            return 'blocked','Trwa oczekiwanie na restart. Nie powtarzam próby.'
        if abs(time.time()-t)<120:
            pending.unlink()
            return 'info','Po restarcie zegar jest prawidłowy. Sprawdź EPG.'
        if automatic:
            return 'blocked','Zegar nadal błędny. Automatyczne restarty zablokowane do poprawy czasu.'
    ok,msg=check(t)
    if not ok: return 'info',msg
    if automatic and last.exists() and t-float(last.read_text())<86400:
        return 'blocked','Blokada drugiej automatycznej naprawy w ciągu 24 godzin.'
    if mode in ('monitor','check'):
        if pending.exists(): msg+='\nOstatnia naprawa nie pomogła.'
        return 'ask',msg
    if mode not in ('apply','automatic','manual'): raise ValueError('Nieznany tryb')
    if pending.exists() and not automatic: pending.unlink()
    repair(t, permit if mode in ('automatic','manual') else None)
    return 'info','Wysłano polecenie restartu.'

def work(mode):
    with open('/run/epgclock-usb.lock','a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        return evaluate(mode,reference())

def confirm(reply):
    return reply.strip().upper()=='TAK'

if __name__=='__main__':
    try:
        if len(sys.argv)==2 and sys.argv[1] in ('check','monitor','automatic','manual','verify'):
            mode='check' if sys.argv[1]=='verify' else sys.argv[1]
            print(json.dumps(work(mode)))
        elif len(sys.argv)==1:
            mode,msg=work('check')
            print(msg)
            if mode=='ask':
                if confirm(input('Sprawdź nagrania, timery i timeshift. Wpisz TAK, aby naprawić i zrestartować: ')):
                    print(work('apply')[1])
                else: print('Anulowano. Bez zmian.')
        else: sys.exit('Uruchom bez parametrów.')
    except Exception as e:
        print(json.dumps(['error','Przerwano: '+str(e)]) if len(sys.argv)==2 else str(e))
        sys.exit(1)
