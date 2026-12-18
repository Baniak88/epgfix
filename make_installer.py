from pathlib import Path
import base64, hashlib
ipk, = Path('usb').glob('*.ipk')
data = ipk.read_bytes()
script = """#!/bin/sh
# EPG USB 1.0.0, OpenATV. Zawiera IPK, instalacja dziala tez offline.
set -eu
case "${1:-}" in
    --check) mode=check ;;
    '') mode=install ;;
    *) echo "Uzycie: sh install.sh [--check]"; exit 2 ;;
esac
command -v python3 >/dev/null || { echo "Brak Python 3"; exit 1; }
python3 - "$mode" <<'PYTHON'
import base64,hashlib,os,sys,subprocess,shutil,tempfile
from pathlib import Path
package=base64.b64decode(b'''
@DATA@
''')
if hashlib.sha256(package).hexdigest() != '@HASH@':
    sys.exit('Blad SHA256 pakietu. Przerwano.')
print('EPG USB 1.0.0 | SHA256 IPK OK',flush=True)
if sys.argv[1]=='check':
    sys.exit(0)
if os.geteuid()!=0:
    sys.exit('Zaloguj sie jako root.')
if not shutil.which('opkg') or not Path('/usr/lib/enigma2/python/Plugins/Extensions').is_dir():
    sys.exit('Wymagana Enigma2 z opkg.')
if not all(Path(p).is_file() for p in ['/etc/init.d/chronyd','/etc/chrony.conf','/etc/fake-hwclock.data','/var/lib/chrony/drift']):
    sys.exit('Nie wykryto wymaganych plikow Chrony i fake-hwclock. Przerwano.')
with tempfile.TemporaryDirectory(prefix='epgusb-',dir='/tmp') as tmp:
    f=Path(tmp)/'@NAME@'
    f.write_bytes(package)
    result=subprocess.call(['opkg','install',str(f)])
    if result:
        sys.exit('Blad opkg. Sprawdz komunikaty powyzej.')
dest=Path('/usr/lib/enigma2/python/Plugins/Extensions/EpgClockUSB')
if not all((dest/p).is_file() for p in ['plugin.py','epg_fix.py']):
    sys.exit('Nie potwierdzono instalacji plikow wtyczki.')
print('Zainstalowano EPG USB. Uruchom ponownie GUI i wybierz Wtyczki > EPG USB.')
print('Kontrola bez restartu GUI: python3 '+str(dest/'epg_fix.py'))
PYTHON
"""
Path('install.sh').write_text(script.replace('@DATA@',base64.encodebytes(data).decode()).replace('@HASH@',hashlib.sha256(data).hexdigest()).replace('@NAME@',ipk.name))
