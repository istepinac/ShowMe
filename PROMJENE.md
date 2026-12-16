# Promjene na grani `restructure`

Ovaj dokument opisuje **sve** što je promijenjeno u odnosu na `main`
(commit `82c4cc4`, "Ignore generated files and editor config"), **zašto**,
i **kako se vraća** ako odlučite da nešto ne želite.

Najviše prostora dobio je JS, jer je to Ivanov dio. Za svaku promjenu postoji
prijedlog *zadržati / maknuti*, ali odluka je vaša.

---

## Sažetak u 30 sekundi

| # | Što | Datoteke | Može li pokvariti postojeće? |
|---|---|---|---|
| 1 | Novi modularni Python backend, **u novoj mapi** | `Python2/` | Ne. Stari `Python/` nije diran. |
| 2 | Video koji ide u poziv dolazi iz Pythona (s titlovima), a ne ravno iz kamere | `js/room_rtc.js` | Da, ovo mijenja ponašanje. Vidi [J1](#j1). |
| 3 | JS se sam ponovno spaja na Python ako veza pukne ili Python kasni | `js/room_rtc.js` | Ne |
| 4 | Vlastiti prikaz nije zrcaljen kad radi Python | `js/room_rtc.js` | Malo, vidi [J3](#j3) |
| 5 | Nova opcija "Sign language translate (new backend)" | `strtmeet.html` | Ne. Zadana opcija je ista kao prije. |
| 6 | Electron smije pokrenuti `Python2/main.py`, sam nalazi venv, gasi Python pri izlazu | `renderer.js` | Ne |
| 7 | Popravak buga: nakon promjene skripte Python se više nije mogao zaustaviti | `renderer.js` | Ne |
| 8 | MediaPipe zaključan na 0.10.21 | `Python2/requirements.txt` | Ne |
| 9 | `.gitignore` + README | `.gitignore`, `README.md` | Ne |
| 10 | Python paket preimenovan iz `showme` u `backend` (jasnija podjela frontend/backend, nema sudara s venv mapom `ShowMe/` na macOS-u) | `Python2/backend/` | Ne |

**Što NIJE mijenjano:** cijela mapa `Python/`, Ivanov `.env` sustav (samo se
koristi i u `Python2/`), `meet.html`, CSS, slike, modeli i podaci.

---

## Commitovi (redom)

Svaki commit je zasebna cjelina, pa se svaki može vratiti zasebno (`git revert <hash>`).

| Commit | Sadržaj |
|---|---|
| `Python2: new modular backend ...` | cijela mapa `Python2/` |
| `renderer.js: allow main.py ...` | samo `renderer.js` |
| `JS: send Python's processed video ...` | `js/room_rtc.js`, `strtmeet.html` |
| `Python2: pin mediapipe 0.10.21 ...` | `Python2/requirements.txt`, `Python2/backend/sign/features.py` |
| `Docs: PROMJENE.md, README, .gitignore` | ovaj dokument, README, `.gitignore` |
| `Python2: rename package showme -> backend` | `Python2/backend/`, `Python2/main.py`, ovaj dokument |

---

## Kako isprobati

1. Napraviti `.env` kao u README-u (Ivanov sustav, ništa novo).
2. Instalirati pakete u venv: `pip install -r Python2/requirements.txt`
   (bitno je `mediapipe==0.10.21`, vidi [P2](#p2)).
3. **Prvo bez modela**, da se provjeri kamera → Python → JS:
   `python Python2/main.py --translator dummy`. U logu se mora vidjeti
   `Camera 0 opened at ...` i `Sending video on ws://localhost:9300`.
4. `npm start`, pa odabrati **"Sign language translate (new backend)"**.
   Titl "hello this is a test" raste svakih 1.5 s.
5. Zatim pravi model: u `Python2/backend/config.py` ostaviti `TRANSLATOR = "lstm"`
   (zadano) i opet odabrati new backend.

---

# JavaScript i Electron (detaljno)

## `js/room_rtc.js`

Ovo je najveća JS promjena. Prije je datoteka bila 216 redaka, sad je 282.
Promjene su u četiri dijela.

### <a id="j1"></a>J1. Video u poziv šalje se iz Pythona, a ne iz kamere ⚠️ mijenja ponašanje

**Kako je bilo (`main`):**
```js
localTracks = await AgoraRTC.createMicrophoneAndCameraTracks(...);   // obična kamera
...
videoTrack.addEventListener('frameupdate', function() {
    localTracks[1].replaceTrack(videoTrack);
});
```
Python šalje obrađene slike (s titlovima) na canvas, a za **svaki** frame
kod šalje vlastiti događaj `frameupdate`, na koji se kamera u pozivu zamijeni
canvasom (`replaceTrack`). Agora 4.20.1 tu metodu ima, pa to načelno može
raditi, ali ima tri slabosti:
- `replaceTrack` se poziva **30 puta u sekundi**, iako je dovoljan jednom.
- Python počne slati slike prije nego što je `joinStream` napravio
  `localTracks`. Za te prve frameove `localTracks[1]` ne postoji, pa svaki
  frame baci grešku (`Cannot read properties of undefined`).
- Agora i Python **istovremeno otvaraju istu kameru**. Na macOS-u to obično
  prolazi, a na Windowsu je kamera često ekskluzivna, pa jedan od njih ne dobije sliku.

**Kako je sad:**
```js
if (usesProcessingVideo) {
    const microphoneTrack = await AgoraRTC.createMicrophoneAudioTrack();
    const customVideoTrack = AgoraRTC.createCustomVideoTrack({ mediaStreamTrack: videoTrack });
    localTracks = [microphoneTrack, customVideoTrack];
} else {
    localTracks = await AgoraRTC.createMicrophoneAndCameraTracks(...);   // kao prije
}
```
Kad je odabrana neka Python skripta, u poziv se od početka šalje canvas
(Pythonov video s titlovima) kao Agorin *custom video track*. To je službeni
Agorin način za slanje vlastitog videa. Blok `frameupdate`/`replaceTrack` je
obrisan, a Agora više ne otvara kameru, jer je drži samo Python.

**Zašto:** sugovornik pouzdano vidi titlove od prvog trenutka, bez 30 zamjena
u sekundi i bez sudara oko kamere.

**Na što paziti:**
- Dok Python ne pošalje prvu sliku, sugovornik vidi crni ekran. S novim
  backendom to je oko sekundu (model se učitava u pozadini, a video kreće
  odmah); sa starim skriptama traje dok se ne učita TensorFlow. Prije je
  sugovornik odmah vidio kameru.
- Gumb za kameru (`toggleCamera`) sad utišava canvas track. Sugovornik ne vidi
  sliku, ali **Python i dalje drži kameru** (lampica ostaje upaljena).
- Canvas je 1180×640, a kamera 16:9 (1280×720), pa se slika malo razvuče.
  To je bilo i prije; nije dirano.

**Prijedlog:** zadržati. **Kako vratiti:** `git revert` JS commita, ili u
`joinStream` ostaviti samo `else` granu i vratiti blok `frameupdate`.

### <a id="j2"></a>J2. Automatsko ponovno spajanje na Python

**Kako je bilo:** `new WebSocket(...)` jednom, odmah pri učitavanju stranice.
Ako Python još nije spreman (a nije, jer TensorFlowu treba nekoliko sekundi),
veza padne i **više se nikad ne pokuša spojiti**. Ostaje crni canvas dok se stranica ne osvježi.

**Kako je sad:** funkcija `connectProcessingSocket()` se spaja, a ako se veza
zatvori, `scheduleReconnect()` pokuša ponovno za 1 s, pa 2, 4, 8 i dalje svakih 8 s.
Kad se spoji, kašnjenje se vraća na 1 s. Pri zatvaranju stranice
(`beforeunload`) veza se uredno zatvara i ponovno spajanje se gasi.

Spaja se **samo ako je odabrana Python skripta** (`usesProcessingVideo`).

**Prijedlog:** zadržati. Bez toga J1 ne radi pouzdano.

### <a id="j3"></a>J3. Vlastiti prikaz nije zrcaljen kad radi Python

**Kako je bilo:** vlastiti video uvijek ima `style="transform: scaleX(-1);"`,
zrcaljen kao selfie.

**Kako je sad:**
```js
const selfViewStyle = usesProcessingVideo ? '' : 'transform: scaleX(-1);';
```
- **Obična kamera:** zrcaljeno kao prije.
- **Python video:** nije zrcaljeno, jer Python u sliku crta **tekst titla**.
  Zrcaljen prikaz bi pokazao titl **naopako** (zrcalno pisano).

Novi backend namjerno **ne zrcali** sliku (`MIRROR_OUTPUT = False`), pa svi
(i ti i sugovornik) vide pravu orijentaciju i čitljiv titl. Stara skripta
`Python/SignLanguageTranslate.py` također ne zrcali, pa je s njom isto.

**Na što paziti:** pokreti ruku u vlastitom prozoru izgledaju "obrnuto"
(lijeva ruka je na desnoj strani), za razliku od selfie kamere.
Ako vam to smeta, rješenje je da **JS crta titl** (Python ionako šalje polje
`caption`), pa se slika može zrcaliti bez obrtanja teksta. To bi bila sljedeća promjena.

**Prijedlog:** zadržati dok titl crta Python.

### <a id="j4"></a>J4. Portovi i popis skripti na jednom mjestu

**Kako je bilo:**
```js
if (localStorage.getItem("selectedAction") == "SignLanguageTranslate.py") port = 9300;
else port = 9840;
```

**Kako je sad:**
```js
const websocketPorts = {
    "main.py": 9300,                       // novi backend (Python2/)
    "SignLanguageTranslate.py": 9300,      // stara skripta (Python/)
    "SpeechToTextTranscribsion.py": 9840,  // stara skripta (Python/)
};
const usesProcessingVideo = <odabrana skripta je u popisu>;
```
Ime i port speech-to-texta su **Ivanovi** (`Transcribsion`, 9840). Lokalno je
kod Mihaela datoteka bila preimenovana u `Transcription` s portom 9000, ali to
**nije preneseno**, da se ne dira `Python/`.

**Prijedlog:** zadržati. Nova skripta dodaje se jednim retkom.

---

## `strtmeet.html`

Dodan je jedan redak u **oba** padajuća izbornika (Create i Join):
```html
<option value="main.py">Sign language translate (new backend)</option>
```
Zadana opcija (prva) je i dalje stara `SignLanguageTranslate.py`, pa se za
postojeće korisnike ništa ne mijenja dok sami ne odaberu new backend.

`js/strtmeet.js` nije diran. Već šalje `value` odabrane opcije Electronu i sprema ga u `localStorage`.

**Prijedlog:** zadržati dok se novi backend testira. Kad se pokaže dobrim,
staru opciju maknuti, a `main.py` staviti kao jedinu za znakovni jezik.

---

## `renderer.js` (Electron)

Ivanov `.env` sustav je **zadržan u potpunosti**. Promjene:

### R1. Popis dopuštenih skripti zna i za `Python2/`
**Prije:** `allowedScripts = new Set([...])`, a sve skripte iz `Python/`.
**Sad:** objekt `PYTHON_SCRIPTS` (ime → putanja). Sigurnosna provjera
(nepoznata skripta se odbija) ostaje ista.
```js
'main.py': path.join('Python2', 'main.py'),
```
**Bez ovoga** Electron odbija pokrenuti `main.py` ("Unknown Python script requested").

### R2. Koji Python se koristi
**Prije:** `PYTHON_EXECUTABLE` iz `.env`, inače `python3` (ili `python` na Windowsu).
**Sad:** redom
1. `PYTHON_EXECUTABLE` iz `.env` (isto kao prije, i dalje ima prednost),
2. virtualno okruženje u mapi `ShowMe/` (`ShowMe/bin/python3` ili `ShowMe\Scripts\python.exe`) ako postoji,
3. `python3` / `python`.

**Zašto:** kod Mihaela su paketi u venvu `ShowMe/`. Bez ovoga Electron bez
`.env` pokrene sistemski Python koji nema TensorFlow.
**Prijedlog:** zadržati. Bezopasno je ako `ShowMe/` ne postoji.

### R3. `PYTHONUNBUFFERED=1`
Python inače ispisuje poruke u većim komadima kad nije u terminalu, pa se u
Electronu vide sa zakašnjenjem. Ovo ih šalje odmah.

### R4. Python se gasi kad se aplikacija zatvori
Novi `app.on('before-quit', ...)` ubija Python proces. **Prije** je Python
mogao ostati raditi u pozadini, držati kameru i port 9300, pa sljedeće
pokretanje nije radilo ("address already in use").

### R5. Popravak buga pri promjeni skripte 🐞
**Prije:** kad pokreneš drugu skriptu, stari proces se ubije (`kill()`), ali se
zatvori tek nekoliko milisekundi **kasnije**. Njegov `close` handler tada
postavi `pythonProcess = null`, a u toj varijabli je već **novi** proces.
Posljedica: gumb za zaustavljanje kaže "No Python process running", a novi
Python radi dalje i drži kameru.
**Sad:** svaki proces čisti referencu samo ako je ona još njegova
(`if (pythonProcess === child)`).

### R6. Sitnice
`require('fs')` je jednom na vrhu umjesto dvaput unutar funkcije, a neiskorišteni `exec` je maknut.

**Nije preneseno iz Mihaelove lokalne verzije:** postavljanje `MPLCONFIGDIR`
i `XDG_CACHE_HOME` na mape u projektu. To je bilo za matplotlib cache, a nije
potrebno dok se aplikacija pokreće iz razvojne mape.

---

# Python

## `Python/`: nije diran
Sve stare skripte rade točno kao na `main`.

## `Python2/`: novi backend
Detaljan opis svake komponente je u razgovoru s Mihaelom. Ukratko:

| Datoteka | Uloga |
|---|---|
| `main.py` | Pokreće sve i uredno gasi (na SIGTERM od Electrona) |
| `backend/config.py` | Sve postavke; **putanju modela čita iz istog `.env`** (`SHOWME_MODEL_PATH`) |
| `backend/camera.py` | Jedini dio koji otvara kameru; u svojoj dretvi drži najnoviju sliku |
| `backend/translator.py` | Utor za model (`Translator`), `DummyTranslator` za test, dretva koja vrti model |
| `backend/sign/features.py` | MediaPipe Holistic, 1662 broja po frameu (isto kao trening) |
| `backend/sign/sentence.py` | Slaže stabilnu rečenicu; **popravljena greška** u provjeri stabilnosti |
| `backend/sign/lstm.py` | Model `ideja3.h5` kao `Translator`; bez koda za trening |
| `backend/overlay.py` | Crta titl, skaliran po rezoluciji kamere |
| `backend/server.py` | WebSocket na 9300, **isti format poruke** kao stare skripte (`{"image": ...}`) + polje `caption` |

Glavna razlika u odnosu na staro: kamera, model i slanje rade **istovremeno**.
Spori model više ne usporava video.

### <a id="p1"></a>P1. Logovi idu na stdout
`renderer.js` sve sa stderr prikazuje kao "Error: ...", pa novi backend
normalne poruke piše na stdout. Prave greške i dalje idu na stderr.

### <a id="p2"></a>P2. MediaPipe mora biti 0.10.21 ⚠️ vrijedi i za stari kod
Od verzije **0.10.30** (prosinac 2025.) `pip install mediapipe` više **nema
`mp.solutions`** (Holistic), na kojem se temelje i stari i novi kod.
Svježa instalacija bi dala grešku `module 'mediapipe' has no attribute 'solutions'`.
`Python2/requirements.txt` zato zaključava `mediapipe==0.10.21`, zadnju verziju
koja to ima (radi s Pythonom 3.9–3.12). Ako netko na drugom računalu
postavlja projekt za **stari** `Python/`, treba isto.

---

# Što od Mihaelove lokalne verzije NIJE preneseno (namjerno)

Mihaelova lokalna mapa ShowMe2 imala je popravke koji nikad nisu bili na
GitHubu. Ovo je preneseno: J1, J2, R2 i R4. Ovo nije, jer bi trebalo dirati `Python/`:

| Lokalni popravak | Zašto nije prenesen |
|---|---|
| `SignLanguageTranslate.py` radi bez OpenAI ključa | Dira `Python/`. Na `main` se skripta **sruši bez ključa**, iako `grammar()` nigdje nije pozvan. **Predlažemo** da Ivan to ukloni ili ključ učini neobaveznim. |
| Stara skripta preskače prazne frameove (`ret == False`) | Dira `Python/` |
| Stara skripta zrcali izlaz | Dira `Python/`, a i protivno je J3 |
| `SignLanguageTranslateMulti.py` | Gotovo kopija `SignLanguageTranslate.py`; nepotrebna |
| `SpeechToTextTranscription.py` (preimenovano, port 9000) | Zadržano Ivanovo ime i port 9840 |

---

# Poznata ograničenja i otvorena pitanja

1. **Ništa nije testirano na pravoj kameri, s pravim modelom, u Electronu ni u
   pravom Agora pozivu.** Testirano je: Python2 s test videom i dummy
   prevoditeljem (oko 24–29 fps, titl, gašenje, čitanje `.env`) i JS logika u
   Node.js-u s lažnim Electronom, Agorom i preglednikom (portovi, koji se
   track šalje, zrcaljenje, pokretanje i zaustavljanje skripti, R5). Vidi korake u "Kako isprobati".
2. OpenCV ne zna nacrtati č, ć, đ, š, ž. Za hrvatske riječi titl treba crtati JS (polje `caption` već postoji).
3. Agora `APP_ID` je u kodu i poziv ide bez tokena. To je bilo i prije; nije dirano.
4. `nodeIntegration: true` / `contextIsolation: false` u Electronu: bilo je i prije; nije dirano.
5. Ako model obrađuje manje od ~30 slika/s, prozor od 30 frameova pokriva više
   od sekunde, pa prepoznavanje može biti lošije. Novi backend svakih 10 s
   ispisuje brzinu (`Translator speed: X frames/s`).
