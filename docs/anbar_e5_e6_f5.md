# E5, E6, F5 · Anbar: qalıqlar, hərəkətlər, hesabat

**Vəziyyət:** hazır · 09.12. Tapşırıq xəritəsində üçü də T3-ündür; T3 kod yazmadığı üçün backend-i və ekranları T5 yazıb. Tələblər:

- **E5:** hərəkət cədvəli (mədaxil +, məxaric −, inventarizasiya düzəlişi ±); qalıq yalnız hərəkətlərin cəmidir, ayrıca saxlanmır; qalıqlar ekranında hissə, qalıq, min, rəf; minimumdan aşağı qırmızıdır.
- **E6:** məxaric nasazlıq kartından edilir və hissə nasazlığa bağlanır; qalıq minimumdan aşağı düşəndə anbardar və baş mühəndis xəbərdarlıq görür; mədaxil forması və hərəkət tarixçəsi var. Demo ssenarisinin 4–5-ci addımları brauzerdə keçir (bölmə 5).
- **F5:** sərfiyyat (hansı hissə, nə qədər, hansı qurğuya); sifariş siyahısı (minimumdan aşağılar, miqdar = max − qalıq) qalıqlarla üst-üstə düşür.

## 1. Ünvanlar və kim nə edir

| Ünvan | Eskiz | Kim | Nə edir |
|---|---|---|---|
| `/anbar` | EK07 | ANBARDAR, BAS_MUH, NOV_REIS, texniklər | qalıqlar, filtrlər, minimumdan aşağı xəbərdarlığı |
| `/anbar/hereket` | EK08 | texnik: Məxaric, Tarixçə · anbardar: Mədaxil, Düzəliş, Tarixçə · NOV_REIS, BAS_MUH: Tarixçə | hərəkət yazmaq və baxmaq |
| `/anbar/hesabat` | F5 | anbarı oxuyanlar; düymə ANBARDAR, BAS_MUH, NOV_REIS-də | sifariş siyahısı, sərfiyyat, çap |

- OPER, LABORANT və ADMIN-in anbarda hüququ yoxdur (C2 matrisi, `-`): səhifə və API 403 verir. Menyudakı “Anbar” bəndi marşrut olduğu üçün öz-özünə görünür.
- **Məxaric** yalnız texnikdir və yalnız qəbul edib “İşə başla” basdığı nasazlıq üçündür. Anbardar təsdiqləmir (qərar 3, C2 bölmə 5).
- **Mədaxil və düzəliş** yalnız anbardardır. Texniklərin anbarda “Y” hüququ yalnız məxaric üçündür (C2 bölmə 1).

## 2. Ekranlar

### 2.1 Qalıqlar (EK07)

![Anbar qalıqları](anbar_sekiller/anbar_01_qaliqlar.png)

- Sütunlar: kod, ad, kateqoriya, qalıq, vahid, min, max, rəf, vəziyyət. Vəziyyət: “Minimumdan aşağı” (qalıq < min, sətir qırmızı), “Minimumda” (qalıq = min), “Normal”. Minimumdan aşağılar siyahının başındadır.
- Filtrlər: kod və ya ad (Azərbaycan hərfləri olmadan da tapır: “yag” → “yağ”), kateqoriya, “Yalnız minimumdan aşağı”. Filtrlər ünvana yazılır, geri qayıdanda qalır.
- Koda basanda həmin hissənin hərəkət tarixçəsi açılır. Anbardarda “+ Mədaxil” və “İnventarizasiya düzəlişi” düymələri var.

### 2.2 Kartdan hissə götürmək (EK08, demo 4)

![Məxaric](anbar_sekiller/anbar_02_mexaric.png)

- Mexanik icradakı işin kartında “+ Ehtiyat hissə götür” basır. Forma nasazlığın nömrəsi və komponenti ilə açılır, bunlar dəyişmir.
- Komponentin əsas ehtiyat hissəsi (`components.ehtiyat_hisse_kodu`) təklif olunur, başqası da seçilə bilər. Seçimdə hər hissənin rəfi və qalığı görünür.
- “Qalıq: 2 → 1 · min 2”: sonrakı qalıq minimumdan aşağıdırsa, qırmızı xəbərdarlıq çıxır. Miqdar qalıqdan çoxdursa, “Məxaric et” bağlıdır.
- Sağda son hərəkətlər var (bu nasazlığınkılar vurğulanır) və “İki fərqli kod” izahı: komponent kodu yeri, ehtiyat hissə kodu malı göstərir.
- Texnik `/anbar/hereket`-i birbaşa açsa, icradakı işlərinin siyahısını görür.

### 2.3 Kartda işlədilən hissələr (EK06-B)

![Nasazlıq kartı](anbar_sekiller/anbar_03_kart.png)

- “İşlədilən ehtiyat hissələr”: hissə, miqdar, vaxt, kim götürüb və anbarda nə qalıb (minimumdan aşağıdırsa qırmızı).
- Siyahını anbarı oxuya bilənlər görür (texniklər, NOV_REIS, BAS_MUH). Operator və laborantın anbar hüququ yoxdur, onlarda kart görünmür. Hissə götürülməyibsə və istifadəçi götürə bilmirsə, kart göstərilmir.

### 2.4 Xəbərdarlıq (demo 5)

- Qalıq minimumdan aşağı düşəndə ANBARDAR və BAS_MUH başlıqdakı 🔔-də sayı görür. 🔔-ə basanda `/anbar?asagi=1` açılır: “N hissə minimumdan aşağıdır” və yalnız o hissələr.
- Xəbərdarlıq ayrıca yazılmır: qalığa baxır. Mədaxildən sonra qalıq bərpa olunanda öz-özünə yox olur.
- Mexanik məxaric edəndə mesajda yazılır: “Minimumdan aşağıdır: anbardar və baş mühəndis xəbərdar edildi.”

### 2.5 Mədaxil, düzəliş, tarixçə

![Hissənin tarixçəsi](anbar_sekiller/anbar_04_tarixce.png)

- **Mədaxil:** hissə, miqdar, sənəd və ya təchizatçı qeydi (məcburi). Qalığın max-dan çox olacağı da yazılır.
- **Düzəliş:** sistemdəki say, faktiki say, fərq, səbəb (məcburi). Fərqi server hesablayır. Bu arada qalıq dəyişibsə (məsələn, gecə məxaric edilib), yazılmır və “yenidən baxın” deyir. Köhnə hərəkət silinmir və dəyişmir.
- **Tarixçə:** vaxt, hissə, növ, miqdar (+/−), nasazlıq və onun komponenti, kim, qeyd. Filtrlər: hissə, növ, başlanğıc və son vaxt. Anbardarda “Gecə məxarici” düyməsi var (dünən 15:00 – bu gün 07:00): səhər yoxlaması üçündür (C2 bölmə 5.6).
- Anbardar üçün nasazlıq nömrəsi adi mətndir, çünki onun nasazlıq modulu yoxdur; yanında komponent yazılır (C2 bölmə 8.4). Başqalarında nömrə karta keçiddir.

### 2.6 Hesabat (F5)

![Hesabat](anbar_sekiller/anbar_05_hesabat.png)

- **Sifariş siyahısı:** qalığı minimumdan aşağı olan hissələr, sifariş = max − qalıq, vahidlərə görə cəm. Bu, EK07-dəki “Minimumdan aşağı” hissələrlə eyni siyahıdır və eyni sorğudan gəlir.
- **Sərfiyyat:** seçilən dövrdə (defolt — son 30 gün) hər hissədən nə qədər məxaric edilib və hansı qurğulara. Düzəliş sərfiyyat sayılmır.
- “Çap et” — başlıq, menyu və düymələr çapda görünmür.

## 3. API (`app/stock.py`)

OpenAPI: `docs/openapi/anbar.yaml`, Swagger-də “Stock”. Cavab zərfi E1/E4 ilə eynidir. POST sorğularında `X-CSRF-Token` (`GET /api/stock/csrf`).

| Metod və ünvan | Kim | Nə edir |
|---|---|---|
| `GET /api/stock/parts` | anbarı oxuyanlar | hissələr və qalıqlar; `q`, `category`, `code`, `state=below_min\|at_min\|normal` |
| `GET /api/stock/moves` | anbarı oxuyanlar | tarixçə; `part_code`, `type`, `fault_id`, `since`, `until`, `limit`, `offset` |
| `POST /api/stock/issue` | texnik | `{fault_id, part_code, quantity, note?}` → `below_min` |
| `POST /api/stock/receipt` | ANBARDAR | `{part_code, quantity, note}` |
| `POST /api/stock/adjustment` | ANBARDAR | `{part_code, actual_quantity, system_quantity?, reason}` |
| `GET /api/stock/orders` | anbarı oxuyanlar | sifariş siyahısı, `order_quantity = max − balance` |
| `GET /api/stock/consumption` | anbarı oxuyanlar | sərfiyyat; `since`, `until` (YYYY-MM-DD) |

Xəta kodları: `FAULT_NOT_IN_PROGRESS` və `INSUFFICIENT_STOCK` (409, məxaric), `STOCK_CHANGED` (409, düzəliş), `NO_DIFFERENCE` (400), `PART_NOT_FOUND` və `FAULT_NOT_FOUND` (404), `FORBIDDEN` (403, məsələn, başqa texnik və ya anbardar məxaric edəndə). Məxaric və düzəliş `BEGIN IMMEDIATE` ilə yazılır: iki texnik son hissəni eyni anda götürə bilməz. Hərəkəti dəyişən və ya silən endpoint yoxdur.

## 4. Fayllar

| Fayl | Nə var |
|---|---|
| `app/stock.py` | anbar API-si (yeni) |
| `app/anbar.py` | 3 səhifə, 🔔 üçün say və ünvan (yeni) |
| `app/templates/anbar/ekran.html` | üç ekranın şablonu (yeni) |
| `app/static/js/anbar.js`, `app/static/css/anbar.css` | ekranlar (yeni) |
| `docs/openapi/anbar.yaml` | OpenAPI (yeni) |
| `tests/test_anbar.py` | 19 test (yeni) |
| `app/__init__.py` | iki blueprint və 🔔 qoşulub |
| `app/sablon.py` | `qos()` 🔔-in ünvanını da qəbul edir (C7) |
| `app/nasazliq.py`, `app/static/js/nasazliq.js`, `app/static/css/nasazliq.css` | kartda “İşlədilən ehtiyat hissələr” |
| `app/shifts.py` | Swagger siyahısına `anbar.yaml` (T4-ün faylı, bir sətir) |
| `tests/test_e4_ekranlar.py` | test bazası təmizlənəndə ilkin qalıqlar qalır |
| `docs/e4_nasazliq_ekranlari.md` | kartdakı yeni hissə qeyd olunub |

## 5. Necə yoxlamaq (macOS)

```zsh
python3 -m unittest tests.test_anbar -v     # 19 test
python3 -m unittest discover tests          # hamısı: 245 test
```

Əl ilə (baza sıfırdan, E7-siz: başlanğıcda heç bir hissə minimumdan aşağı deyil):

```zsh
rm -f instance/zavod.db
SEED_PASSWORD='Sinaq2026' python3 seed.py
python3 -m flask run --port 5002
```

1. `oper_a1` → Nasazlıqlar → “+ Yeni nasazlıq” → Z05 → Z05-KON-01 → Reduktor → “Səs, titrəmə” → təsvir → “Hə” → Göndər.
2. `mexanik_a` → nasazlıq → “Qəbul et” → “İşə başla” → “+ Ehtiyat hissə götür” → hissə: `SP-RUL-0003 · Rulman 6205-2RS` → miqdar 1. Görünməlidir: “2 → 1 · min 2” və qırmızı xəbərdarlıq → “Məxaric et” → “← Nasazlıq #…-ə qayıt”: kartda “Anbarda 1 qaldı, min 2”.
3. `anbardar1` → 🔔-də 1 → 🔔 → Rulman qırmızı → “Hərəkət tarixçəsi”: məxaric sətrində nasazlıq nömrəsi və `Z05-KON-01-GB01` → “Mədaxil”: Rulman, 4, “qaimə № 1245” → 🔔 sıfırlanır.
4. `anbardar1` → “Düzəliş” → `SP-FLT-0001`: faktiki 3 (sistemdə 5), səbəb → “Düzəlişi yaz”.
5. `bas_muh1` → 🔔-də 1 → Anbar → Hesabat: sifarişdə `SP-FLT-0001` (3, max 10 → 7), sərfiyyatda Rulman → Z05-KON-01, 1 ədəd.

E7 nümunə məlumatı ilə də işləyir (`python3 e7_numune_melumat.py`): onda başlanğıcda 2 hissə minimumdan aşağıdır və tarixçədə 5 məxaric var.

Brauzerdə (Chrome, Playwright) yoxlanıb: yuxarıdakı axın; miqdar qalıqdan çox olanda düymənin bağlı olması; “Daha çox”; hissənin tarixçəsi; E7 bazasında dörd rolun bütün anbar səhifələri; E2, E4 və F1 axınları yenidən. Səhifədə JavaScript xətası olmayıb, serverdə 400/409/500 cavabı olmayıb.

## 6. Qərarlar

- **Qalıq yalnız hərəkətlərdəndir** (`stock_balances` görünüşü, C6). Ayrıca qalıq sütunu, hərəkəti dəyişən və silən endpoint yoxdur.
- **Minimumdan aşağı = qalıq < min.** Qalıq min-ə bərabərdirsə, “Minimumda” yazılır, xəbərdarlıq yoxdur (EK07). Diqqət: seed-dən sonra 23 hissə düz minimumdadır; onlardan bir ədəd götürmək xəbərdarlıq yaradır.
- **Xəbərdarlıq qalığa baxır, ayrıca cədvəl yoxdur.** F2 (T4, qayda əsaslı xəbərdarlıqlar) yazılanda eyni 🔔-ə qoşula bilər: `anbar.xeberdarliq_sayi` və `stock.minimumdan_asagi`.
- **Anbardarda “Məxaric” sekməsi yoxdur.** Eskizdə “bütün sekmələr” yazılıb, amma məxaric nasazlığa bağlanır və anbardarın nasazlıq modulu yoxdur.
- **Mədaxildə sənəd qeydi məcburidir** (ən azı 3 simvol), düzəlişdə səbəb (ən azı 5 simvol).
- **“Son hərəkətlər”də ilkin qalıqlar göstərilmir** (seed-in bir dəfəlik idxalı); tarixçədə “İlkin qalıq” kimi var.

## 7. Qrup üçün qeydlər

- **T3:** bu tapşırıqlar sizin adınızadır. Baxın: min/max dəyərləri (`12_ehtiyat_hisseler.csv`, “fərziyyə”) xəbərdarlığı birbaşa idarə edir.
- **T4:** `app/shifts.py`-də Swagger siyahısına bir sətir, `app/__init__.py`-də iki blueprint əlavə olunub. F2-nin “qalıq minimumdan aşağı” qaydası üçün `stock.minimumdan_asagi()` hazırdır.
- **T1 (F4, idarə paneli):** anbar xəbərdarlıqları üçün `GET /api/stock/orders` və ya `GET /api/stock/parts?state=below_min`.
- **T2 (E7):** E7 skriptində məxaric edilən hissə nasazlığın komponentinə uyğun deyil: hissələr əlifba sırası ilə götürülür. Məsələn, qovurma mühərrikinin nasazlığına CIP yuyucu maddə yazılıb, ona görə sərfiyyat hesabatında qəribə cütlər görünür. Komponentin `ehtiyat_hisse_kodu`-nu götürmək olar.
