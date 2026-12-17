# 08. Kadr hesabı və növbə rejimini əsaslandırma (C3)

## 1. İlkin verilənlər və mənbələr
- **Növbə operator postları (`06_postlar.csv`):**
  - `P01` (Qəbul, təmizləmə və qovurma postu): **1** `OPER`
  - `P02` (Çatlatma və qabığın ayrılması postu): **1** `OPER`
  - `P03` (Dozalama, üyütmə və rafina postu): **1** `OPER`
  - `P04` (Konşlama postu): **1** `OPER`
  - `P05` (Temperləmə və qəlibləmə postu): **1** `OPER`
  - `P06` (Qablaşdırma postu): **2** `OPER` (1 nəfər bükücü/qutulama/konveyer, 1 nəfər palet/Z09/Z11)
  - **Postlar üzrə cəmi operator (1 növbədə):** `1 + 1 + 1 + 1 + 1 + 2 = 7 nəfər` (`OPER`) *(mənbə: `06_postlar.csv`, hesabladıq)*
- **Gündüz postu (`06_postlar.csv`):**
  - `P07` (Ehtiyat hissə anbarı postu, `Z12`, yalnız `07:00–15:00`): **1** `ANBARDAR` (`06_postlar.csv`-də 3 növbəlik hər-növbədə-operator qaydası şamil edilmir).
- **Növbə rejimi (`03_novbe_rejimi.md` / B2 qərarı):**
  - Fasiləsiz **24/7** iş rejimi, **3 növbə × 8 saat** (Növbə 1: `07:00–15:00`, Növbə 2: `15:00–23:00`, Növbə 3: `23:00–07:00`). Səbəb: `03_novbe_rejimi.md` (B2) üzrə fasiləsiz istehsal, konşlama və istilik/soyutma proseslərinin idarə olunması.
- **Z14 utilit qurğularının texnik obxodu:**
  - Növbəli texniklər (`MEXANIK`, `ELEKTRIK`, `AVTOMAT`) öz profilləri üzrə `Z14` utilit qurğularının (isti su, soyuducu, kompressor və s.) növbəlik baxış və nasazlıq xidmətini ayrıca ştat artırmadan növbə daxilində icra edirlər (`fərziyyə` — əlavə ştat tələb etmir).

---

## 2. Addım-addım kadr hesabı

### Addım 1: Bir növbədə lazım olan adam sayı
- Postlardakı proses operatorları (`OPER`): **7 nəfər** *(mənbə: `06_postlar.csv`, hesabladıq)*
- Növbə rəisi (`NOV_REIS`): **1 nəfər / növbə** *(`fərziyyə` — növbə təhvili, çeklist nəzarəti və açıq məsələlərin idarəsi üçün)*
- Növbəli texniki heyət (B2 üzrə hər növbədə 3 nəfər): **1 `ELEKTRIK` + 1 `AVTOMAT` + 1 `MEXANIK` = 3 nəfər / növbə** *(mənbə: `03_vezifeler.csv` / B2, hesabladıq)*
- **Bir növbədə cəmi heyət:**
  `7 + 1 + 3 = 11 nəfər / növbə` *(hesabladıq; operatorlar ayrıca 7 nəfərdir)*

### Addım 2: Briqada sayı və Əmək Məcəlləsi norması
- Həftəlik ümumi iş fondu (24/7): `24 saat × 7 gün = 168 saat/həftə` *(hesabladıq)*
- Azərbaycan Respublikası Əmək Məcəlləsinə (maddə 89 və 95) əsasən normal həftəlik iş vaxtı **40 saat/həftə** təşkil edir (növbəli işdə cəmlənmiş iş vaxtı uçotu tətbiq edilməklə orta həftəlik norma 40 saatdan çox olmamalıdır).
- Tələb olunan minimal briqada sayı:
  `168 / 40 = 4.2` → yuxarı yuvarlaqlaşdırıldıqda **5 briqada** (`A`, `B`, `C`, `D`, `E`) *(hesabladıq)*
- **5 briqada ilə iş saatının yoxlanışı:**
  - Aşağıdakı aylıq qrafikdə hər briqada **1 gün Növbə 1 (07:00–15:00), 1 gün Növbə 2 (15:00–23:00), 1 gün Növbə 3 (23:00–07:00) və 2 gün istirahət** (`1-1-1 + 2 istirahət`, 5 günlük dövr) ardıcıllığı ilə işləyir.
  - 5 günlük dövrdə `3 × 8 = 24 saat` işlənilir; orta həftəlik iş vaxtı:
    `24 / 5 × 7 = 33.6 saat/həftə` *(hesabladıq)*.
  - Bu göstərici **40 saat/həftə** normasından aşağıdır və məzuniyyət/əvəzləmə üçün təhlükəsiz ehtiyat yaradır.

### Addım 3: Növbəli heyət
- **Yalnız növbəli operatorlar (`OPER`):** `7 × 5 = 35 nəfər` *(hesabladıq)*
- **Bütün növbəli heyət (`OPER` + `NOV_REIS` + 3 texnik):** `11 × 5 = 55 nəfər` *(hesabladıq)*

### Addım 4: Ehtiyat kadr (məzuniyyət, xəstəlik, təlim)
- Ehtiyat əmsalı: **15%** *(`fərziyyə` — xəstəlik, məzuniyyət və təlim boşluqlarını örtmək üçün)*
- **Operatorlar üzrə ehtiyat:** `35 × 0.15 = 5.25` → **6 nəfər** *(hesabladıq)*
- **Ümumi növbəli heyət (55 nəfər) üzrə ehtiyat:** `55 × 0.15 = 8.25` → **9 nəfər** *(hesabladıq)*

### Addım 5: Gündüz heyəti (B2 / `03_vezifeler.csv` əsasında)
- Baş mühəndis (`BAS_MUH`): **1 nəfər** *(`fərziyyə` / B2)*
- Anbardar (`ANBARDAR`, `P07` və anbar əməliyyatları): **2 nəfər** *(`fərziyyə` / B2)*
- Laborant (`LABORANT`): **2 nəfər** *(`fərziyyə` / B2)*
- Sistem administratoru (`ADMIN`): **2 nəfər** *(`fərziyyə` / B2)*
- **Gündüz heyəti cəmi:** `1 + 2 + 2 + 2 = 7 nəfər` *(hesabladıq)*

### Addım 6: Yekun cəm
- **Yalnız proses operatorları (`OPER` + 15% ehtiyat):** `35 + 6 = 41 nəfər` *(hesabladıq)*
- **Növbəli heyət (`55`) + ehtiyat (`9`) + gündüz heyəti (`7`):**
  `55 + 9 + 7 = 71 nəfər` *(hesabladıq)*

---

## 3. 1 aylıq növbə qrafiki (30 gün, 5 briqada: `A`, `B`, `C`, `D`, `E`)

Aşağıdakı cədvəl **1–30-cu günləri** fasiləsiz örtür: hər gün **3 növbənin** (`N1: 07:00–15:00`, `N2: 15:00–23:00`, `N3: 23:00–07:00`) hər birində **1 briqada** işləyir (`A → B → C → D → E` dövri sürüşmə ilə). Hər 5 günlük dövrdə hər briqada 3 növbə işləyir və 2 gün istirahət/ehtiyatda qalır (`1-1-1 + 2 istirahət`).

| Gün | Növbə 1 (`07:00–15:00`) | Növbə 2 (`15:00–23:00`) | Növbə 3 (`23:00–07:00`) | İstirahət / Ehtiyat |
| :--- | :---: | :---: | :---: | :---: |
| **Gün 01** | A | B | C | D, E |
| **Gün 02** | E | A | B | C, D |
| **Gün 03** | D | E | A | B, C |
| **Gün 04** | C | D | E | A, B |
| **Gün 05** | B | C | D | E, A |
| **Gün 06** | A | B | C | D, E |
| **Gün 07** | E | A | B | C, D |
| **Gün 08** | D | E | A | B, C |
| **Gün 09** | C | D | E | A, B |
| **Gün 10** | B | C | D | E, A |
| **Gün 11** | A | B | C | D, E |
| **Gün 12** | E | A | B | C, D |
| **Gün 13** | D | E | A | B, C |
| **Gün 14** | C | D | E | A, B |
| **Gün 15** | B | C | D | E, A |
| **Gün 16** | A | B | C | D, E |
| **Gün 17** | E | A | B | C, D |
| **Gün 18** | D | E | A | B, C |
| **Gün 19** | C | D | E | A, B |
| **Gün 20** | B | C | D | E, A |
| **Gün 21** | A | B | C | D, E |
| **Gün 22** | E | A | B | C, D |
| **Gün 23** | D | E | A | B, C |
| **Gün 24** | C | D | E | A, B |
| **Gün 25** | B | C | D | E, A |
| **Gün 26** | A | B | C | D, E |
| **Gün 27** | E | A | B | C, D |
| **Gün 28** | D | E | A | B, C |
| **Gün 29** | C | D | E | A, B |
| **Gün 30** | B | C | D | E, A |

*(Qeyd: Ay **31 gün** olarsa, **Gün 31** üçün `A | B | C` sətrini əlavə etməklə ay boşluqsuz tamamlanır.)*
