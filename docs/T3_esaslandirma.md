# T3 — texniki aktivlər və anbar: əsaslandırma və açıq məsələlər

Bu sənəd T3 tapşırıqlarının (B3, C4, C5, D1) nəticə fayllarını izah edir. Fayllar `docs/` qovluğundadır.

| Tapşırıq | Fayl | Say |
|---|---|---|
| B3 | `05_qurgular.csv` | 33 qurğu (A: 15, B: 15, C: 3) |
| C4 | `11_komponentler.csv` | 145 komponent |
| C5 | `12_ehtiyat_hisseler.csv` | 59 ehtiyat hissə və sərf materialı |
| D1 | `14_nasazliqlar.csv`, `15_qaliqlar.csv` | 33 nasazlıq növü, 59 başlanğıc qalıq |

## Yoxlamadan sonra edilən düzəlişlər

- **Atribut formatı:** reduktorun `yag_tipi_hecmi=…; 0.5 L` atributu iki ayrı atributa bölündü: `yag_tipi=…; yag_hecmi_L=0.5`. 11 və 12-də `atributlar` sütununun hər hissəsində `=` var.
- **Kateqoriya adları 11 və 12-də eynidir:** "Elektrik mühərriki", "Kəmər / konveyer lenti". Kipləyicilər hər iki faylda "Nasos" kateqoriyasındadır (kod prefiksi `SP-KIP` qalır). Hər ehtiyat hissənin kateqoriyası ona bağlı komponentlərin kateqoriyası ilə eynidir.
- **`Z14-KMP-01` B-dən A-ya keçirildi.** Səbəb aşağıdakı kritiklik cədvəlindədir. Ona bağlı bütün komponentlərin ehtiyatı artıq var, yeni ehtiyat hissə lazım olmadı. Qrup bunu təsdiqləməlidir.
- **Minimum qalıq:** tək quraşdırılmış hissələr üçün `max = min + 1` edildi və başlanğıc qalıq maksimuma qoyuldu. Beləliklə yalnız demo üçün `SP-RUL-0003` minimumdadır (23 hissə yox, 1 hissə). Baha hissələrdə bu, iki ədəd ehtiyat deməkdir. Qrup bu xərci qəbul etmirsə, həmin hissələrdə başlanğıc qalıq `min`-ə bərabər qoyulur və onlar "Minimumda" göstərilir (min və max-ı dəyişmək lazım deyil).
- **`T3_esaslandirma.md` yenilənib:** köhnə sətirlər (A1 faylı, T1 qeydi, minimum qeydi) düzəldilib, kritiklik cədvəlinə başlıq əlavə olunub.

## Ən vacib xəbərdarlıq: bütün dəyərlər fərziyyədir

Real kataloqdan **heç bir dəyər götürülməyib**. Bütün atributlar, nasazlıq növləri və min/max qalıqlar `menbe=fərziyyə` kimi işarələnib. C4 meyarı real dəyərlər üçün kataloq linki tələb edir. Qrup bu dəyərləri real kataloqdan və ya müəllimdən yoxlayıb əvəz etməlidir (xüsusilə A kritiklikli qurğuların mühərrik və reduktorları üçün).

**Kataloq linki tapılmadı, çünki yoxlaya bilmədim.** Axtarışda WEG W22 IE3 seriyası namizəd kimi çıxdı: axtarış xülasəsinə görə 15 kW, 4 qütblü mühərrik 400 V-da təxminən 28.3 A və 1475 rpm göstərir (bizdə hesablanmış 28.0 A, 1470 rpm). Amma həmin səhifənin ünvanında "2P" yazılıb, xülasədə isə "4 qütb", yəni uyğunsuzluq var və səhifənin özünü açıb yoxlaya bilmədim. Ona görə link `menbe`-yə yazılmayıb. Kataloqdan yoxladıqdan sonra həmin sətirdə `menbe` sütununa link qoyun və dəyəri kataloqdakı ilə əvəz edin.

Reduktorlar üçün də real link yoxdur: çıxış momenti kataloqdan yox, aşağıdakı düsturla hesablanıb.

## Qərarlar və mənbə

- **Zonalar** `01_zonalar.csv`-dən götürülüb (Z01–Z20). A1 qərarları `00_razilasma.md`-dədir. O fayl yekunlaşanda bu sənəddəki qərarlarla (kakao yağı, allergen, zona siyahısı) uyğunluğu yoxlanmalıdır; ziddiyyət olarsa razılaşma faylı üstündür.
- **Kakao yağı presi əlavə edilməyib.** `01_zonalar.csv`-də Z10 "hazır kakao yağı" saxlayır və Z04-ün daxil olan materialında "kakao yağı" xaricdən gəlir. Yəni zavod kakao yağını satın alır. Qrup bunu A1-də təsdiqləməlidir.
- **Təqdimatda olan 13 qurğu** (sıralama xətti, ələk, qovurma aparatı, çatladıcı, winnower, üyüdücü, rulonlu rafinator, konş, vibrasiyalı ələk, temperləyici, qəliblər, soyuducu tunel, bükmə maşını) `menbe=təqdimat` kimi qeyd olunub. Əlavə olunanlarda "sənəddə yoxdur, əlavə etdik, səbəb: …" yazılıb.
- **Hər konveyer ayrıca qurğudur** (6 ədəd: Z01, Z02, Z03, Z07, Z08, Z17). Hər birinin mühərriki, reduktoru, lenti və iki rulmanı var.

## Eskizlərlə (PDF, T5) uyğunsuzluqlar

1. **`Z04-RAF-01`, eskizdə `Z05-RAF-01`.** `01_zonalar.csv`-də rafina Z04-dədir ("Üyütmə və rafina"). Eskiz yenilənməlidir.
2. **Zona adları fərqlidir.** Eskizdə Z05 "Resept və konşlama", Z06 "Temperləmə, qəlibləmə", Z07 "Soyutma", Z10 "Şəkər, süd tozu, yağ". CSV-də Z05 "Konşlama", Z06 "Temperləmə", Z07 "Qəlibləmə və soyutma", Z10 "Şəkər və kakao yağı anbarı", süd tozu isə ayrıca Z20-dir.
3. **`Z05-KON-01` komponentləri eskizlə eynidir:** M01, GB01, BL01, TT01, XV01, FC01. Klapanın pnevmatik aktuatoru klapanla komplekt sayılır, ayrıca komponent kimi yazılmayıb (`Z05-BRK-01-XV01` üçün də).
4. **Kipləyici ayrıca komponentdir** (`...-SL01`, kateqoriya "Nasos"). Eskizdəki `#412 Kipləyici — Sızma` nasazlığı ona açıla bilsin deyə. Ehtiyat hissələri (`SP-KIP-0001`, `SP-KIP-0002`) də "Nasos" kateqoriyasındadır.
5. **Demo qalıqları.** `SP-RUL-0003` (Rulman 6205-2RS) başlanğıc qalığı 2, min 2-dir. Demo addım 4-də 1 ədəd götürüləndə qalıq 1 olur və minimumdan aşağı düşür (addım 5). Eskizdəki "qalıq 1" ssenarinin sonrakı vəziyyətidir. `SP-MOT-0001` 15 kW-lıq mühərrikdir (eskizdə "… kW" yazılıb).
6. **`Z05-KON-01-GB01` üçün əsas ehtiyat `SP-RED-0001`-dir** (bütöv reduktor), eskiz EK08-də yazıldığı kimi. Rulman reduktor təmirində texnik tərəfindən seçilir (komponent-rulman əlaqəsi sxemdə yoxdur).

## Kritiklik səbəbləri

| Qurğu | Ad | Kritiklik | Səbəb |
|---|---|---|---|
| `Z01-TRZ-01` | Qəbul tərəzisi | C | dayansa çəki əl ilə yoxlanıla bilər, xətt dayanmır |
| `Z01-CNV-01` | Paxla qəbul konveyeri | B | dayansa paxla vaxtaşırı əl ilə daşına bilər, xətt yavaşlayır |
| `Z02-SIR-01` | Sıralama xətti | B | dayansa əl ilə sıralamaq olar, buraxılış azalır |
| `Z02-ELK-01` | Ələk | B | dayansa ələnməmiş paxla qovurmaya verilmir, amma ələk ehtiyat rejimində əl ilə əvəz oluna bilər |
| `Z02-QOV-01` | Qovurma aparatı | A | tək qovurma aparatıdır, ehtiyat yoxdur — dayansa xətt dayanır |
| `Z02-CNV-01` | Qovurma qidalandırma konveyeri | B | dayansa qovurma aparatı əl ilə yüklənə bilər, xətt yavaşlayır |
| `Z03-CAT-01` | Çatladıcı | B | eskizdə (EK05, EK10) B göstərilib; tək çatladıcı olduğundan qrup A-ya yüksəltməyi müzakirə etməlidir |
| `Z03-WIN-01` | Winnower | A | tək qurğudur, qabıq ayrılmadan nibs alınmır — dayansa xətt dayanır |
| `Z03-VEL-01` | Vibrasiyalı ələk | B | dayansa ələnmə əl ilə aparıla bilər, buraxılış azalır |
| `Z03-CNV-01` | Nibs konveyeri | B | dayansa nibs əl ilə daşına bilər, xətt yavaşlayır |
| `Z04-UYU-01` | Üyüdücü | A | tək üyüdücüdür — dayansa kakao kütləsi alınmır, xətt dayanır |
| `Z04-RAF-01` | Rulonlu rafinator | A | tək rafinatordur — dayansa xətt dayanır |
| `Z04-TRZ-01` | Dozalama tərəzisi | B | dayansa əl ilə çəkmək olar, sürət düşür |
| `Z05-KON-01` | Konş | A | tək konşdur — dayansa xətt dayanır |
| `Z05-CEN-01` | Kütlə çəni | B | dayansa bufer boşalana qədər xətt işləyir, sonra yavaşlayır |
| `Z05-NAS-01` | Kütlə nasosu | B | eskizdə B göstərilib; dayansa bufer çən hesabına qısa müddət işləyir |
| `Z05-TRZ-01` | Tərəzi | C | eskizdə C göstərilib; dayansa əl ilə çəkmək olar |
| `Z05-BRK-01` | Qızdırılan boru kəməri | B | dayansa kütlə qısa müddət əl ilə daşına bilər, xətt yavaşlayır |
| `Z06-TMP-01` | Temperləyici | A | tək temperləyicidir — dayansa xətt dayanır |
| `Z06-NAS-01` | Temperləyici nasosu | B | dayansa bufer hesabına qısa müddət işləyir |
| `Z06-BRK-01` | Qızdırılan boru kəməri | B | dayansa qısa müddət yavaşlama olur |
| `Z07-QEL-01` | Qəlib dəsti və doldurma maşını | A | tək qəlibləmə maşınıdır — dayansa xətt dayanır |
| `Z07-TUN-01` | Soyuducu tunel | A | tək tunel, soyudulmadan plitə qablaşdırılmır — dayansa xətt dayanır |
| `Z07-CNV-01` | Qəlib konveyeri | A | dayansa qəliblər hərəkət etmir — xətt dayanır |
| `Z08-BUK-01` | Bükmə maşını | A | tək bükmə maşınıdır — dayansa xətt dayanır |
| `Z08-QUT-01` | Qutulama maşını | B | dayansa əl ilə qutulamaq olar, sürət düşür |
| `Z08-CNV-01` | Qablaşdırma konveyeri | B | dayansa məhsul əl ilə daşına bilər, xətt yavaşlayır |
| `Z14-QAZ-01` | İsti su qazanı | A | tək qazandır — dayansa bir neçə zona dayanır |
| `Z14-NAS-01` | İsti su sirkulyasiya nasosu | A | tək nasosdur, ehtiyat nasos yoxdur — dayansa isti su dayanır |
| `Z14-SOY-01` | Soyuducu qurğu | A | tək qurğudur — dayansa tunel dayanır |
| `Z14-NAS-02` | Soyuq su nasosu | A | tək nasosdur, ehtiyat nasos yoxdur — dayansa soyuma dayanır |
| `Z14-KMP-01` | Kompressor | A | tək kompressordur, ehtiyatı yoxdur; A qurğuların pnevmatik klapan və aktuatorları (rafinator, konş, temperləyici, soyuducu tunel, qəlibləmə, bükmə) ondan asılıdır, dayansa onların idarəsi itir; əvvəl B idi (ressiver fərziyyəsi), qrup təsdiqləməlidir |
| `Z17-CNV-01` | Qabıq konveyeri | C | dayansa qabıq müvəqqəti yığılır, xətt dayanmır |

Qrup `Z14-KMP-01`-in A-ya keçirilməsini təsdiqləməlidir. Bundan əlavə **`Z03-CAT-01`** eskizdə B-dir, amma tək çatladıcıdır, onun üçün də A/B qərarı müzakirə olunmalıdır.

## Hesab qaydaları (hamısı fərziyyə, `hesabladıq` kateqoriyasında)

- **Nominal cərəyan:** `I = P / (√3 · U · cosφ · η)`, `U = 400 V`. `cosφ` və `η` gücə görə seçilib (0.37 kW üçün 0.72/0.72, 15 kW üçün 0.91/0.85).
- **Reduktorun çıxış momenti:** `T = 9550 · P / (n_giriş / i) · η_red`, `η_red = 0.85` (sonsuz vint), `0.95` (silindrik). `n_giriş` 1450 rpm (≤7.5 kW) və 1470 rpm (>7.5 kW).
- **Rulman ölçüləri** ISO 15 standart seriyasındandır (6204, 6205, 6206, 6208, 6308). Hansı rulmanın harada işlədiyi fərziyyədir.
- **Nasos məhsuldarlığı `m³/saat`-dır.** Şablonda `m³/s` yazılıb, real nasoslar üçün bu vahid yararsızdır, ona görə `mehsuldarliq_m3_saat` istifadə olunub.

## Ehtiyat hissə qaydası

- **A qurğu:** hər komponentin ehtiyatı var (bütöv nasos və aktuator daxil).
- **B qurğu:** aşınan hissələr saxlanır (mühərrik, kəmər, rulman, sensor, klapan, kipləyici). Qalanı üçün "saxlanmır, səbəb" yazılıb.
- **C qurğu:** rulmandan başqa hamısı "saxlanmır". Rulman B konveyerlərlə eyni koddur.
- **Eyni spesifikasiya = bir kod.** Məsələn, 15 kW mühərrik konşda, rafinatorda və soyuducu qurğuda eyni `SP-MOT-0001`-dir. Birləşdirmə atributların tam eyni olması şərti ilə aparılıb və skriptlə yoxlanılıb.
- **`min` və `max`** əl ilə seçilmiş fərziyyədir. Hər sətrin `sebeb` sütununda bu yazılıb. `max` həmişə `min`-dən böyükdür. Başlanğıc qalıq maksimuma doldurulub, yalnız demo üçün `SP-RUL-0003` minimumdadır.

## Əlavə kod qaydaları (qrupla razılaşdırılmalıdır)

- **Komponent kateqoriya kodları:** `M` mühərrik, `GB` reduktor, `BL` kəmər/lent, `BR` rulman, `PU` nasos, `SL` kipləyici, `XV` klapan, `AC` aktuator, `FC` tezlik çeviricisi, `TT` temperatur, `PT` təzyiq, `LT` səviyyə, `ZS` mövqe, `WT` çəki sensoru.
- **Qurğu tip kodları:** TRZ tərəzi, CNV konveyer, SIR sıralama xətti, ELK ələk, QOV qovurma, CAT çatladıcı, WIN winnower, VEL vibrasiyalı ələk, UYU üyüdücü, RAF rafinator, KON konş, CEN çən, NAS nasos, BRK boru kəməri, TMP temperləyici, QEL qəlibləmə, TUN tunel, BUK bükmə, QUT qutulama, QAZ qazan, SOY soyuducu qurğu, KMP kompressor.
- **Nasazlıq növü kodu:** `NZ-<kateqoriya>-<nn>`, məsələn `NZ-RED-02`. Şablonda format göstərilməyib.
- **`kime_oturulur`** vəzifə kodlarını işlədir: `MEXANIK`, `ELEKTRIK`, `AVTOMAT`.
- **Zəncir kateqoriyası** əlavə edilməyib, çünki texniki atributlar cədvəlində onun şablonu yoxdur.

## Digər tapşırıq sahiblərinə qeydlər

- **T5:** eskizlərdəki qurğu və komponent adları yuxarıdakı "uyğunsuzluqlar" bölməsinə görə yenilənməlidir (məsələn `Z05-RAF-01` → `Z04-RAF-01`).
- **T4:** `15_qaliqlar.csv` başlanğıc qalıqdır; bütün hissələr maksimuma doldurulub, yalnız `SP-RUL-0003` minimumdadır (demo üçün); qalan hər hissədə qalıq `min`-dən böyükdür. Qalıq `stock_moves`-dan hesablandığı üçün seed bunu hər hissə üçün bir mədaxil hərəkətinə çevirməlidir (`miqdar` müsbət).
