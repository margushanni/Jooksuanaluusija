# Garmini jooksuanalüüs

## Projekti plaan

### 1. Projekti nimi

**Garmini jooksuanalüüs** – Windowsi töölauaprogramm Garmini jooksude importimiseks ja enda jooksuarengu jälgimiseks.

### 2. Eesmärk

Projekt aitab jälgida, kuidas muutub jooksja keskmine tempo valitud ajavahemiku jooksul ning millise pingutuse juures ta seda hoiab. Pingutust saab hinnata RPE ehk enesehinnangu, pulsisageduse või FIT-failis olemasoleva Poweri järgi. Kasutaja saab valida sobiva mõõdiku, sest pulsinäit ei pruugi kõigis olukordades olla usaldusväärne. Treeningute sisu kirjeldamiseks arvestab programm võimalusel aktiivseid töölõike, nende kestust ja distantsi, mitte ainult kogu jooksu keskmist tempot.

### 3. Sihtrühm

Programm on mõeldud jooksjatele, kes kasutavad Garmini kella või Garmin Connecti ning soovivad jälgida enda arengut tempo ja pingutuse (RPE, pulsisageduse või Poweri) kaudu. Esmane kasutaja olen mina ise.

### 4. Funktsionaalsus

**Praeguses versioonis:**

1. Otsib arvutiga ühendatud Garmini kella automaatselt, nii draivina kui ka Windowsi MTP/WPD-seadmena.
2. Võimaldab valida FIT-faile või nende kausta käsitsi importimiseks.
3. Impordib kasutaja valitud kuupäevavahemiku jooksude FIT-failid Garmin Connect Personal API kaudu ning jätab korduvad failid vahele.
4. Loeb FIT-failist treeningu RPE ja enesetunde; puuduva hinnangu märgib „Hinnang - märkimata”.
5. Kuvab jooksude kuupäeva, distantsi, kestuse ja enesehinnangu ning võimaldab valida analüüsitava kuupäevavahemiku kalendrivaates.
6. Eristab FIT-failis aktiivseks märgitud töölõigud soojendusest ja taastumisest ning laseb valida analüüsitavate lõikude tempovahemiku; vaikimisi tempopiiranguid ei rakendata.
7. Arvutab aktiivlõikude režiimis valitud lõikude kaalutud töötempo ning võrdleb seda RPE ja aktiivse töö kestuse või distantsiga; kõigi jooksude režiimis analüüsib jooksu keskmist tempot.
8. Võimaldab analüüsida kõiki jookse või ainult aktiivlõikudega jookse; esimesel juhul filtreeritakse kogu jooksu keskmise tempo, teisel juhul aktiivlõikude tempo järgi.
9. Võimaldab valida tempo võrdlemiseks RPE, pulsisageduse või Poweri; puuduvad mõõdiku väärtused jäetakse kokkuvõttest välja ning kasutatud treeningute arv kuvatakse.
10. Pakub kuupäevavahemiku kiirvalikuid: viimane kuu, viimased kuus kuud ja viimane aasta.
11. Kuvab kokkuvõtte kõrval avatavas arenguvaates valitud perioodi keskmise tempo koos RPE, pulsisageduse ja Poweriga eraldi graafikutel; koondamise sagedus kohandub ajavahemikule.

### 5. Tehnoloogiad

- **Python 3** programmi ja andmeanalüüsi jaoks.
- **Tkinter** Windowsi töölaualiidese jaoks.
- **Garmin FIT SDK** FIT-failide lugemiseks.
- **Garmin Connect Personal API Python klient** jooksude pärimiseks ja FIT-failide allalaadimiseks.
- **comtypes ja Windowsi WPD/MTP-liides** kella automaatseks leidmiseks ja failide lugemiseks.
- **PowerShell** käivitamise ja vajalike sõltuvuste seadistamise skriptina.
- **GitHub** lähtekoodi ja projekti dokumentatsiooni hoidmiseks.

### 6. Teostusplaan

1. Importida ja lugeda Garmini jooksuandmeid kellast, FIT-failidest või Personal API kaudu. *(Olemas)*
2. Kuvada treeningud koos RPE ja aktiivsete töölõikude tempoga. *(Olemas)*
3. Lisada kuupäevavahemiku perioodide kiirvalikud.
4. Koostada valitud perioodi arenguvaade, kus keskmist tempot võrreldakse RPE, pulsisageduse ja Poweriga. *(Olemas)*
5. Kontrollida arvutusi eri treeningutega, käsitleda puuduvaid andmeid ning täiendada kasutusjuhendit.

### 7. Valmisoleku kriteeriumid

- Programm käivitub juhendi järgi Windowsi arvutis ning kuvab arusaadava veateate, kui sõltuvus või sisendfail puudub.
- Kasutaja saab jooksud importida ühendatud kellast, valitud FIT-failidest või kuupäevavahemikuga Personal API päringuga.
- Korduv import ei lisa sama treeningut teist korda ning isiklikud FIT-failid ja tokenivahemälu ei lähe GitHubi.
- Tabelis kuvatakse treeningu põhiandmed ja FIT-is olevad RPE/enesetunde hinnangud; puuduva hinnangu puhul kuvatakse „Hinnang - märkimata”.
- Kõigi jooksude režiimis võrdleb tempovahemik kogu jooksu keskmist tempot; aktiivlõikude režiimis võrdleb see FIT-i aktiivlõikude tempoid. Filtrile mittevastavad jooksud jäetakse tabelist ja kokkuvõttest välja.
- RPE-tempo kokkuvõte kasutab aktiivlõikude režiimis valitud tempovahemikku jäävaid lõike ning jätab soojendus- ja taastelõigud välja; tühjade tempoväljade korral kasutatakse kõiki aktiivlõike.
- Töötempo arvutus arvestab aktiivlõikude koguaega ja kogudistantsi ning kokkuvõttes saab võrrelda tulemusi ka töö kestuse ja distantsi järgi.
- Kasutaja saab valida algus- ja lõppkuupäeva kalendrivaates ning tulemused uuenevad vastavalt valikule.
- Kasutaja saab valida kõik jooksud või ainult aktiivlõikudega jooksud; tempovahemik filtreerib esimesel juhul kogu jooksu keskmist ja teisel juhul aktiivlõikude tempot.
- Kasutaja saab valida RPE, pulsisageduse või Poweri; puuduvaid väärtusi ei käsitleta nullina ning kokkuvõte näitab kasutatud treeningute arvu.
- Kasutaja saab kombineerida jooksu- ja kuupäevavahemiku filtreid ning valida pingutuse mõõdikuks RPE, pulsisageduse või Poweri.
- Valitud ajavahemiku tulemus näitab keskmise tempo arengut valitud pingutusmõõdiku järgi; puuduva mõõdiku korral kuvatakse see arusaadavalt.
- Kasutusjuhend selgitab käivitamist, importi, analüüsi ja isikuandmete kohalikku säilitamist.
- Iga sisulise arenduskorra lõpus lisab Codex kuupäevastatud sissekande faili [`logi.md`](logi.md), et tegevused saaks hiljem päevikuks või blogipostituseks koondada. Püsiv juhis on failis [`AGENTS.md`](AGENTS.md). Logi kirjeldab arendustööd, mitte programmi kasutust.

---

Windowsi töölauaprogramm Garmini jooksude importimiseks ja tempoanalüüsiks RPE, pulsisageduse või FIT-failis olemasoleva Poweri järgi. Kasutab FIT-faili ringe aktiivlõikude analüüsimiseks.

## Käivitamine

Programmi avamiseks tee topeltklõps projekti kaustas oleval failil **Käivita Garmin jooksuanalüüs.bat**. Esimesel käivitusel paigaldatakse vajalikud sõltuvused lokaalsesse `.venv` keskkonda.

PowerShellist saab programmi endiselt käivitada käsuga:

```powershell
.\setup_run_analyzer.ps1
```

Esimesel käivitamisel paigaldatakse vajalikud sõltuvused lokaalsesse `.venv` keskkonda.

## Treeningute importimine

- **Ühendatud kellast:** vajuta programmis **Otsi ühendatud Garmini kella**. Kui automaatotsing ei leia kella, saad valida FIT-kausta või üksikud failid.
- **Garmin Connect Personal API-st:** vajuta **Impordi API-st…**, vali kuupäevavahemik ja sisesta API võti peidetud sisestusaknasse või laadi see UTF-8 tekstifailist. Võtit ega lähtefaili ei salvestata.

Lühiajaline bearer-token salvestatakse lokaalselt faili `.garmin-private\bearer-token-cache.json`. FIT-treeningud ja analüüsitulemused salvestatakse `data` kausta. Need failid on `.gitignore`-iga GitHubist välja jäetud.

## Analüüs

Praegune versioon loeb RPE, enesetunde, pulsisageduse ja olemasolul võimsuse otse FIT-failist. Kasutaja saab tempo analüüsiks valida RPE, pulsi või Poweri ning avada kokkuvõtte juurest arenguvaate, kus kõik kolm mõõdikut on eraldi graafikutel. Kõigi jooksude režiimis kasutatakse sessiooni keskmisi pulsi- ja võimsusnäite; aktiivlõikude režiimis aktiivsete FIT-ringide keskmisi. Puuduvad mõõdikunäidud jäetakse kokkuvõttest ja vastava graafiku perioodipunktidest välja; kasutatud treeningute arv kuvatakse. Vanad vahemälukirjed uuendatakse Poweri lisamisel FIT-failide uuesti dekodeerimisega. Lõiguanalüüs kasutab FIT-is `active` märgisega töölõike ja valitud tempovahemikku; soojendus ja taastelõigud jäetakse välja.

Kui FIT-failis enesehinnang puudub, kuvatakse **Hinnang - märkimata**.

Lisajuhised: [Garmin Connect API](README-garmin.md) ja [jooksuanalüsaatori kasutamine](README-run-analyzer.md).

See repo sisaldab programmi lähtekoodi. Isiklikud FIT-andmed ja API tokenivahemälu repo osaks ei ole.
