# C7 · Əsas dizayn və giriş səhifəsi (T5)

**Vəziyyət:** hazırdır, sınaq tətbiqində 9 rolla yoxlanıb (Flask 3.1, Flask-Login 0.6).
**Qəbul meyarı** (tapşırıq xəritəsi): şablon bütün səhifələrdə işlənir, yəni hər yeni səhifə `base.html`-dən törəyir (aşağıda, “Yeni səhifə necə yazılır”).
**Əsas:** B5 (ekran eskizləri və README, bölmə 2). Qovluqlar B4-dəki kimidir.
**İstifadə edənlər:** D4 (giriş, T4) və bütün ekranlar (E, F tapşırıqları).

## Fayllar

Faylları repoda eyni yerlərə qoyun.

| Fayl | Nədir |
|---|---|
| `app/templates/base.html` | bütün səhifələrin şablonu: başlıq zolağı, rola görə menyu, növbə nişanı, 🔔, istifadəçinin adı və vəzifəsi, Çıxış, flash mesajları |
| `app/templates/login.html` | giriş səhifəsi (EK01) |
| `app/templates/_bildirisler.html` | flash mesajları |
| `app/templates/_makrolar.html` | status, dayanma, qalıq və plan rəngləri üçün hazır makrolar |
| `app/templates/komponentler.html` | bütün komponentlər bir səhifədə; yalnız inkişaf üçün |
| `app/static/css/main.css` | rənglər, ölçülər, komponentlər, planşet rejimi, plan rəngləri |
| `app/static/js/main.js` | planşetdə formanın iki dəfə göndərilməsinin qarşısını alır |
| `app/sablon.py` | menyu, vəzifə adı, növbə nişanı və 🔔 üçün şablon dəyişənləri |
| `docs/c7_sekiller/` | ekran şəkilləri (aşağıda, “Yoxlama”) |

## Qoşmaq

`app/__init__.py`-də tətbiq yaradıldıqdan sonra:

```python
from . import sablon
sablon.qos(app)
```

Flask-Login hələ yoxdursa da (D4-dən əvvəl) bütün səhifələr açılır, yalnız başlıq zolağı görünmür. Giriş qoşulan kimi başlıq özü çıxır, `qos`-a toxunmaq lazım deyil.

## Yeni səhifə necə yazılır

```jinja
{% extends "base.html" %}
{% block title %}Nasazlıqlar · {{ super() }}{% endblock %}
{% block content %}
  <section class="card"> ... </section>
{% endblock %}
```

- **Bloklar:** `title`, `head` (əlavə CSS), `body_class`, `content`, `scripts`. `header` və `bildirisler` bloklarını yalnız giriş səhifəsi dəyişir.
- **Eskizlər:** eskizlərdəki (B5 kətanı) bütün siniflər `main.css`-dədir. Buraya ekrana xas olanlar da daxildir:
  - EK06B: `.st`, `.dot`;
  - EK09: `.col`, `.it`;
  - EK11: `.kpi`, `.al`, `.mz`.

  Eskizin HTML-ini köçürmək olar, yalnız sağdakı qeyd sütunu (`.nt`) köçürülmür.
- **Düzüm köməkçiləri:** `.setir` (yan-yana), `.sutun` (alt-alta), `.izgara` (kartlar şəbəkəsi), `.cedvel-qutu` (geniş cədvəl sürüşür).
- **Seçilmiş vəziyyət:** `.on` sinfi (eskizlərdəki kimi) və ya `aria-pressed="true"`. İkincisini ekran oxuyucusu da başa düşür.
- **flash kateqoriyaları:** `xeta`, `ugur`, `xeberdarliq`, `info`. Kateqoriyasız `flash()` mavi görünür.
- **Komponentlərə baxmaq:** `komponentler.html`-i bir marşrutla açın (məs. `/komponentler`). Təqdimatdan əvvəl marşrutu çıxarın.

## Rənglər hər yerdə eyni olsun

Rəngləri əl ilə yazmayın, makrolardan istifadə edin:

```jinja
{% from "_makrolar.html" import nasazliq_statusu, dayanma_nisani, qaliq_nisani, zona_veziyyeti, gigiyena %}
{{ nasazliq_statusu(n.status) }}         {# açıq — narıncı, qəbul edildi və icrada — mavi, bağlandı — boz #}
{{ dayanma_nisani(n.dayanma_deq) }}      {# qırmızı #}
{{ qaliq_nisani(qaliq, h.min_qaliq) }}   {# minimumdan aşağı — qırmızı, minimumda — narıncı, normal — yaşıl #}
<a class="z {{ zona_veziyyeti(z.veziyyet) }}" ...>   {# plan: normal / nasazliq / dayanma #}
<a class="z {{ gigiyena(z.gigiyena_sinfi) }}" ...>   {# plan: xam / təmiz / ümumi / tullantı #}
```

- **Nasazlıq statusu:** bazada ASCII kodla (`aciq`, `qebul`, `icrada`, `baglandi`) və ya yazılışla (`Açıq`, `Qəbul edildi`, `İcrada`, `Bağlandı`) ola bilər, makro ikisini də tanıyır. Təklif: bazada ASCII kodlar (T4).
- **Plan rəngləri (D3):**
  - “Vəziyyət” görünüşü EK10 eskizindəki kimidir (`zn`, `zo`, `zr`, `zs`).
  - “Gigiyena sinfi” görünüşünün rəngləri yenidir: xam — qum rəngi, təmiz — mavi, ümumi — boz, tullantı — tünd.
  - Allergen zonası: `<span class="allergen">süd</span>`.

## Planşet

Operatorun (OPER) bütün səhifələrində `body`-yə `planset` sinfi əlavə olunur: düymə və sahələr 48 px, mətn 16 px, başlıq 64 px (README, bölmə 2). Toxunma ekranlı istənilən cihazda da eyni ölçülər işləyir. Əsas əməliyyat üçün böyük düymə: `class="btn p lg"`.

1024 px planşetdə operatorun başlığı bir sətrə sığır. Dar ekranda platformanın adı gizlənir, loqo qalır. Menyu sığmasa (məs. 8 bəndli növbə rəisi 1024 px-də), yalnız menyu ikinci sətrə keçir.

## D4 üçün (T4)

1. **İstifadəçi obyekti:** `ad` və `vezife_kodu` olmalıdır (`users` cədvəlindəki kimi). Menyu `vezife_kodu`-ya görə qurulur.
2. **Giriş marşrutu:** `/login` (GET və POST). Forma sahələri: `login` və `parol`. Səhv olanda:
   ```python
   return render_template("login.html", xeta=True, login=request.form.get("login", ""))
   ```
   Deaktiv istifadəçi (`active = 0`) üçün də eyni ümumi xəta çıxır.
3. **Girişdən sonra:** `redirect(sablon.ana_sehife(user.vezife_kodu))`. Baş mühəndis İdarə panelinə, qalanları Ana panelə gedir. `next` parametrindən istifadə edirsinizsə, yalnız `/` ilə başlayan (`//` yox) ünvana yönləndirin.
4. **Çıxış:** `/logout`, sonra `/login`-ə yönləndirin. Başlıqdakı “Çıxış” bura aparır.
5. **Flask-Login mesajı azərbaycanca olsun:**
   ```python
   login_manager.login_view = "login"
   login_manager.login_message = "Bu səhifəni görmək üçün daxil olun."
   login_manager.login_message_category = "info"
   ```
6. **Növbə nişanı və 🔔 sayı** (E1, E8 hazır olanda):
   ```python
   sablon.qos(app, aktiv_novbe=aktiv_novbe_tap, xeberdarliq_sayi=xeberdarliq_say)
   ```
   - `aktiv_novbe_tap()` → `{"briqada": "A", "saat": "07:00–15:00", "status": "açıq"}`. Açıq növbə yoxdursa `None` qaytarır, onda başlıqda “Açıq növbə yoxdur” görünür.
   - `xeberdarliq_say(istifadeci)` → ədəd. 🔔 rolun ana səhifəsindəki `id="xeberdarliqlar"` blokuna aparır, ona görə həmin blok ana panellərdə olmalıdır (E-tapşırıqlar).
7. **Marşrut ünvanları** README (B5), bölmə 1-dəki kimidir:
   - `/`, `/idare`, `/jurnal`, `/struktur`, `/plan`;
   - `/novbe/qebul`, `/novbe/tehvil`;
   - `/nasazliq`, `/nasazliq/yeni`, `/nasazliq/<id>`;
   - `/anbar`, `/anbar/hereket`;
   - `/admin/istifadeciler`.

   Başqa ünvan seçsəniz, `sablon.py`-də `BENDLER`-i dəyişin.
8. **Menyu:** hər rol yalnız öz menyusunu görür, menyu `sablon.MENYU`-dandır (README, bölmə 2). C2-nin `09_selahiyyet.csv` matrisi ilə tutuşdurulub (02.12) və uyğundur: hüququ olmayan (`-`) modul menyuda yoxdur. Matrisi koda köçürəndə (rol dekoratoru) `MENYU` ilə eyni saxlayın. Menyudan gizlətmək qoruma deyil: marşrutun özü də rol yoxlaması ilə bağlanmalıdır.

## Yoxlama

Sınaq tətbiqində 9 rolun hər biri ilə yoxlananlar:
- giriş;
- menyudakı bütün səhifələr;
- yalnız öz menyusu və seçilmiş bənd;
- vəzifə adı, növbə nişanı, 🔔 sayı;
- planşet rejimi (yalnız operatorda);
- çıxış.

Bundan başqa:
- səhv parol, deaktiv və mövcud olmayan hesab: eyni ümumi xəta, login sahədə qalır;
- `next` ilə qayıdış;
- Flask-Login olmadan (D4-dən əvvəl): səhifələr açılır, başlıq gizlidir;
- bütün səhifələrdə HTML teqləri düz bağlanır.

Xəta: 0.

Ekran şəkilləri (`docs/c7_sekiller/`):
- `c7_giris.png`: səhv parol;
- `c7_operator_planset.png`: operator, 1024 × 768;
- `c7_komponentler.png`: baş mühəndis, kompüter.

## Açıq qalanlar

- **Şrift:** Inter internetdən yüklənmir, çünki zavodda internet olmaya bilər. Kompüterdə quraşdırılıbsa işlənir, yoxdursa sistem şrifti. İstəsəniz, `head` blokuna Google Fonts linkini əlavə edin.
- **Çıxış:** “Çıxış” sadə linkdir (GET). POST forması daha təhlükəsizdir, D4 qərar versin.
- **Telefon:** hədəf deyil, çünki eskizlər kompüter və planşet üçündür. Dar ekranda başlıq bir neçə sətrə bölünür.
