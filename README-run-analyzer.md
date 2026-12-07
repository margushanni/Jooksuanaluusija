# Garmini jooksuanalüüs

See Windowsi töölauaprogramm impordib jooksude `.FIT` failid ühendatud Garmini kellast või Garmin Connect Personal API kaudu. Tempoanalüüsis saab pingutusmõõdikuna valida FIT-failis olemasoleva RPE, pulsisageduse või Poweri. Kell tuvastatakse nii draivitähise kui ka Windowsi MTP/WPD-liidese kaudu, mis katab seadmed, mis kuvatakse ainult „This PC” all.

FIT-failide dekodeerimiseks kasutatakse Garmini FIT Python SDK-d (`garmin-fit-sdk`) ja Personal API päringuteks Garmini ametlikku Python klienti (`garmin-connect-personal-api-python`).

## Käivitamine

Programmi avamiseks topeltklõpsa projekti kaustas faili **Käivita Garmin jooksuanalüüs.bat**. Esimesel käivitusel paigaldatakse vajalik SDK lokaalsesse `.venv` keskkonda ja MTP-seadmete lugemiseks vajalik kood `.vendor` kausta; seejärel avaneb rakendus. Kui käivitamisel tekib viga, jääb veateade avatud käsuaknasse.

Soovi korral saab programmi endiselt käivitada PowerShellist:

```powershell
.\setup_run_analyzer.ps1
```

Esimesel käivitamisel paigaldatakse vajalik SDK lokaalsesse `.venv` keskkonda ning MTP-seadmete lugemiseks vajalik allikakood `.vendor` kausta.

## Jooksude import API-st

1. Käivita programm.
2. Vajuta **Impordi API-st…** ja vali impordi algus- ning lõppkuupäev kalendrist või sisesta need kujul `AAAA-KK-PP`. Kuupäevaväljad algavad tühjalt; impordiperiood tuleb ise valida.
3. Vajuta **Jätka API võtmega…** ja sisesta Garmin Personal API võti avanevasse peidetud sisestusaknasse või vajuta **Vali võtmefail…**. Võtmefail võib sisaldada võtit eraldi real või `Authorization: ApiKey ...` päises (näiteks API teenuse `curl` näites). Võtit ega faili ei salvestata ega kopeerita programmi andmekausta.
4. Programm otsib valitud ajavahemiku jooksud, laeb nende FIT-failid alla ja lisab jooksud lokaalsesse analüüsi. Pärast importi seatakse analüüsi kuupäevavahemik imporditud perioodile.

Importimise ajal kuvatakse eraldi progressiriba ning tegevuste arv, protsent ja ligikaudne järelejäänud aeg nii FIT-failide allalaadimisel kui analüüsi lisamisel. Garmin API ajutise HTTP 429 kiiruspiirangu korral ootab programm vastuses antud aja ja proovib päringut piiratud arv kordi uuesti. Lõpus kuvatakse õnnestumise kokkuvõte. Kui võtme kontroll, allalaadimine või FIT-faili lugemine ebaõnnestub, näidatakse vea etappi ja kirjeldust.

Import võib sõltuvalt jooksude arvust aega võtta. Sama FIT-faili kordusimport jäetakse vahele. Lühiajaline API bearer-token jääb lokaalselt faili `.garmin-private\bearer-token-cache.json`; treeningute FIT-failid asuvad kaustas `data\fit`.

FIT-faili dekodeeritud jooksuandmed salvestatakse vahemällu kohe pärast importimist faili `.garmin-private\run-analysis-cache.json`, olgu fail toodud API-st, kellast või käsitsi valitud asukohast. Järgmisel käivitusel kasutatakse muutmata failide puhul vahemälu; uued või muutunud FIT-failid dekodeeritakse uuesti. Vahemälu jääb arvutisse ega lisandu GitHubi.

API ZIP-ist võetakse FIT-faili baidid muutmata kujul. Algne ZIP-i failinimi ja ZIP-kirjes olev muutmisaeg säilitatakse kohalikul FIT-failil; failinime kokkupõrke korral lisatakse nimele lühike räsi. Programm ei taasta Windowsi failisüsteemi loomisaega; see aeg kujuneb importimisel.

## Kellast importimine

1. Ühenda kell USB-andmekaabliga ja oota, kuni Windows selle kättesaadavaks teeb.
2. Vajuta **Otsi ühendatud Garmini kella**. Otsing vaatab nii draivitähiseid kui ka MTP-seadmeid Windowsi WPD API kaudu.
3. Kui automaatotsing ei leia kella, vajuta **Vali FIT-kaust…** ja vali kella `GARMIN\ACTIVITY` kaust. Võid valida ka eraldi `.FIT` faile.
4. Programm loeb iga jooksu enesehinnangu FIT-failist.

Uute importide korral jäetakse juba lisatud failid vahele. Kellal olevaid originaalfaile programm ei muuda. FIT-failide koopiad salvestatakse lokaalselt kausta `data`; see kaust on Gitist välja jäetud.

MTP lugemiseks peab kell olema Windowsiga ühendatud andmekaabliga. Sulge enne importi Garmin Express või BaseCamp, kui need on avatud, sest Garmin märgib, et MTP-seadet saab korraga kasutada üks rakendus.

## Andmed ja kokkuvõtted

Tabel näitab treeningu kuupäeva, FIT-enesehinnangut (RPE skaalal 0–10 ja enesetunne skaalal 0–100), distantsi ja kestust. **Analüüsi jooksud** valikuga saab kuvada kõik jooksud või ainult need, mille FIT-failis on aktiivlõigud märgitud. Kui valitud on **Kõik jooksud**, võrreldakse tempovahemikuga kogu jooksu keskmist tempot. Kui valitud on **Ainult aktiivlõikudega**, võrreldakse tempovahemikuga aktiivlõikude tempoid ning tabel näitab valitud lõikude arvu, tööaega, töödistantse ja töötempot. Filtrile mittevastavad jooksud jäetakse tabelist ja kokkuvõttest välja.

Tabeli veerupäisele klõpsates sorteeritakse read selle veeru järgi. Esimene klõps sorteerib kasvavalt, järgmine klõps sama päise peal kahanevalt; päise nool näitab suunda. Puuduvad väärtused jäävad sortimisel lõppu.

Analüüsi saab piirata algus- ja lõppkuupäevaga; kuupäeva valimiseks ava vastava välja kõrval kalendrivaade. Kalendri päises saab kuu ja aasta otse rippmenüüst valida, nii ei pea nooltega kuude kaupa liikuma. Kuupäeva võib ka otse sisestada kujul `AAAA-KK-PP`. **Kuva kõik kuupäevad** eemaldab kuupäevapiirangu. Valitud filtrid rakenduvad tabelile ja kokkuvõttele ning tühja tulemuse korral antakse sellest teada.

Vajuta kokkuvõtte kõrval **Valitud perioodi jooksuarengu vaade**, et võrrelda jooksu keskmise tempo muutust. RPE, pulsi ja Poweri jaoks avatakse eraldi graafikud. Tempo on vasakul teljel (kiirem tempo üleval), pingutusmõõdik paremal teljel. Kuni 21-päevase vahemiku andmed koondatakse päevade, kuni 150-päevase vahemiku andmed nädalate ning pikemad kuuvahemike kaupa. Tempo arvutatakse perioodi kogudistantsi ja koguaja suhtena; RPE näitab perioodi jooksude mediaani ning pulss ja Power kestusega kaalutud keskmist. Graafikud kasutavad tabeliga samu kuupäeva-, jooksu- ja tempofiltreid. Iga perioodi all kuvatakse jooksude ning vastava mõõdikuga jooksude arv; ülaosas on näha nende koguarv valitud perioodil. Puuduva pingutusmõõdikuga perioodi punkt jäetakse joonistamata.

Väljal **Pingutuse mõõdik** vali analüüsiks **RPE**, **Pulsisagedus** või **Power**. Kui FIT-failis on keskmine võimsus olemas, kasutatakse kõigi jooksude režiimis sessiooni `avg_power` väärtust ja aktiivlõikude režiimis valitud `active`-ringide `avg_power` väärtusi. Puuduva või null-võimsusega treeninguid ega lõike Poweri kokkuvõttesse ei lisata; kokkuvõte näitab kasutatud jooksude ja lõikude arvu. Power rühmitatakse kokkuvõttes 25 W vahemikesse. Vanad vahemälukirjed, milles võimsusvälju pole, dekodeeritakse uuesti ja vahemälu rikastatakse Poweri väärtustega.

Pulsinäiduta treeninguid ega lõike pulsi kokkuvõttesse ei lisata; kokkuvõte näitab, mitu treeningut ja lõiku kasutati. Pulsi tulemused rühmitatakse 5 lööki/min vahemikesse.

Lõiguanalüüs kasutab ainult FIT-is `active`-märgisega ringe; soojendus, taastelõigud ja lõdvestus jäetakse välja. Väljad **Alates (kiireim)** ja **kuni (aeglaseim)** määravad analüüsitava tempovahemiku kujul `M:SS` min/km. Mõlemad piirid algavad tühjalt, seega kasutatakse vaikimisi kõiki aktiivlõike. Sisesta soovitud piirid või vajuta **Kõik aktiivlõigud**, et need uuesti eemaldada. Aktiivlõikude režiimis arvutatakse töötempo valitud lõikude koguaja ja kogudistantsi suhtena, et pikemad lõigud saaksid tempole rohkem kaalu. RPE kokkuvõte arvutab valitud tempo järgi aktiivlõikude RPE ja töökoormuse; tempo vahemikud on 15 sekundit. Aktiivlõikude režiimis jäetakse jooks välja, kui selles pole valitud tempovahemikku jäävaid lõike. Kui enesehinnangu väljad puuduvad, kuvatakse **Hinnang - märkimata**.
