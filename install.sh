#!/bin/sh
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
ITxhcmNoPgpkZWJpYW4tYmluYXJ5LyAgMCAgICAgICAgICAgMCAgICAgMCAgICAgNjQ0ICAgICA0
ICAgICAgICAgYAoyLjAKY29udHJvbC50YXIuZ3ovIDAgICAgICAgICAgIDAgICAgIDAgICAgIDY0
NCAgICAgMjkwICAgICAgIGAKH4sIAAAAAAAAA+3QzU7DMAwH8J77FH4AOtp1A2m38SFOiEqD3UPm
tVFLUjmpxt6erKAdOMCFaUL6/6TIkWM7USaX2tkgrktOJ4+uZrMxRt9jXs6LpJiXRVFO59dlzMdd
USaUn/BNR4MPSogScS78VPfb+T9VKd2qmhfE1tRvapr13VAbm/F7YOuNsz7jvtad0+3gX9M1yyG5
oGKST/J0KboxgXUYJI5QXZc+KmNDXCwLuq8e6PbQSS+rm3QVy8bWr5vSO+7ZbvwxcUH9PjTOlpl2
wvHYazH9Z0/lOuObwxwa30LCvTJCWyf0FMcsn9e0M6Eh3Yiz+w0pu6GtajlrdmNDeu6PBgAAAAAA
AAAAAAAAAAAAAAAA+GMfQNqfrQAoAABkYXRhLnRhci5nei8gICAgMCAgICAgICAgICAgMCAgICAg
MCAgICAgNjQ0ICAgICAzODk5ICAgICAgYAofiwgAAAAAAAAD7Vpbc9vIlfYzf0V7sg4ACwLvkswI
4/KFdlSeoVSWPM6srGU1gSYJE2gguIgiK09TSeU3pPIz9m1r39b+X3tOd4MASFpOXLXZ3QrOg0h2
n76d63e6ZTWzJG763qTJuDcLaKcZrdJ5yJsXfjbzeNIc3qWMJ16IX6PZCz90Fu8unzcf/B3UAjru
98Un0Pan+N7ud9vtbqd/3O89aHXax0edB6T/9yzyrZQlKY0JeRCHYXof39f6/5+S9Y36Z9FsPPXu
rGj19TVQwUe93hf03+70oU/p/6jV7YD+u8f99gPS+p8//j+9/n/1UBjAxONgALdEKr/b+O6774YX
rwlo2iTnEePPrn4ix9adRc65vyIxi6gXE0ocNAcyBQF6nKRzRqZZmsXMguENL4jCOCVhYpJkBX9S
L2DwFQawFD7TOHPgM2VBNPV87JlnqefDZzaJ4tBhCYxxqM+4S2MTljTJxyTkJpk6PPUb0zgMiEtT
htMStVb+u9F49ezN0NaaLHWaU7pgh/Ol2KoFHFRrvHx79uoKum+pNH1nHod81XRjb5pqjcvh25/O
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

''')
if hashlib.sha256(package).hexdigest() != '98955f9c1316c594a6ce5184558947a427b782e226379213fdde5573a858307e':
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
    f=Path(tmp)/'enigma2-plugin-extensions-epgclockusb_1.0.0_all.ipk'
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
