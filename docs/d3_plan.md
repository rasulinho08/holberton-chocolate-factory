# D3 · İnteraktiv zavod planı (`/plan`)

Tapşırıq: D3, T1 + T5. Asılılıq: B1 (zonalar), B3 (qurğular), C1 (postlar).
Qəbul meyarı (tapşırıq xəritəsi): **hər zona kartı CSV ilə üst-üstə düşür.** Yoxlamaq üçün repo qovluğunda:

```
python -m unittest tests.test_plan -v
```

## Fayllar

| Fayl | Nədir |
|---|---|
| `app/plan.py` | `/plan` marşrutu (Blueprint), CSV-ləri oxuyur, oxları və nöqtələri hesablayır |
| `app/templates/plan.html` | plan, görünüş düymələri, leqend, zona kartı; `base.html`-i (C7) genişləndirir |
| `app/static/css/plan.css` | yalnız plan səhifəsinin stili; rənglər C7-nin `main.css`-indədir |
| `docs/02_plan_duzum.csv` | zonaların plandakı yeri: `kod, qisa_ad, x, y, en, hundurluk` |
| `docs/02_plan_axin.csv` | oxlar: `haradan, haraya, nov, etiket` |
| `tests/test_plan.py` | qəbul meyarının testi |
| `docs/d3_sekiller/` | ekran şəkilləri |

## Qoşmaq

`app/__init__.py`, `create_app()` içində, C7 sətirlərindən sonra:

```python
    # D3: zavod planı (/plan)
    from .plan import bp as plan_bp
    app.register_blueprint(plan_bp)
```

Menyuda “Plan” bəndi artıq var (C7), bütün rollara görünür. Səhifə `@login_required`-dir. D4 hazır olana qədər baxmaq üçün `sinaq.py`-da `tetbiq.config["LOGIN_DISABLED"] = True` yazın.

## Məlumat haradan gəlir

Kodda zona yazılmayıb, hamısı `docs/`-dakı CSV-lərdəndir:

| Kartda | Mənbə |
|---|---|
| kod, ad, sahə, funksiya, daxil olur, çıxır, gigiyena sinfi, allergen, post var | `01_zonalar.csv` (B1) |
| postlar | `06_postlar.csv` (C1): `zonalar` sütununda bu zonanın kodu olan sətirlər |
| qurğular | `05_qurgular.csv` (B3): `zona_kodu` bu zona olan sətirlər |

- 05 və ya 06 hələ yoxdursa, səhifə açılır, kartda “hələ yoxdur” yazılır. Fayl `docs/`-a qoyulan kimi plan onu götürür, kodu dəyişmək lazım deyil.
- Post nöqtəsi `06_postlar.csv`-nin `yer` sütunundakı zonada çəkilir; orada zona kodu yoxdursa, `zonalar`-dakı birinci zonada. Nöqtəyə klik postun zonasını açır.
- `zonalar` sütununda kodları `;`, vergül və ya boşluqla ayırın, aralıq (`Z01–Z05`) yazmayın.
- CSV-lər UTF-8 olmalıdır (Excel-də “CSV UTF-8”). UTF-8 olmayan fayl oxunmur, səhifə bunu yuxarıda yazır. Sütun ayırıcısı vergüldür; Excel nöqtəli vergüllə saxlasa da plan oxuyur.
- 01-ə yeni sütun əlavə olunsa, onu karta da əlavə edin, yoxsa test yıxılır.

## Planı dəyişmək

- Plan 836 × 490 vahiddir, zonalar faizlə yerləşir, ona görə ekranla birlikdə böyüyüb-kiçilir.
- Zonanın sahəsi m²-yə mütənasibdir (1 m² ≈ 245 vahid²). Kiçik zonalar (Z06, Z12, Z13, Z17, Z18, Z19, Z20) yazı sığsın deyə ən azı 90 vahid enindədir, ona görə bir az böyük görünür. Dəqiq sahə zonanın üstündə yazılıb.
- B1-ə zona əlavə olunsa, `02_plan_duzum.csv`-yə də sətir yazın, yoxsa səhifənin yuxarısında xəbərdarlıq çıxır.
- `02_plan_axin.csv`, `nov` sütunu: `esas` material axını (bütöv xətt), `tekrar` təkrar emal (qırıq xətt, blokların altından), `komekci` köməkçi axın (nöqtəli). `-` zavodun xarici deməkdir (giriş və çıxış). Oxun yolu avtomatik hesablanır.

## Görünüşlər

- **Gigiyena sinfi** (açılanda bu): xam, təmiz, ümumi, tullantı.
- **Vəziyyət**: nasazlıq yoxdur / açıq nasazlıq / dayanma. Bunu E8 (T1) qoşur: `plan.py`-dakı `zona_veziyyetleri()` funksiyası `{"Z05": "dayanma", "Z03": "nasazliq"}` kimi lüğət qaytarmalıdır. Qoşulana qədər postu olan zonalar yaşıl, qalanları boz görünür və səhifədə bu barədə qeyd var.

## Yoxlamalar

Səhifə CSV-lər arasındakı uyğunsuzluğu göstərir:

- yuxarıda: UTF-8 olmayan fayl, hərflərin yerində “?” olan fayl, 05 və ya 06-da 01-də olmayan zona, çatışmayan sütun, planda yeri olmayan zona, çəkilməyən ox;
- kartda: 01-də `post_var = bəli`, amma 06-da zonaya post bağlanmayıb (və ya əksinə). B1, qərar 3: bağlantı 06-nın `zonalar` sütununa yazılır.

Kartdakı “Struktura keç” və “Zonanın nasazlıqları” düymələri həmin səhifələr yazılanda və rolun o modula hüququ olanda görünür.

## Başqa tapşırıqlar üçün

- **C6 (T4):** `02_plan_duzum.csv` və `02_plan_axin.csv` yalnız plan üçündür, `seed.py` onları bazaya yazmamalıdır. `seed.py` faylları adla oxuyursa, heç nə etmək lazım deyil.
- **C1 (T1):** 01-də `post_var = bəli` olan hər zona 06-da bir posta bağlanmalıdır (indi 13 zonanın hamısı bağlıdır, Z12 P07-yə). Testin `test_01_ve_06_bir_birine_uygundur` hissəsi bunu yoxlayır.
- **E8 (T1):** yuxarıdakı `zona_veziyyetleri()`.

## Ekran şəkilləri

Şəkillər real 01, 05 (B3) və 06 (C1) faylları ilədir.

- `d3_sekiller/d3_plan.png`: kompüter, növbə rəisi, Z05 seçilib.
- `d3_sekiller/d3_planset.png`: operator planşetdə (1024 × 768).
- `d3_sekiller/d3_veziyyet.png`: “Vəziyyət” görünüşü, Z12 seçilib (P07, anbardar postu).
