# Tegevuslogi

Projektitööde lühike kronoloogiline arvestus. Iga uue arenduskorraga lisatakse siia uus kuupäevastatud sissekanne. Isiklikke treeninguandmeid, API võtmeid ega tokeneid siia ei kirjutata.

## 2026-11-17 — Tegevuslogi kasutusele võtmine

- **Seotud Issue:** töölogi korra käivitamine; seotud GitHubi Issue lisatakse, kui see on loodud.
- **Eesmärk:** hakata koguma projekti arendustegevusi hilisemaks päeviku või blogipostituse koostamiseks.
- **Muudatused:** lisatud `logi.md` ning projekti `AGENTS.md`, mis suunab edaspidiseid arenduskordi logi täiendama.
- **Kontroll:** `git diff --check` läbis; rakenduse teste ei käivitatud, sest muudatus puudutab juhiseid ja dokumentatsiooni.
- **Tulemus:** töölogi vorming ja edaspidine logimise juhis on loodud. Järgmised sisulised arendustööd lisatakse samasse faili.

## 2026-11-17 — FIT-failide taustal laadimine

- **Seotud Issue:** [#5 — Paranda programmi aeglane käivitus suure FIT-kaustaga](https://github.com/margushanni/Jooksuanaluusija/issues/5).
- **Eesmärk:** lahendada olukord, kus programm paistis suure kohaliku FIT-failide hulga korral käivitamisel hangunud.
- **Muudatused:** kohalike FIT-failide dekodeerimine liigub taustalõime; aken kuvatakse enne laadimise lõppu ning edenemisriba ja olekuteade näitavad laadimise käiku ja tulemust.
- **Kontroll:** `git diff --check` läbis. Rakendust ega teste ei käivitatud.
- **Tulemus:** käivitus ei pea enam ootama kõigi kohalike FIT-failide järjestikust dekodeerimist enne kasutajaliidese kuvamist. Vajab kasutaja arvutis käivitamise kinnitust.

## 2026-11-17 — Kalendriga kuupäevavahemik

- **Seotud Issue:** [#1 — Lisa kuupäevavahemik ja perioodide kiirvalikud](https://github.com/margushanni/Jooksuanaluusija/issues/1).
- **Eesmärk:** asendada analüüsiaasta valik vabalt valitava algus- ja lõppkuupäevaga.
- **Muudatused:** lisatud kalendrivaatega kuupäevavalikud, kuupäevade käsitsi sisestus ning kõigi kuupäevade kuvamise nupp. Valitud vahemik filtreerib jooksude tabelit ja kokkuvõtet; 2025 API import seab vahemikuks 2025. aasta. Tühja vahemiku korral kuvatakse teade. Uuendatud käivitusjuhendit ja README projekti kirjeldust.
- **Kontroll:** `git diff --check` läbis. Rakendust ega teste ei käivitatud.
- **Tulemus:** kasutaja saab valida analüüsi kuupäevavahemiku kalendrist. Rakenduses visuaalne kontroll tegemata.

## 2026-11-17 — API impordi kuupäevavahemiku valik

- **Seotud Issue:** [#1 — Lisa kuupäevavahemik ja perioodide kiirvalikud](https://github.com/margushanni/Jooksuanaluusija/issues/1).
- **Eesmärk:** lubada Garmin Connect Personal API-st jooksude importimisel valida ise päringu algus- ja lõppkuupäev.
- **Muudatused:** API impordi nupp avab kuupäevavahemiku akna kahe kalendrivaatega; kuupäevi saab ka käsitsi sisestada. Päring kasutab valitud kuupäevi ja pärast importi seatakse analüüsivahemik samale perioodile. Vaikimisi kasutatakse analüüsivahemikku või 2025. aastat, kui see puudub. Uuendatud kasutusjuhendid.
- **Kontroll:** `git diff --check` läbis. Rakendust ega teste ei käivitatud.
- **Tulemus:** API import ei ole enam piiratud 2025. aastaga; kasutaja saab valida imporditava ajavahemiku. Visuaalne kontroll tegemata.

## 2026-11-17 — Aktiivlõikude tempovahemiku valik

- **Seotud Issue:** [#2 — Lisa jooksu tüübi ja tempovahemiku filtrid](https://github.com/margushanni/Jooksuanaluusija/issues/2).
- **Eesmärk:** lubada valida aktiivlõikude tempovahemik, mille põhjal tabeli lõigunäitajad ja RPE kokkuvõte arvutatakse.
- **Muudatused:** lisatud kiireima ja aeglaseima tempo piirid kujul `M:SS` min/km. Vaikimisi on aeglaseim piir 5:30/km; **Kõik aktiivlõigud** eemaldab piirid. Valik rakendub lõikude arvule, kaalutud töötempole ja kokkuvõtte tempoklassidele. Uuendatud kasutusjuhendid.
- **Kontroll:** `git diff --check` läbis. Rakendust ega teste ei käivitatud.
- **Tulemus:** analüüsi saab piiritleda sobiva aktiivlõikude tempovahemikuga. Visuaalne kontroll tegemata.

## 2026-11-17 — Kõigi jooksude ja aktiivlõikudega jooksude filter

- **Seotud Issue:** [#2 — Lisa jooksu tüübi ja tempovahemiku filtrid](https://github.com/margushanni/Jooksuanaluusija/issues/2).
- **Eesmärk:** lisada valik kõigi jooksude ja ainult FIT-is aktiivlõike sisaldavate jooksude analüüsimiseks.
- **Muudatused:** lisatud jooksufiltri valik; aktiivlõikudeta jooksud eemaldatakse tabelist ja kokkuvõttest ainult vastava filtri valimisel. Aktiivlõikude tempovahemik rakendub mõlema jooksufiltri korral. Uuendatud juhendid ja valmisoleku kirjeldus.
- **Kontroll:** `git diff --check` läbis. Rakendust ega teste ei käivitatud.
- **Tulemus:** kasutaja saab jooksude hulka piirata aktiivlõikudega treeningutele, jättes tempovahemiku filtri alles. Visuaalne kontroll tegemata.

## 2026-11-17 — Tempovahemiku arvestamine jooksurežiimi järgi

- **Seotud Issue:** [#2 — Lisa jooksu tüübi ja tempovahemiku filtrid](https://github.com/margushanni/Jooksuanaluusija/issues/2).
- **Eesmärk:** kohandada tempovahemiku filtrit valitud analüüsirežiimile ning peita jooksud, mis filtrile ei vasta.
- **Muudatused:** režiimis **Kõik jooksud** filtreerimine ja RPE-tempokokkuvõte kasutavad kogu jooksu keskmist tempot. Režiimis **Ainult aktiivlõikudega** kasutatakse valitud tempovahemikku jäävaid aktiivlõike. Filtrile mittevastavad jooksud jäetakse tabelist ja kokkuvõttest välja; tabeli veerud kohanduvad režiimile. Täpsustatud kasutusjuhendit.
- **Kontroll:** `git diff --check` läbis. Rakendust ega teste ei käivitatud.
- **Tulemus:** tempovahemik käitub valitud režiimi järgi ning mittevastavaid jookse ei kuvata. Visuaalne kontroll tegemata.

## 2026-11-17 — Tempovahemiku sildi täpsustamine

- **Seotud Issue:** [#2 — Lisa jooksu tüübi ja tempovahemiku filtrid](https://github.com/margushanni/Jooksuanaluusija/issues/2).
- **Eesmärk:** teha tempovahemiku sisestusvälja pealkiri lühemaks ja selgemaks.
- **Muudatused:** silt on nüüd **Analüüsitav tempovahemik (min/km, m:ss)**.
- **Kontroll:** `git diff --check` läbis.
- **Tulemus:** kasutajaliides näitab selgemalt tempoühikut ja sisestusvormingut.

## 2026-11-17 — Kalendris kuu ja aasta kiirvalik

- **Seotud Issue:** [#1 — Lisa kuupäevavahemik ja perioodide kiirvalikud](https://github.com/margushanni/Jooksuanaluusija/issues/1).
- **Eesmärk:** muuta kuupäeva valimine mugavamaks pikkade ajavahemike korral.
- **Muudatused:** kalendrisse lisatud kuu ja aasta rippmenüüd; nooled jäid lähikuude liikumiseks alles. Täpsustatud kasutusjuhendit.
- **Kontroll:** `git diff --check` läbis. Rakendust ega teste ei käivitatud.
- **Tulemus:** kuupäeva saab valida otse soovitud kuu ja aasta vaates, ilma vahepealseid kuid läbi kerimata.

## 2026-11-17 — API impordi olek ja veakirjeldused

- **Seotud Issue:** kavandatud „Näita API impordi staatust ja konkreetseid veateateid”; GitHubi Issue’i loomise API tagastas 403 (`Resource not accessible by integration`), seega eraldi Issue jäi loomata.
- **Eesmärk:** näidata, kas API võti kinnitati ning kas tegevuste otsimine, FIT-failide allalaadimine ja nende analüüsi lisamine õnnestub.
- **Muudatused:** lisatud olekuteated API võtme kontrolli, jooksude päringu, FIT-failide allalaadimise ja failide töötlemise kohta. Edu korral kuvatakse kokkuvõtte dialoog; API või FIT-i vea korral näidatakse etapp ja veakirjeldus.
- **Kontroll:** `git diff --check` läbis. Rakendust ega teste ei käivitatud.
- **Tulemus:** kasutaja saab API impordi käigust selge tagasiside ja vea korral täpsema kirjelduse.

## 2026-12-05 — Topeltklõpsuga käivitusfail

- **Seotud Issue:** kavandatud „Lisa Windowsi topeltklõpsuga käivitusfail”; GitHubi Issue’i tööriist ei võimaldanud uut Issue’it luua.
- **Eesmärk:** lubada rakendust avada failile klõpsates, ilma et kasutaja peaks iga kord käsu PowerShelli sisestama.
- **Muudatused:** lisatud `.bat` käivitusfail, mis käivitab olemasoleva seadistus- ja avamisskripti ning jätab vea korral veateate aknasse nähtavale. Uuendatud README juhendid.
- **Kontroll:** `git diff --check` läbis. Rakendust ega teste ei käivitatud.
- **Tulemus:** programmi saab käivitada topeltklõpsuga käivitusfailil; esimene käivitus paigaldab vajadusel sõltuvused.

## 2026-12-05 — RPE ja pulsisageduse mõõdikuvalik

- **Seotud Issue:** [#3 — Lisa RPE ja pulsisageduse mõõdiku valik](https://github.com/margushanni/Jooksuanaluusija/issues/3).
- **Eesmärk:** lubada valida, kas tempot võrreldakse RPE või pulsisagedusega.
- **Muudatused:** FIT-ist loetakse sessiooni ning aktiivringide keskmine pulss. Lisatud mõõdiku valik; kõigi jooksude režiim kasutab sessiooni keskmist pulssi ja aktiivlõikude režiim aktiivringide pulssi. Puuduvad või nullpulsid jäetakse välja ning kokkuvõte näitab kasutatud jooksude/lõikude arvu, pulsi- ja tempovahemike tulemusi. Uuendatud juhendid.
- **Kontroll:** `git diff --check` läbis. Rakendust ega teste ei käivitatud.
- **Tulemus:** kasutaja saab vahetada RPE ja pulsisageduse analüüsi vahel. Visuaalne kontroll tegemata.

## 2026-12-05 — API võtme kinnituse ja allalaadimise olek

- **Seotud Issue:** [#6 — Näita API võtme kinnitust enne failide allalaadimist](https://github.com/margushanni/Jooksuanaluusija/issues/6).
- **Eesmärk:** näidata API võtme edukat kontrolli ja FIT-failide allalaadimise algust enne failide saabumist.
- **Muudatused:** API taustalõim edastab oleku- ja lõpptulemuse teated järjekorra kaudu; Tkinteri kasutajaliides uuendab neid põhilõimes. Eduka võtmekontrolli teade kuvatakse jooksude päringu ajal ning allalaadimise alguse teade pannakse järjekorda enne esimest FIT-päringut. Täpsustatud kasutusjuhendit.
- **Kontroll:** `git diff --check` läbis. Rakendust ega teste ei käivitatud.
- **Tulemus:** kasutaja näeb võtme kontrolli ja allalaadimise alguse olekut impordi ajal. Vajab kasutaja arvutis käivitamise kinnitust.

## 2026-12-05 — API FIT-faili sisu ja metaandmete säilitamine

- **Seotud Issue:** [#7 — Säilita API-st imporditud FIT-faili sisu ja ZIP-i ajatempel](https://github.com/margushanni/Jooksuanaluusija/issues/7).
- **Eesmärk:** säilitada API ZIP-ist võetud FIT-faili algsed baidid, failinimi ja olemasolev muutmisaeg kohalikul koopial.
- **Muudatused:** ZIP-ist kirjutatakse FIT-faili sisu muutmata kujul; ZIP-kirje turvaline failinimi ja muutmisaeg kantakse ajutisele failile ning lõplikule koopiale. Failinime kokkupõrkel lisatakse räsi. API ajutiste kaustade koristus toetab tegevusepõhiseid alamkaustu. Täiendatud `AGENTS.md` nõuab Issue’i leidmist/loomist enne projekti muutmist ning tulemuse ja staatuse uuendamist. Uuendatud juhendit.
- **Kontroll:** `git diff --check` läbis. Rakendust ega teste ei käivitatud.
- **Tulemus:** FIT-sisu säilib muutmata ja ZIP-i pakutav muutmisaeg kandub kohalikule koopiale. Windowsi loomisaega programm ei taasta; see kujuneb importimisel.

## 2026-12-05 — API võtme laadimine tekstifailist

- **Seotud Issue:** [#8 — Luba valida Garmin API võtmefail importimise aknas](https://github.com/margushanni/Jooksuanaluusija/issues/8).
- **Eesmärk:** lubada Garmin API võti importimise ajal failist valida, et vältida käsitsi kopeerimist või sisestamist.
- **Muudatused:** peidetud võtmeaknas saab nüüd valida UTF-8 tekstifaili või jätkata võtme käsitsi sisestamist. Tühi või loetamatu fail annab veateate; faili sisu ei näidata ega salvestata. Uuendatud käivitusjuhendit.
- **Kontroll:** `git diff --check` läbis. Rakendust ega teste ei käivitatud.
- **Tulemus:** API võtme saab importimisel tekstifailist laadida. Visuaalne kontroll tegemata.

## 2026-12-05 — API võtmefaili päringunäite tugi ja saladuste peitmine

- **Seotud Issue:** [#8 — Luba valida Garmin API võtmefail importimise aknas](https://github.com/margushanni/Jooksuanaluusija/issues/8) (uuesti avatud).
- **Eesmärk:** lubada kasutada võtmefaili, mis sisaldab API võtme kõrval ka `curl` päringu näidet, ning vältida võtme sattumist veateatesse.
- **Muudatused:** faililugeja eraldab võtme `Authorization: ApiKey ...` päisest või eraldi võtmerealt. Autentimise ja allalaadimise veateadetest eemaldatakse API võti ja bearer-token. Vigase vormingu korral kuvatakse juhis ilma faili sisu paljastamata. Täpsustatud kasutusjuhendit.
- **Kontroll:** `git diff --check` läbis. Rakendust ega teste ei käivitatud.
- **Tulemus:** võtmefail võib sisaldada ka päringunäidet; saladusi ei kuvata API veatekstis. Kasutaja peab ekraanipildil nähtavale sattunud API võtme tühistama ja uue looma.

## 2026-12-05 — API impordi edenemine ja 429 korduskatsed

- **Seotud Issue:** [#9 — Näita API impordi edenemist ja korda 429 korral päringut](https://github.com/margushanni/Jooksuanaluusija/issues/9).
- **Eesmärk:** teha suure API impordi kestus arusaadavaks ning vähendada ajutiste kiiruspiirangute tõttu ebaõnnestunud allalaadimisi.
- **Muudatused:** allalaadimise olek näitab tegevuste arvu, protsenti, FIT-failide arvu ja läbitud kiiruse põhjal hinnatud järelejäänud aega. FIT-failide analüüsi lisamisel kuvatakse samuti protsent ja ETA. HTTP 429 korral loetakse `retryInSeconds`, oodatakse ja tehakse kuni kolm korduskatset; üksiku tegevuse ebaõnnestumine ei peata ülejäänud importi. Uuendatud juhendit.
- **Kontroll:** `git diff --check` läbis. Rakendust ega teste ei käivitatud.
- **Tulemus:** kasutaja näeb allalaadimise ja töötlemise edenemist; ajutist 429 vastust proovitakse piiratud arv kordi uuesti. Reaalne API import vajab kasutaja arvutis kinnitamist.

## 2026-12-05 — API FIT-impordi nähtav progressiriba

- **Seotud Issue:** [#9 — Näita API impordi edenemist ja korda 429 korral päringut](https://github.com/margushanni/Jooksuanaluusija/issues/9) (uuesti avatud).
- **Eesmärk:** muuta FIT-failide allalaadimise ja analüüsi lisamise edenemine kasutajaliideses selgelt nähtavaks.
- **Muudatused:** lisatud API impordi eraldi progressiriba ja faasitekst; allalaadimise ajal liigub riba töödeldud tegevuste järgi ning FIT-failide lisamisel töödeldud failide järgi. Mõlemas faasis kuvatakse protsent, failide arv ja ETA; lõpus näidatakse lõpetatud importi ning vigade arvu.
- **Kontroll:** `git diff --check` läbis. Rakendust ega teste ei käivitatud.
- **Tulemus:** importimise edenemine ei sõltu enam ainult alumise olekuriba tekstist. Vajab visuaalset kontrolli kasutaja arvutis.

## 2026-12-07 — Kohalike FIT-failide dekodeeritud andmete vahemälu

- **Seotud Issue:** [#10 — Vahemälusta kohalike FIT-failide dekodeeritud andmed](https://github.com/margushanni/Jooksuanaluusija/issues/10).
- **Eesmärk:** vältida muutumatute kohalike FIT-failide uuesti dekodeerimist igal käivitusel.
- **Muudatused:** lisatud JSON-vahemälu `.garmin-private\run-analysis-cache.json`, kuhu salvestatakse parsitud jooksuandmed faili suuruse ja muutmisaja signatuuriga. Käivitusel kasutatakse kehtivaid kirjeid, muudetud/uued failid dekodeeritakse uuesti ja vigased failid proovitatakse järgmisel käivitusel uuesti. Laadimise kokkuvõte näitab vahemälu tabamusi ja dekodeeritud failide arvu. Vahemälu asub Gitist välja jäetud privaatses kaustas; juhend uuendatud.
- **Kontroll:** `git diff --check` läbis. Rakendust ega teste ei käivitatud.
- **Tulemus:** esimesel käivitusel luuakse vahemälu; järgmistel käivitustel kasutatakse muutumatute FIT-failide parsitud tulemusi. Käivitusaja paranemine vajab kasutaja arvutis kinnitamist.

## 2026-12-07 — Jooksutabeli veergude järgi sortimine

- **Seotud Issue:** [#11 — Lisa jooksutabeli veergude järgi sortimine](https://github.com/margushanni/Jooksuanaluusija/issues/11).
- **Eesmärk:** lubada tabeli veerupäistel klõpsates jooksud tõusvalt või langevalt järjestada.
- **Muudatused:** kõigile veerupäistele lisatud klõpsusortimine koos suunanoolega. Kuupäevad, arvväärtused, kestused ja RPE sorteeritakse sisulise väärtuse järgi; puuduvad väärtused jäävad lõppu. Aktiivne sort säilib filtri uuendamisel, kui veerg on nähtav. Täiendatud käivitusjuhendit.
- **Kontroll:** `git diff --check` läbis. Rakendust ega teste ei käivitatud.
- **Tulemus:** tabeli ridu saab iga nähtava veeru järgi mõlemas suunas sortida.

## 2026-12-07 — Imporditud FIT-failide kohene vahemällu salvestamine

- **Seotud Issue:** [#12 — Salvesta FIT-faili vahemälu kohe pärast importimist](https://github.com/margushanni/Jooksuanaluusija/issues/12).
- **Eesmärk:** salvestada pärast importi dekodeeritud jooksuandmed kohe JSON-vahemällu, et järgmisel käivitusel ei peaks samu FIT-faile uuesti dekodeerima.
- **Muudatused:** FIT-failide dekodeerimise järel uuendatakse vahemälu API, kellast ja käsitsi valitud failide/kaustade impordil. Olemasolevad vahemälukirjed säilivad, kirjutus asendatakse aatomiliselt ning salvestamise ebaõnnestumisel kuvatakse hoiatus ilma imporditud jooksu analüüsi eemaldamata. API impordi progress näitab vahemälu salvestamist. Täiendatud käivitusjuhendit.
- **Kontroll:** `git diff --check` läbis ja muudatus vaadati koodist üle. Rakendust ega teste ei käivitatud.
- **Tulemus:** imporditud jooksu dekodeeritud väljad on vahemällu salvestatud kohe pärast failide töötlemist ning käivitusaegne laadimine saab neid järgmisel korral kasutada.

## 2026-12-07 — Valitud perioodi jooksuarengu graafikud

- **Seotud Issue:** [#4 — Lisa valitud perioodi jooksuarengu vaade](https://github.com/margushanni/Jooksuanaluusija/issues/4).
- **Eesmärk:** lisada kokkuvõtte juurde nupp, mis näitab tempo ja pingutuse muutust valitud perioodil nii RPE kui pulsisageduse järgi.
- **Muudatused:** kokkuvõtte kõrvale lisatud arenguvaate nupp ja eraldi RPE ning pulsisageduse graafikud. Andmed järgivad kuupäeva-, jooksu- ja tempofiltreid; koondus valitakse vahemiku pikkuse järgi päevaks, nädalaks või kuuks. Tempo arvutatakse perioodi koondajast ja -distantsist, RPE perioodi mediaanina ning pulss kestusega kaalutud keskmisena. Puuduvad mõõdikud jäetakse graafikult välja ning perioodi all näidatakse jooksude ja mõõdikuga jooksude arvu. Täiendatud projektiplaani ning kasutusjuhendit.
- **Kontroll:** `git diff --check` läbis ja arvutus-/joonistuskood vaadati üle. Rakendust ega teste ei käivitatud.
- **Tulemus:** valitud perioodi tempotrendi saab võrrelda samaaegselt eraldi RPE ja pulsigraafikul; eri filtrite mõju kajastub mõlemas vaates.

## 2026-12-07 — Power pingutuse mõõdikuna

- **Seotud Issue:** [#13 — Lisa Power pingutuse mõõdikuks ja arenguvaatesse](https://github.com/margushanni/Jooksuanaluusija/issues/13).
- **Eesmärk:** lisada FIT-failis olemasolev võimsus kolmandaks pingutuse mõõdikuks kokkuvõttes ja perioodi arenguvaates.
- **Muudatused:** FIT-sessioonist ja aktiivsetest ringidest loetakse `avg_power`; mõõdikute loendisse lisati Power ning kokkuvõttesse 25 W ja tempovahemike analüüs. Arenguvaates on RPE, pulsi ja Poweri eraldi vahekaardid. Uued võimsusväljad salvestatakse vahemällu; vanad vahemälukirjed, kus Power puudub, dekodeeritakse käivitamisel uuesti. Uuendatud projektiplaani ja kasutusjuhendit.
- **Kontroll:** `git diff --check` ja Python-faili süntaksikontroll läbisid. Rakendust ning FIT-andmetega analüüsi ei käivitatud.
- **Tulemus:** Poweri saab valida analüüsimõõdikuks ning perioodigraafikult saab vaadata selle seost tempoga; nähtav tulemus sõltub sellest, kas FIT sisaldab võimsusandmeid.

## 2026-12-07 — API ja tempofiltri vaikeväärtuste eemaldamine

- **Seotud Issue:** [#14 — Eemalda API 2025 ja tempopiiri 5:30 vaikimisi](https://github.com/margushanni/Jooksuanaluusija/issues/14).
- **Eesmärk:** jätta API impordiperiood ja analüüsitav tempovahemik kasutaja valida, eelseadistamata 2025. aastat või 5:30/km ülempiiri.
- **Muudatused:** API impordi algus- ja lõppkuupäeva väljad avanevad tühjalt. Analüüsi tempo mõlemad piirid avanevad tühjalt ning aktiivlõikude abifunktsioonid ei rakenda vaikimisi aeglaseimat tempot. Täpsustatud README-sid.
- **Kontroll:** `git diff --check` ja Python-faili süntaksikontroll läbisid. Rakendust ega teste ei käivitatud.
- **Tulemus:** API impordiks tuleb kuupäevad kalendrist valida või sisestada; tühja tempofiltri korral analüüsitakse kõiki sobivaid aktiivlõike.
