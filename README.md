# EPG Fix 2.0.0 dla OpenATV

Wtyczka do naprawy pustego przewodnika, gdy dekoder pokazuje datę z przyszłości, np. 2033 rok. Powstała na podstawie przypadku Zgemmy H.2H z OpenATV 7.6. Jeśli zegar jest poprawny, skrypt nie zmienia ustawień. Nie pobiera list kanałów ani danych XMLTV.

## Praca automatyczna

Po instalacji i restarcie GUI działa automatyczny monitor bez USB.
Kontrola po 90 s, potem co 30 min. Przy błędzie sieci ponowna próba po 5 min.
Tylko dla daty z przyszłości potwierdzonej przez zapis startowy i dwa serwery NTP.
Przy oglądaniu TV domyślna odpowiedź w oknie 60 s to TAK. NIE lub EXIT
odkłada naprawę do kolejnego cyklu. W zwykłym czuwaniu naprawa może uruchomić
dekoder bez pytania. W głębokim czuwaniu monitor nie pracuje.
Ochrona GUI obejmuje nagrania, timeshift i timery w ciągu 15 min według czasu
dekodera i czasu sieciowego. Tryb ręczny w terminalu wymaga sprawdzenia nagrań
przez użytkownika. Maksymalnie jedna próba automatycznej naprawy na dobę.
Jeśli zegar nadal jest zły po restarcie, dalsze automatyczne restarty są
zablokowane do potwierdzenia prawidłowej godziny. Status w /run/epgfix-status.
Aby wyłączyć monitor, usuń pakiet i zrestartuj GUI.


## Instalacja w terminalu OpenWebif lub SSH

Zaloguj się jako root i wklej jedną linię.

```sh
(f=$(mktemp) && trap 'rm -f "$f"' EXIT && wget -O "$f" https://raw.githubusercontent.com/Baniak88/epgfix/main/install.sh && sh "$f")
```

Instalator sprawdza sumę SHA256 osadzonego IPK i używa opkg. Nie uruchamia ponownie odbiornika. Do obsługi pilotem zrestartuj GUI i wybierz **Wtyczki > EPG Fix 2.0**. Możesz też od razu wykonać kontrolę w terminalu bez restartu GUI.

```sh
python3 /usr/lib/enigma2/python/Plugins/Extensions/EpgClockUSB/epg_fix.py
```

W terminalu przy potwierdzonym błędzie wpisz tak tylko wtedy, gdy można bezpiecznie zrestartować dekoder. Sprawdź nagrania, zaplanowane nagrania i timeshift. Po restarcie sprawdź godzinę i kilka kanałów. W terminalu możesz jeszcze raz wykonać komendę kontrolną.

## Gdy błędny rok blokuje HTTPS

Pobierz [install.sh](https://raw.githubusercontent.com/Baniak88/epgfix/main/install.sh) na komputerze i skopiuj go bez zmian na własny pendrive. Przy montowaniu w /media/usb wpisz poniższą komendę. Jeśli nośnik ma inną ścieżkę, podmień ją.

```sh
sh /media/usb/install.sh
```

Instalacja z pliku działa lokalnie, jeśli zależności są dostępne. Sama kontrola czasu wymaga dostępu do internetu przez UDP 123. Nie wyłączaj weryfikacji certyfikatów.

## Pendrive z automatycznym wykrywaniem

Rozpakuj [EPG-USB-OpenATV.zip](./EPG-USB-OpenATV.zip) do katalogu głównego pendrive’a. Po jednorazowej instalacji wtyczki na każdym odbiorniku i restarcie GUI wystarczy plik EPG-USB.KEY. Wykrycie nośnika uruchamia dodatkową kontrolę ręczną. Automatyczny monitor działa niezależnie od USB. Pełna [instrukcja](usb/Instrukcja.txt) obejmuje też instalację IPK pilotem.

## Zgodność i działanie

- Enigma2 z Pythonem 3, opkg, usługą /etc/init.d/chronyd i plikami /etc/chrony.conf, /var/lib/chrony/drift oraz /etc/fake-hwclock.data. Projekt dla OpenATV 7.x. Brak potwierdzenia na innych obrazach.
- Dwa zgodne odczyty NTP, zegar wyprzedzający o co najmniej dobę i data z przyszłości w zapisanym stanie zegara są warunkami naprawy.
- Kopie pozostają w /etc/epg-clock-usb/backup-*. Podczas naprawy skrypt zatrzymuje Chrony, koryguje plik zegara i czas modyfikacji drift, zabezpiecza zapis podczas zamykania i restartuje odbiornik. Nie usuwa bazy EPG.
- Przetestowano logikę w symulacji. Sam pakiet wymaga jeszcze sprawdzenia na sprzęcie. Nie aktualizuje firmware.

## Usunięcie

```sh
opkg remove enigma2-plugin-extensions-epgclockusb
```

Zrestartuj GUI. Kopie zapasowe pozostaną na dekoderze.

## Test i budowa

Na komputerze z Linuxem wykonaj `python3 -B test.py` i `sh install.sh --check`. Testy symulują operacje systemowe. Aby zbudować własny pakiet, użyj `sh build` z Pythonem 3, GNU tar, ar, dpkg-deb, zip i unzip. Plik usb/epg_fix.py jest źródłem skryptu dołączanego do IPK. Sumy dystrybucyjne zawiera SHA256SUMS.
