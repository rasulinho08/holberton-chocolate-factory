# KakaoOS — Ağıllı şokolad zavodu platforması

> Holberton Chocolate Factory · Flask əsaslı daxili idarəetmə platforması: növbə, nasazlıq, anbar, analitika — **AI ilə**.

## ✨ Yeniliklər (KakaoOS buraxılışı)

| Funksiya | Harada | Nə edir |
|---|---|---|
| 📺 **Canlı Rəqəmsal Əkiz (TV rejimi)** | `/tv` (yuxarıda "Canlı TV") | İstehsal xəttini (Z01 → Z18) canlı göstərir: şokolad borularla axır, dayanan zona qırmızı yanır, axın kəsilir, səsli elan verilir. Sexdəki böyük ekran üçündür. `F` tam ekran, `S` səs, `D` dayanma simulyasiyası (bazaya yazmır) |
| 🎙 **Səslə nasazlıq bildirişi** | Nasazlıqlar → "Səslə bildir", ana səhifə, ⌘K | Operator danışır (az-AZ), AI qurğunu, komponenti, nasazlıq növünü, kimə gedəcəyini və dayanmanı tapır, formu doldurur. Operator yoxlayıb "Göndər"ə basır |
| 📷 **Fotoyla nasazlıq bildirişi** | Nasazlıqlar → "Fotoyla bildir" | Qurğunun şəklini çəkir, Gemini Vision nə gördüyünü yazır və formu doldurur (`GEMINI_API_KEY` lazımdır) |
| 🔮 **Proqnozlaşdırıcı texniki xidmət** | İdarə paneli, ana səhifə, TV | Hər qurğu üçün MTBF, "növbəti nasazlığa ~N gün", 7 günlük ehtimal (`1 − e^(−7/MTBF)`), risk skoru və ehtiyat hissəsinin anbarda olub-olmaması |
| ⌘K **Komanda paneli** | `Ctrl+K` və ya `/` | Səhifələr, qurğular, zonalar, ehtiyat hissələri, nasazlıq #ID axtarışı + "AI-dan soruş" |
| 🌓 **Dark mode + yeni brend** | Yuxarı sağda ☀/🌙 | Şokolad–karamel palitrası, yeni loqo, animasiyalar |
| 🗣 **Səsli AI köməkçi** | AI Köməkçi → 🎙 | Səslə sual verirsən, cavabı səsli oxuyur; hansı modelin cavab verdiyi göstərilir (Gemini / Lokal SQL) |
| 📊 İstehsal qrafiki | `/monitor/production` | Tünd / südlü / ağ şokolad üzrə yığılmış sütun qrafiki (əvvəl boş yer idi) |

### Düzəldilən xətalar
- `ai/llm.py`: Anthropic cavabı alındıqdan sonra kod OpenAI-yə də sorğu göndərib cavabı üstələyirdi (`if` → `elif`). AI faktiki işləmirdi.
- Gemini provayderi əlavə olundu (mətn + şəkil, JSON rejimi).
- AI chat-ə canlı kontekst əlavə olundu: açıq nasazlıqlar, xəbərdarlıqlar, aşağı qalıqlar.
- Analitika səhifələrində tarix filtrlərinin dağınıq görünüşü düzəldildi.
- `app.models.init_db` köhnə testlər üçün geri qaytarıldı.

### Gemini qoşmaq (2 dəqiqə)
```bash
# macOS / Linux
export GEMINI_API_KEY="AIza..."
# Windows PowerShell
$env:GEMINI_API_KEY="AIza..."
python -m flask --app app run
```
Açar yoxdursa hər şey yenə işləyir: AI chat lokal SQL ilə, səsli bildiriş lokal açar-söz analizi ilə cavab verir. Yalnız foto analizi üçün açar mütləqdir.
> Səs tanıma (Web Speech API) Chrome/Edge-də `localhost` və ya `https` üzərində işləyir.

---

## Layihə haqqında

- **Ad:** Şokolad zavodu platforması (Holberton Chocolate Factory)
- **Məqsəd:** Növbə, nasazlıq, anbar və struktur məlumatlarını rol əsaslı idarə etmək üçün veb platforma hazırlamaq.
- **Texnologiyalar:** Python 3, Flask, Flask-Login, python-dotenv, SQLite (`sqlite3`), HTML/CSS/Jinja2.
- **Hazırda işlək funksiyalar:**
  - Ana səhifə (`/`)
  - Giriş (`/login`) və çıxış (`/logout`, POST + CSRF)
  - Rol əsaslı sessiya və səlahiyyət yoxlaması
  - İnteraktiv zavod planı (`/plan`) — zona/qurğu/post məlumatları
  - Struktur modulu (`/struktur`) — zona, qurğu, komponent, texniki atributlar və ehtiyat hissəsi məlumatları, axtarış
  - CSV-dən SQLite bazasının yaradılması/yenilənməsi (`seed.py`)
  - Lokal parol idarəetməsi (`manage.py`)

**Qeyd:** E1/E2/E4/E5/E6/F/G mərhələlərinin funksiyaları hələ tamamlanmayıb. Hazır olmayan modullar menyuda müvəqqəti gizlədilir; marşrutları implementasiya olunduqda menyuda avtomatik görünəcək.

## Layihə strukturu (aktual)

```text
.
├── app/                    # Flask tətbiqi
│   ├── __init__.py         # App factory, LoginManager, blueprint-lər
│   ├── auth.py             # Login/logout, CSRF, təhlükəsiz yönləndirmə
│   ├── models.py           # SQLite sxemi və bağlantı
│   ├── plan.py             # /plan marşrutu
│   ├── sablon.py           # Rol menyusu və şablon konteksti
│   ├── selahiyyet.py       # Səlahiyyət matrisi və dekorator
│   ├── struktur.py         # /struktur marşrutu
│   ├── static/             # CSS və statik fayllar
│   └── templates/          # Jinja2 şablonları
├── docs/                   # CSV məlumatları, razılaşma və sənədlər
├── instance/               # Lokal SQLite baza (Git-də saxlanmır)
├── tests/                  # Avtomatlaşdırılmış testlər
├── manage.py               # Lokal parol idarəetmə aləti
├── seed.py                 # CSV -> SQLite seed/import
├── requirements.txt        # Python asılılıqları
└── README.md
```

## 1. Windows üçün quraşdırma (PowerShell)

> Virtual mühit hər kompüterdə ayrıca yaradılmalıdır. macOS/Linux-da yaradılmış `.venv` Windows-da istifadə olunmamalıdır. `.venv` qovluğu GitHub-a və paylaşılan layihə arxivinə daxil edilməməlidir.

Layihə qovluğuna keçin:

```powershell
cd holberton-chocolate-factory
```

Virtual mühit yaradın və aktivləşdirin:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

PowerShell aktivləşdirmə məhdudiyyəti (execution policy) varsa, aktivləşdirmə olmadan virtual mühitin Python-u ilə davam edin:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Bu halda aşağıdakı bütün `python ...` əmrlərini `.\.venv\Scripts\python.exe ...` şəklində icra edin.

## 2. macOS və Linux üçün quraşdırma

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

## 3. Verilənlər bazasının ilkin yaradılması (əsas üsul)

Layihə ilk dəfə işə salınarkən **Flask serverindən əvvəl** `seed.py` icra edilməlidir.

### Windows PowerShell

```powershell
$env:SEED_PASSWORD="123456"
python seed.py
```

Virtual mühit aktiv deyilsə:

```powershell
$env:SEED_PASSWORD="123456"
.\.venv\Scripts\python.exe seed.py
```

### macOS / Linux

```bash
SEED_PASSWORD="123456" python seed.py
```

### Bu addım nə edir?

- `seed.py` `docs/*.csv` fayllarını oxuyur.
- SQLite bazasını (`instance/zavod.db`, və ya `ZAVOD_DB` mühit dəyişəni ilə göstərilən yolu) yaradır.
- Lazımi cədvəlləri və `stock_balances` görünüşünü (view) yaradır.
- CSV məlumatlarını bazaya idxal edir.
- `SEED_PASSWORD` **yalnız yeni yaradılan** test istifadəçiləri üçün ilkin parol təyin edir.
- `123456` yalnız lokal test məqsədli nümunədir; real mühitdə güclü parol seçin.
- Parollar bazada açıq mətn kimi saxlanmır, yalnız hash formasında saxlanılır.

### Vacib qeydlər

- İlk quraşdırma üçün ayrıca `manage.py` əməliyyatı məcburi deyil.
- `SEED_PASSWORD` ilə seed icra edildikdən sonra yeni yaradılan test istifadəçiləri həmin parolla giriş edə bilməlidir.
- **Təkrar `python seed.py` icrası mövcud istifadəçilərin parollarını avtomatik dəyişmir.** Standart rejim mövcud məlumatları qoruyur, yalnız çatışmayan sətirləri əlavə edir.
- `seed.py` mövcud sxemin uyğunluğunu yoxlayır; köhnə/uyğunsuz sxemdə xəta verib `--reset` tələb edə bilər.
- Açıq parol konsola, fayla və ya Git-ə yazılmır.

## 4. Mövcud istifadəçilərin parollarının dəyişdirilməsi

Əgər baza əvvəldən yaradılıbsa və test istifadəçi parolları məlum deyilsə, yalnız CSV-dəki test hesabları üçün parolları yeniləyin:

```powershell
python manage.py --reset-test-passwords
```

Virtual mühit aktiv deyilsə:

```powershell
.\.venv\Scripts\python.exe manage.py --reset-test-passwords
```

Bu əməliyyat:

- Yalnız `docs/13_istifadeciler.csv` faylındakı test hesablarına tətbiq olunur.
- Davam etməzdən əvvəl təsdiq tələb edir.
- Əməliyyatdan əvvəl baza ehtiyat nüsxəsini (`instance/backups/` altında) yaradır.
- Yeni parolu interaktiv şəkildə soruşur (parol ekranda göstərilmir).
- Parolları açıq mətn kimi saxlamır; yalnız hash yenilənir.

Ayrıca bir istifadəçinin parolunu dəyişmək üçün:

```powershell
python manage.py --set-password LOGIN
```

Bu üsul ilkin quraşdırmanın məcburi hissəsi deyil; mövcud hesablar üçün alternativ parol idarəetmə üsuludur.

## 5. Test istifadəçiləri

Test istifadəçiləri `docs/13_istifadeciler.csv` faylından götürülür. Cari siyahı:

| Login | Ad | Vəzifə/rol | Briqada |
|---|---|---|---|
| `admin1` | Aysel Quliyeva | ADMIN (Sistem administratoru) | gunduz |
| `anb_a` | Orxan Məmmədli | ANBARDAR (Anbardar) | A |
| `anb_b` | Səbinə Əliyeva | ANBARDAR (Anbardar) | B |
| `anb_c` | Ramil Vəliyev | ANBARDAR (Anbardar) | C |
| `anb_d` | Nərgiz Qasımova | ANBARDAR (Anbardar) | D |
| `avt_a` | Elşən Rəsulov | AVTOMAT (Avtomatika (KİP) mühəndisi) | A |
| `avt_b` | Kəmalə Hüseynova | AVTOMAT (Avtomatika (KİP) mühəndisi) | B |
| `avt_c` | Tofiq Əhmədov | AVTOMAT (Avtomatika (KİP) mühəndisi) | C |
| `avt_d` | Gülnarə İsmayılova | AVTOMAT (Avtomatika (KİP) mühəndisi) | D |
| `elek_a` | Rəşad Məlikov | ELEKTRIK (Elektrik) | A |
| `elek_b` | Zəhra Həsənova | ELEKTRIK (Elektrik) | B |
| `elek_c` | Vüqar Süleymanov | ELEKTRIK (Elektrik) | C |
| `elek_d` | Aytən Əliyeva | ELEKTRIK (Elektrik) | D |
| `lab_a` | Nigar Babayeva | LABORANT (Laborant) | A |
| `mex_a` | Fərid Kərimov | MEXANIK (Mexanik) | A |
| `mex_b` | Lalə Rzayeva | MEXANIK (Mexanik) | B |
| `mex_c` | Samir Orucov | MEXANIK (Mexanik) | C |
| `mex_d` | Sevinc Mustafayeva | MEXANIK (Mexanik) | D |
| `murad` | Murad Əliyev | BAS_MUH (Baş mühəndis) | gunduz |
| `oper_a1` | Elvin Həsənov | OPER (Proses operatoru) | A |
| `oper_a2` | Aysel Məmmədova | OPER (Proses operatoru) | A |
| `oper_b1` | Nihad Quliyev | OPER (Proses operatoru) | B |
| `oper_c1` | Rauf İbrahimov | OPER (Proses operatoru) | C |
| `reis_a` | Tural Hüseynov | NOV_REIS (Növbə rəisi) | A |

İstifadəçilərin faktiki parolları və parol hash-ləri README-də göstərilmir. İlk quraşdırmada login CSV siyahısından, parol isə `SEED_PASSWORD` üçün təyin etdiyiniz dəyərdən istifadə olunur.

## 6. Flask serverinin başladılması

### Windows PowerShell

```powershell
python -m flask run
```

Virtual mühit aktiv deyilsə:

```powershell
.\.venv\Scripts\python.exe -m flask run
```

### macOS / Linux

```bash
python -m flask run
```

Brauzer ünvanı:

- Ana səhifə: `http://127.0.0.1:5000`
- Giriş səhifəsi: `http://127.0.0.1:5000/login`

Serveri dayandırmaq üçün terminalda `Ctrl+C` istifadə edin.

## 7. Hazırda işlək olan səhifələr

Aktual işlək marşrutlar:

| URL | Metod | Təsvir |
|---|---|---|
| `/` | GET | Ana səhifə |
| `/login` | GET, POST | Giriş |
| `/logout` | POST | Çıxış (CSRF ilə) |
| `/plan` | GET | İnteraktiv zavod planı |
| `/struktur` | GET | Struktur modulu |

### Struktur modulu (`/struktur`)

- Zonalara, qurğulara və komponentlərə baxış.
- Qısaldılmış kodlarla axtarış.
- Hər komponent üçün texniki atributlar və əlaqəli ehtiyat hissəsi məlumatları.
- İcazəli rollar səlahiyyət matrisi ilə idarə olunur.

Hazır olmayan modulların menyu keçidləri (məsələn, növbə, nasazlıq, anbar, jurnal, idarə paneli, istifadəçilər) müvəqqəti gizlədilir. Bu, 404 səhifələrinin qarşısını almaq üçündür; backend səlahiyyət yoxlamasını əvəz etmir.

## 8. Avtomatlaşdırılmış testlər

```powershell
python -m unittest discover -s tests -v
```

Virtual mühit aktiv deyilsə:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Qeyd:

- `tests/test_d4.py` testləri ayrı müvəqqəti SQLite bazasında işləyir; əsas `instance/zavod.db` faylına toxunmur.
- `tests/test_plan.py` plan modulu üçün Flask test klientindən istifadə edir.
- Testləri işə salmazdan əvvəl əsas bazaya təsir etməməsi üçün test kodunun müvəqqəti DB yaratdığını yoxlamaq yaxşı təcrübədir; bu repoda D4 testləri bu qaydanı tətbiq edir.

## 9. Verilənlər bazasının sıfırlanması və ehtiyat nüsxə

Standart quraşdırmada reset tələb olunmur. Gündəlik istifadə üçün `python seed.py` kifayətdir.

Bazanı tam sıfırlamaq yalnız ehtiyac olduqda:

```powershell
python seed.py --reset
```

Bu əməliyyat:

- Mövcud C6 cədvəllərini silib yenidən yaradır (yalnız layihənin öz sxem obyektlərinə toxunur).
- Əməliyyatdan əvvəl açıq təsdiq tələb edir.
- Reset-dən əvvəl mövcud bazanın ehtiyat nüsxəsini yaradır.

Ehtiyat nüsxələr faktiki olaraq baza faylının yanındakı `backups/` qovluğunda saxlanılır (məsələn, `instance/backups/`).

## 10. Windows problemlərinin həlli

### PowerShell skript aktivləşdirmə problemi

Əgər `.venv` aktivləşdirilməsi bloklanırsa, virtual mühitin Python faylını birbaşa istifadə edin:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe seed.py
.\.venv\Scripts\python.exe -m flask run
```

### `python` və ya `py` tanınmır

- Python quraşdırıldığını və PATH-ə əlavə olunduğunu yoxlayın.
- Windows-da `py -3` və ya tam Python yolu ilə yoxlayın.

### Terminalda Azərbaycan hərfləri düzgün görünmür

Proqram UTF-8 ilə işləyir. Windows konsolunda çıxışın düzgün görünməsi üçün lazım olduqda:

```powershell
$env:PYTHONIOENCODING="utf-8"
```

Bu parametr seed çıxışında və digər konsol mesajlarında Unicode simvolların göstərilməsinə kömək edir.

## 11. E1 Növbə modulu (backend API)

Bu mərhələdə E1 yalnız backend/API kimi hazırlanıb. E2 frontend (HTML ekranlar) bu tapşırığın hissəsi deyil.

### Faktiki endpointlər

- GET /api/shifts/csrf - login sessiyası üçün CSRF token
- GET /api/shifts/current - cari növbə
- POST /api/shifts/open - ilk/cari növbəni açmaq (NOV_REIS)
- GET /api/shifts/posts - postlar və vəziyyət
- POST /api/shifts/posts/select - post seçimi
- GET /api/shifts/checklists/{post_code} - post çeklisti
- POST /api/shifts/checklists/{post_code} - çeklist cavablarını saxlamaq
- POST /api/shifts/posts/{post_code}/accept - post qəbulu
- GET /api/shifts/status - postların vəziyyəti
- GET /api/shifts/pending-review - baxılmalı problemlər
- POST /api/shifts/checklists/{check_id}/review - NOV_REIS baxıldı qeydi
- GET /api/shifts/handover - təhvil məlumatları
- POST /api/shifts/handover/draft - təhvil qaralaması
- POST /api/shifts/handover/submit - təhvil vermək
- POST /api/shifts/handover/accept - təhvili qəbul etmək və yeni növbə açmaq
- GET /api/shifts/history - növbə tarixçəsi
- GET /api/shifts/{shift_id} - konkret növbə

### Swagger/OpenAPI

- Swagger UI: http://127.0.0.1:5000/swagger
- OpenAPI YAML: http://127.0.0.1:5000/openapi/e1.yaml

Swagger UI statik səhifədir, amma API çağırışları real backend-ə gedir. Swagger UI CDN-dən (unpkg.com) yüklənir; internet olmayan mühitdə UI açılmaya bilər, OpenAPI YAML faylı yenə lokal mövcuddur.

### Swagger ilə yoxlama qaydası

1. Serveri başladın: python -m flask run
2. Brauzerdə /login səhifəsinə daxil olub test istifadəçisi ilə giriş edin (məs.
ov_reis_a).
3. Eyni brauzer sessiyasında /swagger açın.
4. GET /api/shifts/csrf endpointini çağırın və csrf_token alın.
5. POST sorğularında X-CSRF-Token header-i və ya JSON body-də csrf_token göndərin.
6. NOV_REIS ilə növbəni açın, OPER ilə çeklist doldurun, NOV_REIS ilə təhvil verin, növbəti NOV_REIS ilə təhvili qəbul edin.

### JSON nümunələri

Növbə açılması:

POST /api/shifts/open

`json
{
  \"brigade\": \"A\",
  \"csrf_token\": \"TOKEN\"
}
`

Cavab nümunəsi:

`json
{
  \"success\": true,
  \"message\": \"Növbə açıldı.\",
  \"data\": {
    \"shift\": {
      \"id\": 1,
      \"brigade\": \"A\",
      \"supervisor_id\": 2,
      \"supervisor_login\": \"nov_reis_a\",
      \"started_at\": \"2026-05-13T08:00:00+04:00\",
      \"ended_at\": null,
      \"status\": \"receiving\"
    }
  }
}
`

Çəklist cavabı nümunəsi:

POST /api/shifts/checklists/P01

`json
{
  \"answers\": [
    {
      \"item_id\": 1,
      \"answer\": \"yes\"
    },
    {
      \"item_id\": 2,
      \"answer\": \"no\",
      \"note\": \"Avadanlıqda sızma var, operator yoxladı.\",
      \"action\": \"reported_to_supervisor\"
    }
  ],
  \"csrf_token\": \"TOKEN\"
}
`

Təhvil vermə nümunəsi:

POST /api/shifts/handover/submit

`json
{
  \"last_product\": \"milk\",
  \"note\": \"Növbə sakit keçdi.\",
  \"production\": [
    { \"product\": \"dark\", \"quantity_kg\": 10 },
    { \"product\": \"milk\", \"quantity_kg\": 20 },
    { \"product\": \"white\", \"quantity_kg\": 0 }
  ],
  \"downtime_records\": [],
  \"csrf_token\": \"TOKEN\"
}
`

### API yoxlama ardıcıllığı (NOV_REIS / OPER)

1.
ov_reis_a login -> POST /api/shifts/open (rigade: \"A\").
2. oper_a1 login -> GET /api/shifts/checklists/P01, sonra POST /api/shifts/checklists/P01.
3. oper_a1 -> POST /api/shifts/posts/P01/accept.
4.
ov_reis_a -> GET /api/shifts/status və GET /api/shifts/pending-review.
5. Lazım olduqda
ov_reis_a -> POST /api/shifts/checklists/{check_id}/review.
6.
ov_reis_a -> POST /api/shifts/handover/draft (istəyə görə) və POST /api/shifts/handover/submit.
7.
ov_reis_b login -> POST /api/shifts/handover/accept (shift_id ilə).
8. GET /api/shifts/history və GET /api/shifts/{shift_id} ilə nəticəni yoxlayın.

Qeyd: E1 endpointləri JSON API-dir; menyuda ayrıca E2 səhifəsi göstərilmir. /novbe/qebul frontend səhifəsi bu mərhələdə yoxdur.

### E1 testləri

`ash
python -m unittest tests.test_e1 -v
`

Tam testlər:

`ash
python -m unittest discover -s tests -v
`

## 12. Təhlükəsizlik və Git qaydaları

- `.venv/` GitHub-a göndərilməməlidir.
- `instance/zavod.db` və digər lokal DB faylları GitHub-a göndərilməməlidir.
- `instance/backups/` ehtiyat nüsxələri GitHub-a göndərilməməlidir.
- `.env` və məxfi konfiqurasiya faylları GitHub-a göndərilməməlidir.
- Parollar və parol hash-ləri README-də və ya commit-lərdə paylaşılmamalıdır.
- `123456` yalnız lokal test nümunəsidir.
- `FLASK_DEBUG` yalnız lokal development üçündür (`.flaskenv`).
- `SECRET_KEY` mühit dəyişəni tətbiqin sessiya/CSRF təhlükəsizliyi üçün istifadə olunur. Müxtəlif mühitlərdə sabit və məxfi dəyər verilməlidir; lokal development/test mühitində əskik olduqda tətbiq müvəqqəti açar yarada bilər.
- Hər komanda üzvünün lokal verilənlər bazası müstəqil ola bilər; test/parol dəyişiklikləri lokal DB-yə təsir edir.

## Qısa başlanğıc (Windows)

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
$env:SEED_PASSWORD="123456"
python seed.py
python -m flask run
```

## E4 — Nasazlıq modulu (backend API)

Bu mərhələdə E4 backend/API kimi hazırlanıb.
Frontend implementasiyası T5-in iş sahəsinə daxildir.

### Əsas funksiyalar

- Zona, qurğu və komponent üzrə seçim.
- Nasazlıq kataloqundan nasazlıq növünün seçilməsi.
- MEXANIK, ELEKTRIK və AVTOMAT rollarına avtomatik yönləndirmə.
- Nasazlığın qəbul edilməsi, icrasına başlanılması və bağlanması.
- Səbəb, görülən iş və dayanma müddətinin qeyd edilməsi.
- Nasazlıqların siyahılanması və filtrlənməsi.
- İstifadəçi roluna uyğun iş siyahısı.
- Sessiya əsaslı autentifikasiya və CSRF qoruması.

### Nasazlığın statusları

`open` → `accepted` → `in_progress` → `closed`

### Faktiki endpointlər

- GET /api/faults/csrf — CSRF token
- GET /api/faults/options — zona, qurğu və komponentlər
- GET /api/faults/types — nasazlıq kataloqu
- GET /api/faults — nasazlıqların siyahısı
- GET /api/faults/my-jobs — mənim işlərim
- GET /api/faults/{fault_id} — nasazlığın detalları
- POST /api/faults — nasazlıq yaratmaq
- POST /api/faults/{fault_id}/accept — qəbul etmək
- POST /api/faults/{fault_id}/start — icraya başlamaq
- POST /api/faults/{fault_id}/close — bağlamaq
- PATCH /api/faults/{fault_id}/component — komponenti müəyyənləşdirmək
- POST /api/faults/{fault_id}/assign — texnikə təyin etmək

### Swagger/OpenAPI

- Swagger UI: http://127.0.0.1:5000/swagger
- OpenAPI YAML: http://127.0.0.1:5000/openapi/e4.yaml

Swagger UI-də "Select a definition" bölməsindən
"Faults" seçilir.

### Swagger ilə yoxlama qaydası

1. Serveri başladın: python -m flask run
2. /login səhifəsində test istifadəçisi ilə giriş edin.
3. /swagger səhifəsində Faults bölməsini seçin.
4. GET /api/faults/csrf vasitəsilə CSRF token alın.
5. POST və PATCH sorğularında X-CSRF-Token header-i
   və ya JSON body-də csrf_token göndərin.
6. Operator hesabı ilə nasazlıq yaradın.
7. Müvafiq texnik hesabı ilə nasazlığı qəbul edin,
   icraya başlayın və bağlayın.

### Nasazlıq yaratmaq nümunəsi

POST /api/faults

```json
{
  "zone_code": "Z05",
  "equipment_tag": "Z05-KON-01",
  "component_tag": "Z05-KON-01-GB01",
  "fault_code": "NZ-RED-01",
  "description": "Konşun reduktorunda güclü səs və titrəmə müşahidə olunur.",
  "has_downtime": true,
  "csrf_token": "TOKEN"
}
```

### Nasazlığı bağlamaq nümunəsi

POST /api/faults/{fault_id}/close

```json
{
  "cause": "Reduktorun mexaniki hissəsində nasazlıq.",
  "work_performed": "Nasazlıq aradan qaldırıldı və qurğu sınaqdan keçirildi.",
  "downtime_minutes": 15,
  "csrf_token": "TOKEN"
}
```

### Manual test nəticələri

| Yoxlama | Nəticə |
|---|---|
| Swagger interfeysi | PASS |
| Zona seçimi | PASS |
| Qurğu seçimi | PASS |
| Komponent seçimi | PASS |
| Nasazlıq kataloqu və filtrləmə | PASS |
| Nasazlıq yaratmaq | PASS |
| Avtomatik rol yönləndirməsi | PASS |
| Nasazlığı qəbul etmək | PASS |
| İcraya başlamaq | PASS |
| Nasazlığı bağlamaq | PASS |

Demo ssenarisinin 2-ci və 6-cı addımları
ayrıca test bazasında uğurla yoxlanılıb.

### Texniki məlumat

- Əsas backend faylı: app/faults.py
- OpenAPI sənədi: docs/openapi/e4.yaml
- Blueprint qeydiyyatı: app/__init__.py
- Swagger inteqrasiyası: app/shifts.py
- Mövcud C6 DB sxemi dəyişdirilməyib.
- D4 autentifikasiya və səlahiyyət sistemi istifadə olunur.
- API sahələri ingilis, mesajlar Azərbaycan dilindədir.

### Mövcud məhdudiyyətlər

- Tam status dəyişiklikləri tarixçəsi üçün mövcud
  DB sxemində ayrıca audit cədvəli yoxdur.
- E4 avtomatlaşdırılmış testləri tamamlanmalıdır.
- E1 inteqrasiyası, paralel qəbul və əlavə rol
  məhdudiyyətləri üzrə yekun testlər aparılmalıdır.
- Frontend bu backend implementasiyasına daxil deyil.

### Avtomatlaşdırılmış test nəticələri

- E4 avtomatlaşdırılmış testləri (`tests/test_e4_api.py`): 72/72 ugurlu.
- F1 avtomatlaşdırılmış testləri (`tests/test_f1.py`): 19/19 ugurlu (scikit-learn quraşdırıldıktan sonra).
- E7 nümunə məlumatlarının keyfiyyətinin T2 tərəfindən düzəldilməsi gözlənilir.
- F1 frontend integrasiyası T5-in iş sahəsinə daxildir.

## F1 — AI: Oxşar Nasazlıq Axtarışı (backend API)

F1, E4 nasazlıq modulunun üstərində qurulmuş, scikit-learn TfidfVectorizer +
cosine_similarity əsasında oxşar nasazlıq axtarış moduludur. Yalnız bağlı
(status='baglandi') nasazlıqlar namizəd ola bilər.

### AI alqoritmi

- Təsvir mətni (`faults.tesvir`) və qurğu tipi (`equipment.tip`)
  birləşdirilərək TF-IDF vektoruna çevrilir.
- Kosinus oxşarlığı hesablanaraq ən oxşar maksimum 3 nasazlıq tapılır.
- Oxşarlıq balı 0–1 arasındadır; sıfır oxşarlığa malik nəticələr də xariş edilmir.
- Nəticələr oxşarlığa görə azalan, sonra ID artan sıra ilə (deterministik).
- Sorğulanan nasazlıq özü nəticələrdən çıxarılır.
- Yalnız bağlanmış nasazlıqlar namizəd ola bilər.
- Heç bir xarici AI API, internet və API açarı tələb olunmur.

### scikit-learn quraşdırılması

F1 kodu scikit-learn asılılığını ehtiva edir. Paketi quraşdırmaq üçün:

```powershell
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

(scikit-learn>=1.3.0 tələblidir; icazəsiz quraşdırma edilməməlidir.)

### F1 endpointi

| URL | Metod | Təsvir |
|-----|-------|--------|
| `/api/faults/{fault_id}/similar` | GET | Oxşar bağlı nasazlıqları tapır |

Cavab formatı:

```json
{
  "success": true,
  "message": "Oxşar nasazlıqlar tapıldı.",
  "data": {
    "query_fault_id": 1,
    "similar_faults": [
      {
        "id": 5,
        "equipment_tag": "Z05-KON-01",
        "equipment_type": "konş",
        "fault_code": "NZ-RED-01",
        "description": "Reduktorda qeyri-adi səs müşahidə olunur.",
        "cause": "Reduktorun daxili hissəsində aşınma.",
        "work_performed": "Nasaz hissə dəyişdirildi.",
        "downtime_minutes": 15,
        "closed_at": "2026-05-13T10:45:00+04:00",
        "similarity": 0.85
      }
    ]
  }
}
```

### Səlahiyyət

- Autentifikasiya tələb olunur (401).
- Nasazlıq modulu `oxu` icazəsi tələb olunur (403).
- Ob-yekt səviyyəlilə səlahiyyət: istifadəçi soruşulmuş nasazlığa baxa bilməlidir (403).

### Swagger ilə yoxlama

- Swagger UI: http://127.0.0.1:5000/swagger
- OpenAPI YAML: http://127.0.0.1:5000/openapi/f1.yaml
- Swagger UI-də "AI Similar Faults" définition seçilir.

### E7 nümunə məlumatlarının əhəmiyyəti

`e7_numune_melumat.py` skripti F1 üçün kifayət qədər (≥16 bağlı, təkrarlanan
kurğuda) nümunə nasazlığı yaradır. Bu, AI oxşarlığının həqiqi məlumatlarla
yoxlanılmasına imkan verir.

### Faktiki test nəticələri

Bütün F1 avtomatlaşdırılmış testləri (`tests/test_f1.py`) scikit-learn
quraşdırıldıktan sonra ugurlu formada keçmelidir.

### Mövcud məhdudiyyətlər

- scikit-learn paketi `requirements.txt`-də var amca hələ qurulmayıb.
- F1 frontend implementasiyası T5-in iş sahəsinə daxildir.
- E4-lea eyni swagger interfeysi istifadə olunur (3 definisya).

## F2 — Qayda Əsaslı Xəbərdarlıqlar

F2, E1 (növbə), E4 (nasazlıq) və E6 (anbar) modüllərinin üstündə qurulmuş, qayda əsasına dayalı xəbərdarlıq backend-idir. Yalnız `GET /api/alerts` endpoint-i var; read-only, heç bir DB dəyişikliyi yoxdur.

### Xəbərdarlıq qaydaları

1. **Təkrarlanan nasazlıq (`repeating_fault`):** Eyni qurğuda müəyyən zaman pəncərəsindəminimum 3 nasazlıq qeydə alınarsa xəbərdarlık yaradılır. Açıq, qəbul edilmiş, icrada və bağlı bütün statuslar sayılır. İlkin təklif: 7 gün pəncərə, minimum 3 nasazlıq.
2. **Aşağı anbar qalığı (`low_stock`):** `stock_balances` görünüşündə `qaliq < min_qaliq` olan ehtiyat hissəsi xəbərdarlıq yaradır. `qaliq == min_qaliq` xəbərdarlıq yaramır. Mövcud E6 (`stock.minimumdan_asagi`) funksiyasından istifadə olunur.
3. **Gecikən növbə təhvili (`overdue_handover`):** Planlaşdırılmış bitmə vaxtından (`baslama + 8 saat`) 30 dəqiqə sonra gecikən aktiv növbə xəbərdarlık yaradır. `bagli` statuslu növbələr xəbərdarlıq yaramır.

### Konfiqurasiya

Hədlər `config/alerts.json` faylında saxlanır və qrup tərəfindən hələ yazılı şəkildə təsdiqlənməyib (`_status: "proposed"`). İlkin hədlər:

- `repeating_fault.window_days = 7`
- `repeating_fault.min_count = 3`
- `overdue_handover.grace_minutes = 30`
- `overdue_handover.shift_duration_hours = 8`

### API endpointi

`GET /api/alerts` — Aktiv xəbərdarlıqların siyahısı. Rol səlahiyyətinə görə filtirləşdirilir. Cavab formatı `{success, message, data}` standartına uyğundur.

- Anonim istifadəçi: **401**
- İcazəsiz rol: **403**
- Boş nəticə: **200** və boş `alerts` massivi

### Rol səlahiyyətləri

| Rol | Gördüyü xəbərdarlıq tipləri |
|-----|----------------------------|
| BAS_MUH | Bütün tiplər (repeating_fault, low_stock, overdue_handover) |
| NOV_REIS | repeating_fault, overdue_handover (sadece öz briqadası) |
| ANBARDAR | Yalnız low_stock |
| OPER, ELEKTRIK, AVTOMAT, MEXANIK | repeating_fault (obyekt səviyyəlilə scoped) |
| LABORANT, ADMIN | Yox (403) |

### Swagger

`docs/openapi/f2.yaml` Swagger təbəvəsində "Alerts (F2)" tanımları ilə əlavə edilmişdir.

### F4 inteqrasiyası

F4 dashboard (`/idare`, T1-modulu) `GET /api/alerts` çağırır və xəbərdarlıqları panels-də göstərə bilər. `links` sahəsi strukturu, nasazlıq siyahısı və anbar səhifəsinə keçid URL-si təmin edir.

### Test nəticələri

- `tests/test_f2.py`: 35 test, tümü ugurlu.
- Reqressiya testleri (E1: 51, E4: 72, F1: 22) ugurlu qorunub.

## F4 — İdarə Paneli (Baş Mühəndis)

F4, E1 (növbə), E4 (nasazlıq), E6 (anbar) və F2 (xəbərdarlıq) modüllərinin üstündə qurulmuş, read-only idarə panelidir. Yeni DB cədvəli yaratmır və heç bir cədvəli dəyişdirmir.

### Məqsəd

Baş mühəndisə zavodun cari əməliyyat vəziyyyyətini bir səhifədə göstərmək: aktiv növbələr, açıq nasazlıqlar (kritikliyə görə), zonalar üzrə dayanma, anbar xəbərdarlıqları və qayda əsaslı xəbərdarlıqlar.

### Dashboard URL-si

`/idare` — yalnız `BAS_MUH` və `NOV_REIS` rolları görür.

### API endpointi

`GET /api/dashboard` — JSON müqaviləsi `{success, message, data}` standartına uyğundur. Rol səlahiyyətinə görə filtirləşdirilir. Read-only, DB dəyişmir.

- Anonim istifadəçi: **401**
- İcazəsiz rol: **403**
- Boş nəticə: **200** və boş panellər

### Beş əsas panel

1. **Növbədəkilər:**aktiv növbə, briqada, rəis, başlama vaxtı, status, faktiki qeyd edilmiş heyət.
2. **Açıq nasazlıqlar:**kritikliyə görə (A → B → C), qurğu, zona, status, cavabdeh, açılma vaxtı, nasazlıq kartına keçid.
3. **Zonalar üzrə dayanma:**aktiv dayanmalı nasazlıqlar və son 24 saatda bağlanmış nasazlıqların dayanma cəmi.
4. **Anbar xəbərdarlıqları:**`qaliq < min_qaliq` olan ehtiyat hissələri (`stock_balances` view).
5. **Qayda əsaslı xəbərdarlıqlar:**F2 (`/api/alerts`) — təkrarlanan nasazlıq, aşağı anbar qalığı, gecikən təhvil.

### Səlahiyyətlər

| Rol | Gördüyü panel |
|-----|--------------|
| BAS_MUH | Bütün paneller |
| NOV_REIS | Bütün paneller (faktiki səlahiyyətlərinə uyğun məhdudlaşdırıldı) |
| Digər rollar | Yox (403) |

NOV_REIS low_stock məlumatını görməz (F2 rule_low_stock Hüququ ilə eyni).

### F2 inteqrasiyası

Dashboard `get_alerts()` servis funksiyasından F2 xəbərdarlıqlarını alır. `config/alerts.json` hədləri `proposed` statusundayır — UI-də aydın qeyd kimi göstərilir.

### Dayanma və növbə məlumatlarının məhdudiyyətləri

- Planlaşdırılmış növbə bitmə vaxtı cədvələ yazılmır; `baslama + 8 saat` texniki fərziyyə kimi hesablanır (docs/03_novbe_rejimi.md).
- Dayanma göstəricisi "Son 24 saatda bağlanmış nasazlıqlar üzrə qeydə alınan dayanma dəqiqələrinin cəmi"dir; eyni vaxtda baş verən nasazlıqlar üst-üstə düşə bilər.
- Aktiv nasazlıq üçün uydurma dayanma müddəti hesablanmır.

### Faktiki heyətin hesablanma üsulu

Aktiv növbə zamanı, `shift_checks` cədvəlində 해당 shift_id ilə bağlı unikal `user_id` olan işləyicilər "Növbədə iştirakı qeyd edilmiş heyət" kimi göstərilir. Sadəcə `users.active=1` və `briqada` uygunluğu faktiki iştirakı təsdiqləməz.

İki zeigtər tutulur:
- **on_duty_staff_count:** Faktiki qatıldığını qaydתו yaramış işçilərin sayı (`shift_checks` cədvəlindən).
- **scheduled_staff_count:** Eyni briqadadakı bütün active işçilərin sayı (`users` cədvəlindən).

Növbə rəisinin iştirakı ayrıca `active_shift.supervisor_on_duty` bayrağı ilə göstərilir.

Planlaşdırılmış heyət və qeydə alınmış heyət fərqli göstəricilərdə saxlanılır; birbirinə karışdırılmamalıdır.

### Canlı yeniləmə

Dashboard 30 saniyəlik polling ilə yenilənir. Brauzer sekmesi gizlədildikdə polling dayanır, aktiv olduqda yenənə yenilir. Məlapa "Yenilə" düyməsi də var.

### Swagger

`docs/openapi/f4.yaml` Swagger təbəvəsində "Dashboard (F4)" tanımları ilə əlavə edilmişdir (7-cü definition).

### Test nəticələri

- `tests/test_f4.py`: 43 test, tümü ugurlu.
- Reqressiya testleri (F2: 35, F1: 22, E4: 72, E1: 51) ugurlu qorunub.
- Cəmi: 223 test, hepsi ugurlu.

## Aktual layihə vəziyyəti

### Implementasiya edilmiş modullar

Aşağıdakı tapşırıqların backend implementasiyası repository-də hazırdır və testdən gözənmişdir:

| Tapşırıq | Sahibi | Endpoint / Marşrut | Status |
|----------|--------|-------------------|--------|
| B4 — Repo və Flask skeleti | T4 | `app/` skeleton, `requirements.txt` | Tamam |
| C6 — Baza sxemi və CSV idxalı | T4 | `app/models.py`, `seed.py` | Tamam |
| D4 — Giriş və rollar | T4 | `app/auth.py` (`/login`, `/logout`) | Tamam |
| E1 — Növbə backend-i | T4 | `app/shifts.py` (`/api/shifts/*`) | Tamam |
| E4 — Nasazlıq modulu | T4 | `app/faults.py` (`/api/faults/*`) | Tamam |
| E6 — Anbar hərəkətləri | T3 | `app/stock.py` (`/api/stock/*`), `app/anbar.py` | Tamam |
| F1 — AI oxşar nasazlıq | T5/T4 | `app/f1.py` (`/api/faults/{id}/similar`) | Tamam |
| F2 — Qayda əsaslı xəbərdarlıqlar | T4 | `app/f2.py` (`/api/alerts`) | Tamam |
| F4 — İdarə paneli | T1 (T4 tərəfindən icra) | `app/idare.py` (`/idare`, `/api/dashboard`) | Tamam |

### Açık məsələlər (aqli iş)

Aşağıdakı məsələlər implementasiyadan sonra cari repository-də qalıb durmuşdır:

1. **F2 hədlərinin qrup təsdiqi:** `config/alerts.json` faylındaki hədlər (`repeating_fault.window_days=7`, `repeating_fault.min_count=3`, `overdue_handover.grace_minutes=30`) `proposed` statusundaydır — qrup tərəfindən hələ yazılı şəkildə təsdiqlənməyib.
2. **F1 keyfiyyət qiymətləndirilməsi:** F1 AI modulu (10 nümunə üzərində) qrup tərəfindən keyfiyyət qiymətləndirilməyib — bu əməliyyatmə aktiv edilmişdir.
3. **E1 loader problemi:** `tests/test_e1_shifts.py` faylında `from app.models import connect, init_db` sətiri `app/models.py`-də olmayan `init_db` funksiyasını istifadə edər — bu loader probleminə səbəb olur. Bu problem F2 və F4 implementasiyasından unabhängigdur və ayrıcle-dilməsi tələb olunur.

### Test nəticələri (son aktual())

| Test faylı | Sayı | Nəticə |
|------------|------|--------|
| `tests/test_e1.py` | 51 | 51/51 ugurlu |
| `tests/test_e4_api.py` | 72 | 72/72 ugurlu |
| `tests/test_f1.py` | 22 | 22/22 ugurlu |
| `tests/test_f2.py` | 35 | 35/35 ugurlu |
| `tests/test_f4.py` | 43 | 43/43 ugurlu |
| **Cəmi** | **223** | **223/223 ugurlu** |


## Production Deployment — PythonAnywhere

Bu bölüm yalnız PythonAnywhere Beginner hesabına deployment référansıdır.
Mövcud README mətnləri silinməyib və dəyişdirilməyib; yalnız yeni məlumat əlavə olunur.

### 1. Paket uyğunluğu
Serverdə əvvəlcədən quraşdırılıb: Python 3.12.8, Flask 3.0.3, Flask-Login 0.6.3,
scikit-learn 1.5.2, NumPy 2.1.0, SciPy 1.14.1. Lokal `requirements.txt` bu
paketləri ehtiva edir; əlavə paket quraşdırılmasına ehtiyac yoxdur.
Gunicorn/Railway/Render/Docker konfiqurasiyası PythonAnywhere-də lazım deyil
(əksər WSGI serverindən istifadə edir).

### 2. Environment variables
PythonAnywhere web panelində "Environment variables"-də təyin edin (Git-dən kənar,
yalnız sahibəyə görünür):

- `CHOCOLATE_FACTORY_ENV=production`
- `SECRET_KEY` — uzun, gizli, rastgele dəyər (Git-də saxlanma)
- `ZAVOD_DB=/home/chocolatefactory/instance/zavod.db`
- `FLASK_DEBUG=0`

`deploy/pythonanywhere_wsgi.py.example` faylı yalnız nümunədədir; real WSGI faylı
PythonAnywhere web panelində konfiqurasiya edilməlidir. Yerli developsiyada
`load_dotenv()` vasitəsilə `.env` faylı oxunabilir.

`.flaskenv` faylındaki `FLASK_DEBUG=1` yalnız lokal development üçündür;
PythonAnywhere WSGI prosesində təsir etmir.

Production konfiqurasiyasında `DEBUG=False` (`FLASK_DEBUG=0` və
`CHOCOLATE_FACTORY_ENV=production` ilə) faktiki təmin olunur.

### 3. WSGI konfiqurasiyası
`deploy/pythonanywhere_wsgi.py.example`-ı kopyalayın və PythonAnywhere web
panelində "WSGI konfiqurasiya faylı" olarak göstərin.
`from app import app as application` — mövcud `app:app` entrypoint istifadə olunur.
`app.run()` çağırılmır, debug mode söndürülür. Environment variables app
importundan əvvəl yüklənir.

### 4. Veritabanı (SQLite)
- Yolu: `/home/chocolatefactory/instance/zavod.db` (absolute path, persistent disk)
- Repository-dən kənarda saxlanılır; restart və Git yeniləmələrindən qorunur.
- Sxem dəyişdirilmir. `seed.py` yalnız ilkin quraşdırmada bir dəfə işlədilir.
- E7 demo məlumatları eyni DB-yə yüklənə bilər; avtomatik reset yoxdur.
- Backup: `instance/backups/` qovluğunda seed/manage ehtiyat nüsxələri saxlanılır.

### 5. Təhlükəsizlik
- `SECRET_KEY` productionda məcburi; yoxdursa tətbiq başlama xətası verir.
- Real `SECRET_KEY` Git-dən kənarda, yalnız sahibənin oxuya bildiyi konfiqurasiya
  faylında (PythonAnywhere panelində Environment variables) saxlanılır.
- `SESSION_COOKIE_SECURE=True` (productionda) — HTTPS.cookie təhlükəsizliyi.
- `SESSION_COOKIE_HTTPONLY=True`, `SESSION_COOKIE_SAMESITE=Lax`.
- Demo hesablarının `123456` parolu açıq internetdə istifadə olunmur;
  `seed.py`/`manage.py` ilə güclü parol təyin olunur.

### 6. Health check
`GET /healthz` — giriş tələb etmir, həssas məlumat qaytarmır, DB-yə yazmır.
Mövcud olmayan DB faylının yaradılmasını statik analyze görə təsdiq edilir:
DB yolu yoxdursa `503` qaytarır, yeni fayl yaratmir.
DB və cədvəllər əlçatan olduqda `200 {"status": "ok"}`, əks halda `503`.

### 7. PythonAnywhere Bash əmdərləri (referans)
GitHub və PythonAnywhere-də faktiki əməliyyat aparılmır; aşağıdakı əmrlər
sadəcə referansdır. Bütün Python əmrlərində `python3.12` istifadə olunur.

```bash
# 1. Repository klonlama (GitHub URL-si git remote-dən alınır)
git clone <repository-url> Chocolate-Factory
cd Chocolate-Factory

# 2. Python 3.12 mühiti (serverdə artıq var; ihtiyacı olarsa)
python3.12 -m venv venv  # ixtiyari, system-site-packages dəstəkləyən variant

# 3. Persistent DB qovluqlarının yaradılması (absolute yol)
mkdir -p /home/chocolatefactory/instance/backups

# 4. İlk dəfə seed (yalın boş DB-də).
#    SEED_PASSWORD-pythonAnywhere web panelində Environment variables-də təyin
#    edilməlidir (terminal tarixçəsinə düşmür). 123456 istifadə edilmir.
ZAVOD_DB=/home/chocolatefactory/instance/zavod.db python3.12 seed.py

# 5. E7 demo məlumatları (ixtiyari, yalnız demo üçün)
ZAVOD_DB=/home/chocolatefactory/instance/zavod.db python3.12 e7_numune_melumat.py

# 6. WSGI konfiqurasiyasını web panelində təyin edin və Reload edin
```

Səhadə `read -s` ilə interaktiv parol daxil etmək hüququna alternative olaraq,
PythonAnywhere web panelində `SEED_PASSWORD` Environment variables-də təyin
edilməsi tövsiyə olunur (hecMRI yazılmamış komandada gizləsini saxlaya bilər).

### 8. Web panelində doldurulacaq sahələr
- WSGI konfiqurasiya faylı: `/home/chocolatefactory/Chocolate-Factory/deploy/pythonanywhere_wsgi.py`
- Web app domeni: `https://chocolatefactory.pythonanywhere.com`
- Environment variables: yuxarıda listelenən adlar

### 9. Qalan risklər
- SQLite eyni zamanda yalnız bir yazıcılığa icazə verir; yüksek eşzamanlı yüklərdə
  "database locked" riski var (demo yükləş kifayətdir).
- Alembic/migrations yoxdur; schema dəyişikliyəsi `--reset` ilə bağlıdır (data kaybı riski).
- `config/alerts.json` hədləri `proposed` statusundadır — qrup təsdiqləməyib.

## 10. F3 — AI Növbə Xülasəsi (Groq Dəstəyi)

F3 seçimli moduldur. Növbə rəisinin hesabında “AI ilə xülasə hazırla” düyməsini görmək və utilizzmaq üçün LLM API açarı tələb olunur. Mövcud Anthropic (Claude), OpenAI və yeni Groq provider-lərindən istənilən birini seçə bilərsiniz.

### 10.1 Dəstəklənən provayderlər və modellər

| Provayder | LLM_PROVIDER | Açar env dəyişəni | Model |
|-----------|--------------|-------------------|-------|
| Anthropic | `anthropic` | `ANTHROPIC_API_KEY` | `claude-haiku-5-5` (default) |
| OpenAI | `openai` | `OPENAI_API_KEY` | `LLM_MODEL` ilə təyin edilməli |
| Groq | `groq` | `GROQ_API_KEY` | `LLM_MODEL` ilə təyin edilməli |

Model adı environment variable (`LLM_MODEL`) ilə konfiqurasiya edilir. Hardcode edilmiş model yoxdur.

### 10.2 Lokal mühitdə konfiqurasiya

```bash
# Groq.provider seçilməsi
export LLM_PROVIDER=groq
export GROQ_API_KEY="sizning-groq-acariniz"
export LLM_MODEL="llama-3.1-8b-instant"  # Groq model adını burada təyin edin

python -m flask run
```

Və ya Windows PowerShell-də:
```powershell
$env:LLM_PROVIDER="groq"
$env:GROQ_API_KEY="sizning-groq-acariniz"
$env:LLM_MODEL="llama-3.1-8b-instant"
python -m flask run
```

### 10.3 PythonAnywhere-də konfiqurasiya

PythonAnywhere web panelində **Environment variables** bölməsində aşağıdakıları təyin edin:
- `LLM_PROVIDER=groq`
- `GROQ_API_KEY=<gizli-groq-acari>`
- `LLM_MODEL=<groq-model-adı>`

Production mühitində (`~/.chocolate_env` faylı) isə aşağıdakı əmri istifadə edə bilərsiniz:

```bash
export LLM_PROVIDER=groq
export GROQ_API_KEY="<gizli-acar>"
export LLM_MODEL="llama-3.1-8b-instant"
```

`~/.chocolate_env` faylı production-da-store ediləcək gizli konfiqurasiya होती considered. Bu fayl Git-e düşmür.

### 10.3 Əhdüt və xəbərdarlıqlar

- API açarı frontend-ə göndərilmir; yalnız backend (server tərəfi) oxuyur.
- Xülasədə yalnız faktiki növbə məlumatları (çeklist, nasazlıq, iş jurnalı, dayanma, anbar) istifadə edilir. AI olmayan məlumatlar uydurulmur.
- Xarici AI xidmətinə qəbul operatorunun adının qısa sürəti (“Ad S.”) gönderilə bilər;parol, şəxsi məlumat və digər həssas verilənlər göndərilmir.
- API açarı yoxdursa düymə görünmür və sistem normal işləməyə davam eder.
- HTTP 429 (quantity limiti), 401/403 (icazə), 5xx (server xətası) və timeout xətaları təhlükəsiz şəkildə idarə edilir və istifadəçiyə aydın mesaj göstərilir.

## 10.4 F3 — Lokal Avtomatik Növbə Xülasəsi (LLM_PROVIDER=local)

Heç bir xarici API açarı olmadan, yalnız qaydalar əsasında avtomatik növbə xülasəsi hazırlamaq üçün `LLM_PROVIDER=local` seçin. Bu rejimdə heç bir xarici HTTP sorğusu göndərilmir.

### Aktivləşdirmə

```bash
export LLM_PROVIDER=local
python -m flask run
```

Və ya PythonAnywhere web panelində **Environment variables**-də:
- `LLM_PROVIDER=local`

Yər sıra `LLM_MODEL` və API açarı tələb olunmur.

### Nələr hesab edilir

Yerli xülasə aşağıdakı faktiki DB məlumatlarından çəkilir:
- Açıq, qəbul edilmiş, icrada və bağlanmış nasazlıqların sayı
- Çeklistdəki “yox” cavabları
- İş jurnalı qeydləri
- Təhvilə yazılmış dayanma müddətinin cəmi
- Anbar məxaric əməliyyatları
- Növbəti briqadanın diqqət etməli olduğu açıq məsələler

Hər bəndə mənbə identifikatoru (C — çeklist, N — nasazlıq, J — iş jurnalı, D — dayanma, A — anbar) göstərilir. Növbə rəisi xülasəni redaktə edə, bəndləri silə və “Təsdiqlə və qeydə əlavə et” basaraq təhvil qeyd sahəsinə əlavə edə bilər. Təsdiqlənməzdsə bazaya heç nə yazılmır.

## 10.5 Xəbərdarlıq Hədlərinin Qrup Təsdiqi

`config/alerts.json` faylındaki xəbərdarlıq hədləri (`repeating_fault`, `low_stock`, `overdue_handover`) qrup tərəfindən təsdiqlənib və `"_status": "approved"` olaraq işarələnmişdir. F2 qayda əsaslı xəbərdarlıq modulu bu təsdiqlənmiş hədlərlə işləyir.

## 11. Admin — İstifadəçi idarəetməsi (`/admin/istifadeciler`)

Sistem administratoru (`ADMIN` rolu) üçün veb interfeysdən istifadəçi idarəetməsi panelidir. Bazada fiziki silmə yoxdur; hesab `active = 0` edilərək deaktivlaşdırılır.

### 11.1 Giriş icazəsi

Yalnız `ADMIN` roluna `/admin/istifadeciler` səhifəsinə və `/api/users/*` API-lərinə giriş verilir. `BAS_MUH` roluna menyuda bənd görünə bilər, amca API-sə `403` qaytarılır (səlahiyyət matrisində `istifadeciler: O`).

### 11.2 Funksiyalar

- Bütün istifadəçilərin siyahısı, axtarış (`login`/`ad`), filtr (`vezifə`, `briqada`, `aktivlik`), səhifələşmə.
- Aktiv və deaktiv istifadəçi statistiquesi (kartlarda).
- Yeni istifadəçi yaratmaq (ad, istifadəçi adı, parol, vəzifə, briqada, aktivlik).
- İstifadəçi məlumatlarını redaktə etmək (`login` yaradıldıqdan sonra dəyişdirilə bilməz).
- Vəzifə və briqada təyin etmək (mövcud `vezifeler` cədvəli və CHECK siyahısı ilə yoxlanılır).
- Parol sıfırlamaq (server tərəsinə `werkzeug.security.generate_password_hash` ilə hash saxlanır; parol gücü yoxlanılır: minimum 8 simvol, hərfə və rəqəm ehtiva etsin).
- Hesabı deaktiv etmək (`active = 0`).
- Deaktiv hesabı yenidən aktivləşdirmək.

### 11.3 Təhlükəsidir

- İstifadəçi adı təkrarlanmaya bloklanır (`409 Conflict`).
- Administrator öz hesabını deaktiv edə bilməz və öz `ADMIN` rolunu dəyişə bilməz.
- Son aktiv administratoru atomik tranzaksiya daxilində qorunur (deaktiv edilməsi bloke olunur).
- Aktiv növbə və ya icradakı texniki işi olan istifadəçinin deaktiv və vəzifə/briqada dəyişikliyinin bloklanması (`409 Conflict`, Azərbaycan dilində mesaj).
- Bütün yazma əməliyyatlarında CSRF qoruması (`X-CSRF-Token`).
- Deaktiv edilmiş hesab növbəti giriş sorğusunda platformaya daxil ola bilməz (Flask-Login `load_user` artıq `None` qaytarır).
- Tarixi növbələr, çeklistlər, nasazlıqlar və anbar əməliyyatları (`user_id` FK əlaqələri) qorunur.

### 11.4 API endpointləri

| Endpoint | Metod | Təsvir |
|---|---|---|
| `/api/users` | GET | İstifadəçi siyahısı (axtarış, filtr, səhifələşmə) |
| `/api/users/options` | GET | Vəzifə və briqada seçimləri |
| `/api/users/{id}` | GET | İstifadəçi detalları |
| `/api/users` | POST | Yeni istifadəçi yaratmaq |
| `/api/users/{id}` | PATCH | Məlumatları redaktə etmək |
| `/api/users/{id}/reset-password` | POST | Parol sıfırlamaq |
| `/api/users/{id}/deactivate` | POST | Hesabı deaktiv etmək |
| `/api/users/{id}/activate` | POST | Hesabı aktivləşdirmək |
| `/openapi/users.yaml` | GET | OpenAPI sənədi |

Swagger UI-də `Users (Admin)` definitionı ilə yoxlana bilər.

## 12. BAS_MUH — İdarəetmə Mərkəzi: Monitorinq və Analitika (`/monitor/*`)

Baş mühəndis (`BAS_MUH` rolu) üçün genişləndirilmiş idarəetmə mərkəzidir. Bütün funksiyalar read-only-dir; Mövcud DB cədvəllərindən istifadə edilir, yeni cədvəl və migration tələb olunmur. İstifadəçi idarəsi (yaratma, deaktivasiya, parol sıfırlama) yalnız `ADMIN` rolu qalıb, `BAS_MUH`-a verilmir.

### 12.1 Giriş icazəsi

Yalnız `BAS_MUH` rolu `/monitor/*` səhifələrinə və `/api/directory/*`, `/api/shifts/all`, `/api/shifts/<id>`, `/api/checklist/*`, `/api/production/stats`, `/api/faults/analytics`, `/api/stock/analytics`, `/api/alerts/center` API-lərinə girişə malikdir.

### 12.2 Səhifələr

| Səhifə | URL | Təsvir |
|---|---|---|
| İdare paneli | `/idare` | Mövcud F4 dashboard (aktiv növbə, açıq nasazlıqlar, zonalar üzrə dayanma, anbar, xəbərdarlıqlar) |
| İşçi heyəti | `/monitor/staff` | Bütün işçilərin siyahısı, axtarış, filtr, səhifələşmə, işçi detalı |
| Növbə monitorinqi | `/monitor/shifts` | Bütün briqadaların növbələri, detallar, təhvil, istehsal, dayanma |
| Çeklist monitorinqi | `/monitor/checklist` | Bütün postların çeklist cavabları, mənfi cavablar, tədbirlər |
| İstehsalat statistikası | `/monitor/production` | Günlük, həftəlik, aylıq istehsal, briqada üzrə müqayisə |
| Nasazlıq analitikası | `/monitor/faults` | Qurğular üzrə nasazlıq sayı, kritiklik, təkrarlanma, MTTR |
| Anbar analitika | `/monitor/stock` | Minimumdan aşağı hissələr, ən çox istifadə olunan, mexaric tarixi |
| Xəbərdarlıq mərkəzi | `/monitor/alerts` | F2 qaydalarından xəbərdarlıqlar (təkrarlanan nasazlıq, aşağı qalığ, gecikən təhvil) |

### 12.3 API endpointləri

| Endpoint | Metod | Təsvir |
|---|---|---|
| `/api/directory` | GET | İşçi heyəti siyahısı (axtarış, filtr, səhifələşmə) |
| `/api/directory/options` | GET | Vəzifə və brigada seçimləri |
| `/api/directory/{id}` | GET | İşçi detalları və shift tarixi |
| `/api/shifts/all` | GET | Bütün növbələrin siyahısı (brigade, status, tarix filtrləmə) |
| `/api/shifts/{id}` | GET | Növbə detalları (təhvil, istehsal, dayanma, çeklist, nasazlıq) |
| `/api/checklist/all` | GET | Bütün çeklist cavabları (post, shifts, tarix, mənfi filtrləmə) |
| `/api/checklist/post/{id}` | GET | Konkret postun çeklist cavabları |
| `/api/production/stats` | GET | Günlük/haftalık/aylıq istehsalat, briqada üzrə müqayisə |
| `/api/faults/analytics` | GET | Qurğular üzrə nasazlıq sayı, kritiklik, təkrarlanma, MTTR, zonalar üzrə dayanma |
| `/api/stock/analytics` | GET | Minimumdan aşağı hissələr, ən çox istifadə olunan, mexaric tarixi |
| `/api/alerts/center` | GET | Mərkəzləşdirilmiş xəbərdarlıqlar (F2 qaydalarından) |
| `/openapi/{modul}.yaml` | GET | Hər bir modul üçün OpenAPI sənədi |

### 12.3 Hesablama qaydaları

- **MTTR** (Orta təmir müddəti): Yalnız bağlanmış (`status='baglandi'`) və `dayanma_deq` dolu olan nasazlıqların orta dayanma müddəti.
- **MTBF**: Bu mərhələdə göstərmir (kifayət qədər tarixi məlumat yoxdursa).
- **Növbə təqvimi**: `shifts.baslama` və `shifts.bitme` cədvəllərindən istifadə edilir.
- **İstehsalat**: `handover_production` cədvəli (`mehsul`, `miqdar_kq`)ən istifadə edilir. Faktiki olmayan günlər sıfır kimi göstərilmir (yalğun var olan məlumatlar göstərilir).
- **Dayanma**: `handover_stops` cədvəlindən (`sebeb`, `baslama`, `bitme`) və `faults.daynanma_deq`dən istifadə edilir. İki dəfə toplanma qarşısına alınır.

### 12.4 Təhlükəsidir

- Bütün endpointlər read-only-dir; heç bir yazma əməliyyatı yoxdur.
- CSRF tələb olunmur (yalğun GET metodları).
- `BAS_MUH` roluna yazma səlahiyyəti yoxdur.
- Swagger UI-də hər bir modul üçün ayrı definition var.

