# E2 · Növbə ekranları (T5)

**Vəziyyət:** hazır · 08.12. E1-in API-si (T2, T4) üzərində qurulub: E2 bazaya yazmır, hər əməliyyatı `/api/shifts/...` ilə edir (`docs/openapi/e1.yaml`). Ekranlar B5 eskizlərinə uyğundur: EK03-B (operator), EK03-A (növbə rəisi), EK04 (təhvil).

## 1. Ünvanlar və kim nə görür

| Ünvan | Eskiz | OPER | NOV_REIS | BAS_MUH |
|---|---|---|---|---|
| `/novbe/qebul` | EK03-B, EK03-A | post seçimi | növbə paneli: növbəni açır, təhvili qəbul edir, “Baxıldı” yazır | panel, yalnız oxuyur |
| `/novbe/qebul/<post>` | EK03-B | postun çeklisti | çeklist (doldura da bilər) | yalnız oxuyur |
| `/novbe/tehvil` | EK04 | 403 | təhvil forması | yalnız oxuyur |
| `/novbe/tarixce` | — | öz briqadasının növbələri | öz briqadasının növbələri | bütün növbələr |
| `/novbe/tarixce/<id>` | — | növbənin təhvili | növbənin təhvili | növbənin təhvili |

- `/novbe` → `/novbe/qebul`. Girişsiz istifadəçi giriş səhifəsinə yönləndirilir, `novbe` modulunda hüququ olmayan rol (məs. ANBARDAR) 403 alır (`selahiyyet_lazim("novbe")`).
- Menyudakı “Növbə” bəndi `/novbe/qebul`-a aparır; T4-ün `menyu_ucun` funksiyası marşrut yazılan kimi onu göstərir.
- Başlıqdakı nişan (C7) aktiv növbəni göstərir: `Briqada A · 07:00–15:00 · açıq`. Server onu səhifə açılanda yazır, ekranlar növbəni açanda, təhvil verəndə və qəbul edəndə yeniləyir.

## 2. Fayllar

| Fayl | Nə var |
|---|---|
| `app/novbe.py` | marşrutlar, başlıq nişanı (`aktiv_novbe_nisani`), növbənin qrafikdəki yeri (`novbe_pencere`, B2) |
| `app/__init__.py` | iki dəyişiklik, aşağıda |
| `app/templates/novbe/ekran.html` | bütün ekranlar üçün bir şablon: başlıq, tablar, boş kök və səhifə məlumatı |
| `app/static/js/novbe.js` | beş ekran; məlumatı yalnız E1-in API-sindən alır |
| `app/static/js/ortaq.js` | API, DOM və Bakı vaxtı köməkçiləri; E4 ekranları da işlədir (E4 ilə əlavə olunub) |
| `app/static/css/novbe.css` | ekranların düzülüşü; düymə, çip, cədvəl `main.css`-dəndir (C7) |
| `tests/test_e2.py` | 19 test |
| `docs/e2_sekiller/` | 8 şəkil (bölmə 3) |

`app/__init__.py`-də dəyişən yerlər:

```python
    from . import sablon
    from .novbe import aktiv_novbe_nisani

    sablon.qos(app, aktiv_novbe=aktiv_novbe_nisani)      # əvvəl: sablon.qos(app)
    ...
    # E2: növbə ekranları (/novbe/...), məlumatı E1-in API-sindən alır
    from .novbe import bp as novbe_bp

    app.register_blueprint(novbe_bp)
```

## 3. Ekranlar

Şəkillər B5-in demo hekayəsi ilə çəkilib: 29.11, Briqada A (07:00–15:00) Briqada B-yə (15:00–23:00) təhvil verir. E4 və E5 hələ olmadığı üçün iki nasazlıq və bir iş qeydi bazaya əl ilə yazılıb.

### 3.1 Operator: post və çeklist (EK03-B, planşet)

![Post seçimi](e2_sekiller/e2_01_operator_post_secimi.png)

![Çeklist](e2_sekiller/e2_02_operator_ceklist.png)

- Solda öz briqadasının növbəsindəki postlar (P07 anbardarındır, operatora göstərilmir). Altında kim qəbul edib, neçə bəndə cavab verilib, problem varmı yazılır. Başqasının tutduğu post seçilmir.
- Bütün bəndlər bir ekrandadır: “Hə / Yox” düymələri (48 px), rəqəm bəndində vahidli sahə (`45,5` və `45.5` ikisi də olur).
- **“Yox” (qərar 2):** “Nə gördünüz?” qeydi (ən azı 10 simvol, sayğacla) və tədbir məcburidir. “Özüm düzəltdim” seçiləndə sual “Nə gördünüz, nə etdiniz?” olur. Hər tədbirin altında sonra nə olacağı yazılır.
- Aşağı zolaq planşetdə həmişə görünür: `8/8 cavablandı · 1 “yox”` və “Postu qəbul etdim”. Nə çatmırsa, düymənin yanında yazılır (“2 bənd cavabsızdır”). Düymə cavabları saxlayır və postu qəbul edir.
- Başqa operatorun cavabı kilidlidir (E1 dəyişməyə icazə vermir): onun adı və vaxtı ilə göstərilir.
- **2 dəqiqə hədəfi:** P04-də problem yoxdursa, 10 toxunuş (post, 7 × “Hə”, rəqəm sahəsi, düymə) və bir rəqəm yazılır; hər “Yox” iki toxunuş və qısa qeyd əlavə edir. Klaviatura yalnız rəqəm və qeyd üçün açılır.

### 3.2 Növbə rəisi: növbə paneli (EK03-A)

![Növbə paneli](e2_sekiller/e2_03_reis_panel.png)

- Yuxarıda növbə ardıcıllığı: əvvəlki → cari → növbəti briqada (qrafikə görə).
- Cədvəl: post, operator, çeklist (Gözləyir / Doldurulur / Qəbul edildi / Problem var), “yox” cavabları tədbiri ilə, vaxt. Başlıqdakı say cədvəllə eynidir: `1/6 post qəbul edilib · 1 problem · 4 gözləyir`.
- **Baxılmalı:** operator “Növbə rəisinə dedim” və ya “Nasazlıq açıram” seçibsə, bənd burada görünür. “Baxıldı…” rəisin qeydini (ən azı 10 simvol) istəyir. “Nasazlıq aç” bəndin məlumatı ilə dolu nasazlıq formasını açır (E4); nasazlıq açılan bənd bu blokdan çıxır, “Yox” sütununda nasazlığa keçid görünür.
- Briqadanın texnikləri, “Növbəni təhvil ver →” və “Yenilə”.
- Sistemdə aktiv növbə yoxdursa (ilk növbə), rəis “Briqada A-nın növbəsini aç” düyməsini görür.

### 3.3 Növbəti briqadanın rəisi təhvili qəbul edir (EK03-A)

![Təhvili oxuyur](e2_sekiller/e2_05_reis_b_tehvili_oxuyur.png)

![Qəbuldan sonra](e2_sekiller/e2_06_reis_b_panel.png)

- Əvvəlki növbənin təhvili: kim, nə vaxt verdi, istehsal, xəttdəki son məhsul, dayanmalar, açıq nasazlıqlar, davam edən işlər, baxılmamış problemlər, qeyd.
- Son məhsul südlü və ya ağdırsa: “Allergen: süd” və “Tünd şokolada keçməzdən əvvəl allergen təmizləməsi lazımdır (A1 qərarı №4)”.
- “Təhvili qəbul edirəm, növbəni aç” əvvəlki növbəni bağlayır, yenisini “qəbulda” açır; sonra panel görünür, təhvil kartı solda “Qəbul edildi” ilə qalır.

### 3.4 Növbə təhvili (EK04)

![Təhvil forması](e2_sekiller/e2_04_tehvil_forma.png)

- Yuxarıda “Verir” və “Alır”: alan briqada B2 qrafikinə görə hesablanır, adı qrafikdəki rəisdir.
- Sahələr: istehsal, kq (tünd, südlü, ağ; olmayıbsa 0) · xəttdəki son məhsul · əl ilə dayanmalar (səbəb, başlama, bitmə; cəmi dəqiqə özü hesablanır) · növbəti növbəyə qeyd (yoxdursa “yoxdur”).
- “Qaralama saxla” yarımçıq formanı saxlayır. “Təhvil ver” əvvəlcə formanı yoxlayır, sonra təsdiq soruşur (brauzer pəncərəsi yox, səhifədə). Təhvildən sonra forma bağlanır.
- Sağda növbəti briqadaya avtomatik keçənlər (açıq nasazlıqlar, davam edən işlər, baxılmamış problemlər) və növbənin xülasəsi.

### 3.5 Tarixçə və başqa briqadanın növbəsi

![Tarixçə](e2_sekiller/e2_07_tarixce_detal.png)

![Başqa briqada](e2_sekiller/e2_08_basqa_briqada.png)

- Tarixçə: növbələrin siyahısı, hər növbənin səhifəsində təhvil: kim verdi, kim qəbul etdi, istehsal, dayanmalar, qeyd.
- Aktiv növbə başqa briqadanındırsa, ekran bunu deyir (E1 başqa briqadanın növbəsini göstərmir).

## 4. Necə yoxlamaq

```bash
python -m unittest tests.test_e2 -v      # 19 test
python -m unittest discover tests        # hamısı: 110 test
```

Əl ilə (demo sıfırdan, köhnə növbələr qarışmasın deyə baza yenidən yaradılır):

```bash
rm -f instance/zavod.db
SEED_PASSWORD='Sinaq2026' python seed.py
python -m flask run --port 5001
```

1. `nov_reis_a` → Növbə → “Briqada A-nın növbəsini aç”.
2. `oper_a1` (başqa brauzerdə və ya gizli pəncərədə) → Növbə → P04 → bəndlər; birinə “Yox”, qeyd, “Növbə rəisinə dedim” → “Postu qəbul etdim”.
3. `nov_reis_a` → paneldə P04 “Problem var”, “Baxılmalı” → “Baxıldı…”.
4. `nov_reis_a` → Təhvil → istehsal, son məhsul “Südlü”, dayanma, qeyd → “Təhvil ver” → “Bəli, təhvil ver”.
5. `nov_reis_b` → Növbə → təhvili oxuyur → “Təhvili qəbul edirəm, növbəni aç”.
6. Tarixçə → növbə №1.

Brauzerdə (Chrome, Playwright) yoxlanıb: yuxarıdakı axın, 1024×768 planşet və 1440 px kompüter, tutulmuş post, rəqəm 0, boş təhvil formasında xəbərdarlıq, təsdiqdən imtina, başqa briqadanın növbəsi, öz növbəsi təhvildə, sessiya bitəndə giriş səhifəsi. Səhifədə JavaScript xətası olmayıb.

## 5. Qərarlar

- **Növbənin saatı:** növbə başlama vaxtına ən yaxın dəyişməyə bağlanır (07:00, 15:00, 23:00): 06:50-də açılan növbə də “Növbə 1, 07:00–15:00”-dır.
- **Növbəti briqada (B2):** Növbə 1 → 2 və 2 → 3 növbəti hərfə, Növbə 3 → 1 iki hərf sonraya keçir (A, B, C, E, A, B, D…). Bu yalnız göstərilir: E1 təhvili istənilən başqa briqadanın rəisinə qəbul etdirir.
- **Rəisin “Baxıldı” qeydi:** ən azı 10 simvol (B5 README, qərar 2). E1 3 simvol qəbul edir, ekran 10 istəyir.
- **Rəqəm bəndində 0:** E1 0-ı “yox” sayır (bölmə 6, №1), ona görə ekran 0 yazılanda qısa izah istəyir və tədbiri “özüm” göndərir. E1 düzələndə bu yer `novbe.js`-də silinir (şərhlə işarələnib).
- **E4 ilə əlaqə (qərar 2):** operator “Nasazlıq açıram” deyibsə, “Postu qəbul etdim”dən sonra nasazlıq forması bəndin qeydi ilə dolu açılır; bəndin altında “Nasazlıq kartını aç →”, nasazlıq açılandan sonra “Nasazlıq №… →” görünür. Təhvil ekranlarındakı açıq nasazlıqlar kartlarına keçiddir. Ətraflı: `docs/e4_nasazliq_ekranlari.md`.
- **Təhlükəsizlik:** ekran HTML sətirləri yığmır, yalnız element və mətn yaradır; səhifəyə verilən JSON-da `<` qaçırılır. Hər ikisi testlə yoxlanır. POST sorğuları E1-in CSRF tokeni ilə gedir; sessiya bitəndə ekran giriş səhifəsinə keçir.

## 6. E1 üçün qeydlər (T2, T4)

E2 bunları dəyişmədən işləyir; E1 düzəldilsə, ekran daha yaxşı olar.

1. **Rəqəm cavabı 0 “yox” sayılır.** `_get_post_state`, `accept_post` və `_get_pending_review_items` mənfi cavabı `lower(cavab) IN ('xeyr','yox','no','0','false')` ilə tapır. Ona görə “Z09 hazır məhsul qalığı: 0 kq” kimi normal cavabda post qeydsiz qəbul edilmir. Təklif: yalnız `cavab = 'yox'` yoxlansın (Hə/Yox cavabları onsuz da `he`/`yox`-a çevrilir).
2. **Rəqəm 1 və 0 “yes”/“no” kimi qaytarılır.** `_to_api_answer` bütün cavablara tətbiq olunur. Təklif: yalnız `he_yox` bəndlərinə. E2 rəqəm bəndində geri çevirir.
3. **Operator əvvəlki növbənin təhvilini görmür.** EK03-B-də post seçiləndə “əvvəlki növbənin bu post üzrə təhvili” göstərilməlidir, amma OPER başqa briqadanın növbəsini oxuya bilmir (403). Təklif: son bağlanmış təhvili oxumağa icazə və ya ayrıca endpoint.
4. **Qəbul edən rəis qəbul etdiyi təhvili sonra görmür.** Növbə bağlananda o başqa briqadanındır (403). E2 onu səhifə yenilənənə qədər saxlayır. Təklif: `handovers.qebul_eden_id = cari istifadəçi` olanda oxumağa icazə.
5. **Yarımçıq işlər təhvildən sonra itir.** `_get_ongoing_work` yalnız `davam_edir` qaytarır; “Təhvil ver”dən sonra işlər `yarimciq` olur və qəbul edən rəis onları görmür (şəkil 3.3-də “Davam edən işlər (0)”). B5 qərar 1-ə görə EK03-A və EK12 `yarimciq` işləri göstərməlidir.
6. **Nasazlıq dayanmaları təhvildə yoxdur.** E1 yalnız əl ilə yazılan dayanmaları (`handover_stops`) verir; EK04-də nasazlıq dayanmaları avtomatik görünməlidir. E4-dən sonra.
7. **İkinci operator (P06, 2 nəfər).** Operator posta yalnız cavab yazanda qeyd olunur. Birinci operator bütün bəndləri cavablayıbsa, ikinci “Postu qəbul etdim” basa bilər, amma postun operatoru kimi görünmür. Postun qəbul vaxtı da saxlanmır (panel son cavabın vaxtını göstərir).
8. **`/api/shifts/posts` giriş yoxlamır.** Başqa briqadanın operatoru aktiv növbənin postlarını və operator adlarını görə bilir (`/api/shifts/current` isə 403 verir). Təklif: eyni `_ensure_shift_access`.

## 7. Hələ yoxdur

- AI xülasə (F3, seçimli; API açarı olarsa).
- Növbənin xülasəsində “nasazlıqlar açılıb/bağlanıb” və “anbar məxaric” (E4, E5).
- Operator ekranında “əvvəlki növbənin təhvili” kartı (bölmə 6, №3).
