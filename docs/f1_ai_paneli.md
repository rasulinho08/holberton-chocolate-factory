# F1 · AI: oxşar keçmiş nasazlıqlar (T5)

**Vəziyyət:** hazır · 09.12. F1 iki hissədir: backend API-ni T4 yazıb (`app/f1.py`, `docs/openapi/f1.yaml`); ekran və AI modulunda mətnin müqayisəsi T5-indir (bu sənəd). Tapşırığın tələbləri:

- yeni nasazlıq açılanda keçmiş bağlı nasazlıqlardan ən oxşar 3-ü həlli ilə göstərilir — kartda, “Göndər”dən dərhal sonra (bölmə 2);
- metod scikit-learn TF-IDF + kosinus oxşarlığıdır (təsvir mətni + qurğu tipi), API açarı və internet lazım deyil;
- hər təklifdə mənbə nasazlığa keçid var;
- E7-nin 10 bağlı nasazlığının əksəriyyətində təklif mənalıdır (bölmə 3).

## 1. Harada görünür

![Operator nasazlığı göndərəndən sonra](f1_sekiller/f1_01_operator_kart.png)

- **Nasazlıq kartı (EK06-B), sol sütunda, “Oxşar keçmiş nasazlıqlar”.** Eskizdəki kimi “Məlumat”ın altındadır. Kartı görən hər kəs görür: operator, növbə rəisi, texniklər, laborant, baş mühəndis.
- Hər təklifdə: №, bağlanma tarixi, qurğu, kateqoriya, oxşarlıq faizi, təsvir, səbəb, həll (görülən iş) və dayanma. Təklif eyni qurğudadırsa, yanında “bu qurğu” yazılır. Təklifə toxunanda mənbə nasazlığın kartı açılır.
- Altda: “AI yalnız təklif edir, qərarı texnik verir.” AI heç nə yazmır, bazanı dəyişmir.
- Faiz 15%-dən azdırsa, yanında “zəif” yazılır. 10%-dən aşağı oxşarlığı AI ümumiyyətlə qaytarmır.
- Təkliflər kartın qalanından sonra yüklənir: əvvəl “axtarılır…”, oxşar yoxdursa “oxşarı tapılmadı”. Serverdə scikit-learn yoxdursa, panel bunu deyir, kartın qalanı işləyir.

![Mexanik qəbul etməzdən əvvəl](f1_sekiller/f1_02_mexanik_kart.png)

- **Demo, addım 3:** operator “Göndər”ə basan kimi kart açılır və təkliflər görünür. Mexanik də işi qəbul etməzdən əvvəl eyni təklifləri görür (addım 4).
- **Yeni nasazlıq forması (EK06-A):** sağda qısa qeyd var ki, göndərəndən sonra kartda AI oxşar nasazlıqları göstərəcək.

![Formada qeyd](f1_sekiller/f1_03_forma_ipucu.png)

## 2. Niyə formada yox, kartda

B5 eskizində panel EK06-A-nın sağındadır. T4-ün API-si isə nasazlığın id-si ilə axtarır (`GET /api/faults/<id>/similar`), yəni nasazlıq saxlanmayınca təklif vermək olmur. Ona görə təkliflər göndərişdən dərhal sonra kartda görünür; EK06-B eskizində də bu panel var. Formada, “Göndər”dən əvvəl göstərmək lazımdırsa, API mətnlə sorğu qəbul etməlidir (bölmə 6, T4 üçün №1). O endpoint olanda panel formaya da qoşulur.

## 3. AI keyfiyyəti (`ai/oxsar.py`)

Söz əsaslı TF-IDF Azərbaycan mətnində çox təklifi qaçırırdı:

- operator Azərbaycan hərfləri ilə yazır (“sürüşür”), E7 qeydləri isə latın hərfləri ilədir (“surusur”): fərqli söz sayılırdı;
- şəkilçilər: “reduktordan”, “reduktorunun”, “reduktorundan” fərqli söz sayılırdı;
- qurğu tipinin sözləri (“qovurma aparatı”) təsviri üstələyirdi: mühərrikin qızmasına temperatur göstəricisi təklif olunurdu.

Metod eyni qalıb (scikit-learn TF-IDF + kosinus, təsvir + qurğu tipi). Dəyişənlər:

- hərflər latın qarşılığına salınır (ə→e, ı→i, ö→o, ü→u, ş→s, ç→c, ğ→g), mətn kiçik hərflə yazılır;
- söz yox, 3–5 simvolluq hissələr müqayisə olunur (`char_wb` n-qram, `sublinear_tf`);
- 10%-dən aşağı oxşarlıq qaytarılmır (təsadüfi üst-üstə düşmə);
- “(#1)” kimi sıra nömrəsi də təmizlənir (əvvəl yalnız “(1)” təmizlənirdi).

API-nin cavabı, funksiyanın adı və parametrləri dəyişməyib; T4-ün `tests/test_f1.py` testlərinin hamısı keçir.

**Yoxlama** (E7 məlumatı; “ilk təklif” — paneldə birinci görünən; ✓ mənalı, ~ qismən, ✗ yox):

| Nasazlıq | Əvvəl | İndi |
|---|---|---|
| #1 konveyer lenti yük altında sürüşür | #2 lent yenə sürüşür, 15% ✓ | #2, 37% ✓ |
| #2 lent yenə sürüşür | #8 sıralama lenti qırılıb, 18% ~ | #1 lent sürüşür, 37% ✓ |
| #3 konveyer rulmanı qızır | #2 lent sürüşür, 13% ~ | #1 lent sürüşür, 24% ~ |
| #4 qovurma mühərriki qızır | #6 temperatur göstəricisi, 36% ✗ | #5 mühərrik yenə qızır, 49% ✓ |
| #5 mühərrik yenə qızır | #6 temperatur göstəricisi, 36% ✗ | #4 mühərrik qızır, 49% ✓ |
| #6 temperatur göstəricisi dalğalanır | #4 mühərrik qızır, 36% ~ | #5 mühərrik qızır, 31% ~ |
| #7 ələk mühərrikində səs, titrəmə | #11 ələk rulmanında vibrasiya, 33% ✓ | #11, 42% ✓ |
| #8 sıralama lenti qırılıb | #2 lent sürüşür, 18% ✓ | #2, 28% ✓ |
| #9 çatladıcının reduktorundan yağ sızır | #10 klapandan hava sızır, 8% ✗ | #13 rafinatorun reduktoru, 13% (zəif) ~ |
| #10 winnower klapanından hava sızır | #9 reduktordan yağ, 8% ✗ | #8 lent qırılıb, 13% (zəif) ✗ — E7-də oxşarı yoxdur |
| Demo: konşun reduktorundan səs, titrəmə | #14 konşda nasos sızması, 16% ✗ | #13 reduktorda səs, titrəmə, 19% ✓ |
| Konveyer lenti sürüşür | #1, 25% ✓ | #1, 73% ✓ |
| Qovurma barabanının mühərriki qızıb | #6 temperatur göstəricisi, 34% ✗ | #4 mühərrik qızır, 54% ✓ |
| Rafinatorun reduktorundan yağ sızır | #13, 36% ✓ | #13, 62%; ikinci #9 reduktordan yağ ✓ |
| Kütlə nasosunun salnikindən sızma | #14, 10% ✓ | #14, 48% ✓ |

E7-nin 10 nasazlığında: əvvəl 3 ✓, 3 ~, 4 ✗; indi 6 ✓, 3 ~, 1 ✗ (#10-un E7-də oxşarı yoxdur). Operatorun Azərbaycan hərfləri ilə yazdığı 5 nasazlıqda: əvvəl 3 ✓, indi 5 ✓. Tapşırıqdakı yekun yoxlamanı qrup edir; bu cədvəl onun üçün başlanğıcdır.

## 4. Fayllar

| Fayl | Nə dəyişib |
|---|---|
| `app/static/js/nasazliq.js` | kartda AI paneli (faylın 6-cı bölməsi), formada qeyd |
| `app/static/css/nasazliq.css` | panelin stili |
| `ai/oxsar.py` | mətnin müqayisəsi (bölmə 3); fayl T4 ilə ortaqdır, T4-ə göstərin |
| `app/__init__.py` | növbə nişanı yenidən E2-yə bağlandı (bölmə 5) |
| `tests/test_f1_ekran.py` | 7 test: AI keyfiyyəti və panelin söykəndiyi API |
| `tests/test_e4_ekranlar.py` | test bazası təmizlənəndə `stock_moves` də silinir (E7 məlumatı üçün) |
| `docs/f1_ai_paneli.md`, `docs/f1_sekiller/` | bu sənəd, 3 şəkil |
| `docs/e4_nasazliq_ekranlari.md` | “Hələ yoxdur” bölməsi yeniləndi |

## 5. Qərarlar

- **Panel kartdadır, formada yox** (bölmə 2).
- **Faiz** oxşarlığın özüdür (0–1 → %); 15%-dən aşağı “zəif” yazılır.
- **Təsvir olduğu kimi göstərilir**, E7 markeri də daxil; bunu məlumatın özündə düzəltmək lazımdır (bölmə 6, T2 üçün №1).
- **Növbə nişanı:** T4-ün son `app/__init__.py`-ində başlıqdakı nişan `shifts.aktiv_novbe_tap`-a bağlanmışdı. O funksiya saat aralığına baxır və 06:55-də açılan A növbəsini “23:00–07:00” yazır; E2 testi buna görə düşürdü. Nişan yenidən `novbe.aktiv_novbe_nisani`-yə bağlandı (növbənin başlama vaxtına ən yaxın növbə dəyişməsi). `shifts.aktiv_novbe_tap` artıq işlədilmir, T4 silə bilər.

## 6. T4 və T2 üçün qeydlər

**T4 (F1 API):**

1. **Mətnlə axtarış yoxdur.** Formada (“Göndər”dən əvvəl) təklif göstərmək üçün, məsələn, `POST /api/faults/similar` lazımdır: `{equipment_tag, description}` qəbul etsin, eyni namizədlər və eyni `find_similar_faults` ilə işləsin.
2. **Operator və laborant mənbə kartı çox vaxt aça bilmir.** E4-ün qaydası ilə operator yalnız öz bildirdiyini və postundakı qurğuları görür, ona görə başqa qurğudakı təklifə toxunanda kart “Bu nasazlığa baxmaq üçün səlahiyyət yoxdur” yazır. Panelin özündə təsvir, səbəb və həll var, amma keçidin hamı üçün işləməsi üçün bağlı nasazlıqları `nasazliq` oxu icazəsi olan hər kəs görməlidir. Bu, C2 qərarıdır.
3. `f1.yaml`-da `SimilarFault` sxemində `category` və `status` yoxdur, cavabda isə var; panel `category`-ni işlədir.
4. `oxsar.py`-də scikit-learn olmayanda çıxan mesajda artıq mətn vardı (“squir_html_directory”); düzəldildi.
5. README-nin F1 bölməsində scikit-learn-in quraşdırılması yalnız Windows üçün yazılıb. macOS üçün: `python3 -m pip install -r requirements.txt`.

**T2 (E7 nümunə məlumatı, `e7_numune_melumat.py`):**

1. **`[E7-NUMUNE]` markeri təsvirin içindədir** və bütün ekranlarda görünür: siyahıda, kartda, AI panelində. Demodan əvvəl nümunə sətirlərini başqa yolla tanıyın (məsələn, ayrıca id siyahısı ilə) və markeri təsvirdən çıxarın.
2. **Təsvirlər Azərbaycan hərfləri olmadan yazılıb.** AI bunu indi tutur, amma demoda düzgün yazılış daha yaxşı görünür.
3. **Komponent nasazlıq növünə uyğun deyil:** məsələn, #14-də konşda nasos sızmasına komponent kimi tezlik çeviricisi (FC01), #9-da reduktordan yağ sızmasına mühərrik (M01) yazılıb. Skript uyğun komponent tapmayanda istənilən komponenti götürür; E4 API-si belə nasazlığı qəbul etməzdi.
4. **Dayanma:** #6, #9, #14 və #16 “xətt dayanmayıb” kimi yazılıb, amma dəqiqə 9–12-dir. Ona görə kartın tarixçəsində “dayanma yox”, AI panelində isə “dayanma 11 dəq” görünür.
5. `numune_nasazliqlar.csv`-dəki qurğu kodları bazadakılara uyğun deyil (məsələn, `QOV-01`, bazada `Z02-QOV-01`) və bu fayl heç yerdə işlədilmir.

## 7. Necə yoxlamaq (macOS)

Virtual mühit varsa, əvvəlcə `source .venv/bin/activate`.

```zsh
python3 -m pip install -r requirements.txt       # scikit-learn
python3 -m unittest tests.test_f1_ekran tests.test_f1 -v
python3 -m unittest discover tests                # hamısı: 226 test
```

Əl ilə (baza sıfırdan, sonra 1 həftəlik nümunə məlumat):

```zsh
rm -f instance/zavod.db
SEED_PASSWORD='Sinaq2026' python3 seed.py
python3 e7_numune_melumat.py
python3 -m flask run --port 5001
```

1. `oper_a1` → Nasazlıqlar → “+ Yeni nasazlıq” → Z05 → Z05-KON-01 → Reduktor → “Səs, titrəmə” → təsvir: “Konş işləyəndə reduktordan güclü səs gəlir, korpus titrəyir” → Xətt dayanıb: “Hə” → Göndər. Kartda “Oxşar keçmiş nasazlıqlar”: birinci rafinatorun reduktoru (#13) görünür.
2. `mexanik_a` → Nasazlıqlar → həmin nasazlıq. Təkliflər “Qəbul et”-dən əvvəl görünür; təklifə toxunanda mənbə kart açılır.
3. `nov_reis_a` → istənilən bağlı nasazlıq, məsələn #1: təkliflərdə eyni konveyerin lent nasazlığı (#2) birinci gəlir.

Brauzerdə (Chrome, Playwright) yoxlanıb: yuxarıdakı axın (planşet və kompüter); əməliyyatdan sonra kart yenidən çəkiləndə API təkrar çağırılmır; mənbə kart öz təkliflərində özünü göstərmir; operator mənbə kartı aça bilməyəndə səhifə bunu deyir; boş və “scikit-learn yoxdur” halları. E2 və E4 axınları dəyişiklikdən sonra yenidən keçib. Səhifədə JavaScript xətası olmayıb.
