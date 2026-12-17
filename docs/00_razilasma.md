# 00 — Razılaşma qərarları (işçi qeyd)

**Status: mənbələrlə yekun yoxlama gözləyir.** Bu fayl cari söhbətdə verilmiş rəy və B5 EK10 ekran eskizinə əsaslanan işçi qeydidir. B5 PDF özü məlumatlarının nümunə/fərziyyə olduğunu bildirir; A1, D3, T2, T3 və əvvəlki 00_razilasma.md nüsxələri tələb olunur.

## Qəbul edilən işçi qərarlar

1. **Rejim:** 24/7, 3 növbə × 8 saat (29.11 qərarı). Növbə saatları: 07:00–15:00, 15:00–23:00, 23:00–07:00; briqada təhvili A → B → C → A.
2. **Məhsuldarlıq:** A1 №8 üçün 500 kq/gün bir 8 saatlıq növbə kimi qəbul edilir (rəy). Eyni növbəlik gücü dəyişməz saxlayaraq 24 saat üçün 1,500 kq/gün hədəfi hesablanır: 500/8 = 62.5 kq/saat; 62.5×24 = 1,500. Əvvəlki 250 kq/saat fərziyyəsi ləğv edilir; bu güc 6,000 kq/gün edərdi və A1 göstəricisi ilə uzlaşmır. T3 qurğu seçimini, T2 operator sayını bu 1,500 kq/gün layihə hədəfinə görə yenidən yoxlamalıdır.
3. **Anbar postları:** Z09 hazır məhsul, Z10 şəkər/kakao yağı və Z11 qablaşdırma materialı anbarlarında ayrıca növbəli işçi postu yoxdur (`post_var=xeyr`). Anbardar gündüz işləyir və Z12 ehtiyat hissə anbarına baxır (`post_var=bəli`). Növbə öncəsi material komplektləşdirməsi işçi fərziyyəsidir; 24/7 material verilişi T2/prosedurda təsdiq edilməlidir.
4. **Allergen:** süd tozu Z20-də ayrıca və nişanlı saxlanır. Z04/Z05-də açıq dozalanma olduğu üçün CSV allergeni `süd` göstərir. Növbə ardıcıllığı və məcburi təmizləmə tətbiq olunur.
5. **Axın:** qüsurlu plitələrin icazəli, izlənə bilən və eyni reseptli geri dönüşü Z07/Z08 → Z06 temperləmədir; Z09/Z18-dən geri dönüş yoxdur.
6. **Paxlanın hazırlanması:** A1 mərhələ 1 olan təmizləmə/qovurma Z02-yə əlavə edilib; sıralama xətti və ələk nəzərə alınıb.

## Sahə müqayisəsi və açıq qərarlar

- Cari B1 CSV zona cəmi **937 m² hesablanıb**. Süd tozu anbarı üçün 15 m² Z10-un əvvəlki 65 m² sahəsindən ayrılıb; bu, cəmi artırmır.
- **Konşlama:** rəyə görə A1-də 90 m², hazırkı B1 zonası Z05-də 55 m²; fərq = −35 m². EK10 ekran eskizi də 90 m² göstərir, lakin həmin B5 sənədi rəqəmlərin nümunə olduğunu bildirir. Bu sahə dəyişikliyi üçün təsdiqlənmiş avadanlıq yerləşim hesabı yoxdur.
- **Keçidlər:** rəyə görə A1-də 100 m² keçid sahəsi var; cari B1 zonalar CSV-sində ayrıca sahə/zonası yoxdur. 937 m² cəminin bu 100 m²-ni ehtiva edib-etmədiyi məlum deyil. Təsdiqlənmədən nə 100 m²-ni əlavə edib ümumi sahəni 1,037 m² adlandırmaq, nə də onu mövcud zonalara paylamaq düzgün deyil.
- Qalan zonaların A1 sahə dəyərləri, Z10/Z20 bölünməsi, Z02/Z03 sahələrinin xammal mərhələlərinə bölgüsü və 937 m²-nin xalis/brüt tərifi A1/D3 ilə sətir-sətir tutuşdurulmalıdır.
- Buna görə hazırkı 937 m² **B1 CSV-nin hesablanmış cəmidir**, lakin A1/D3 ilə təsdiqlənmiş bina sahəsi kimi qəbul edilmir.

## Təsdiq üçün tələb olunan mənbələr

- `A1` — proses mərhələləri, güc və ilkin sahə cədvəli.
- `D3` — miqyaslı yerləşim və keçidlərin 100 m² sahə hesabı.
- `T2` — 24/7 növbələr üzrə kadr və anbardar/material təminatı.
- `T3` — sıralama xətti, ələk, qovurma, üyütmə, konşlama, temperləmə və qablaşdırma qurğularının tutumu/ölçüsü.
- Mövcud `00_razilasma.md` — bu işçi qeydi mövcud razılaşmanı əvəz etməsin deyə, əvvəlki nüsxə ilə birləşdirilməlidir.
