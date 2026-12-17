# C1 / T1 — Operator postları: qərarlar və səbəblər

Mənbələr: B1 (`01_zonalar.csv`, `00_razilasma.md`, `02_proses_axini.md`), B3 (`05_qurgular.csv`). Fayllar: `06_postlar.csv`, `07_ceklist.csv`.

## Post qaydası

Post operatorun növbə boyu cavabdeh olduğu yerdir. Bir operator bir neçə zonanı belə idarə edə bilər:

1. **Bir axın.** Zonalar prosesdə yan-yanadır, material bir zonadan digərinə birbaşa keçir.
2. **Xam və təmiz ayrıdır.** Xam zonanın (Z01, Z02) operatoru növbə boyu təmiz zonaya (Z03–Z08) keçmir. Buna görə P01 ilə P02 ayrı postdur.
3. **Anbar zonaları B2 qərarına görə yaxın istehsal postuna bağlanır** (qrup, 30.11). Ayrıca anbar işçisi yoxdur: Z01 → P01, Z10 və Z20 → P03, Z09 və Z11 → P06.
4. **Allergen nəzarəti bir operatordadır.** Süd tozunu açıq dozalayan operator (P03) onun saxlandığı Z20-yə də cavabdehdir.
5. **Yük.** Bir operatora 3–6 qurğu düşür, təxmini yük hesablanmayıb. Hamısı fərziyyədir (menbe: fərziyyə).

## Postlar (nəticə)

| Post | Zonalar | Növbədə nəfər | Vəzifə |
|---|---|---:|---|
| P01 Qəbul, təmizləmə və qovurma | Z01, Z02 | 1 | OPER |
| P02 Çatlatma və qabığın ayrılması | Z03 | 1 | OPER |
| P03 Dozalama, üyütmə və rafina | Z04, Z10, Z20 | 1 | OPER |
| P04 Konşlama | Z05 | 1 | OPER |
| P05 Temperləmə və qəlibləmə | Z06, Z07 | 1 | OPER |
| P06 Qablaşdırma | Z08, Z09, Z11 | 2 | OPER |
| P07 Ehtiyat hissə anbarı (gündüz) | Z12 | 1 (yalnız 07:00–15:00) | ANBARDAR |

Hər növbədə 7 operator (P01–P06), gündüz əlavə 1 anbardar. Bu rəqəm C3-də növbə rəisi və texniklərlə birlikdə kadr hesabına daxil olur.

## Postu olmayan zonalar (post_var = xeyr) və səbəb

| Zona | Səbəb |
|---|---|
| Z13 Laboratoriya | Laborant gündüz heyətidir (LABORANT), operator postu deyil. Nümunəni operatorlar götürür, allergen keçidində təmizləməni laborant təsdiqləyir. |
| Z14 Utilitlər otağı | Daimi operator yoxdur. Qurğular avtomatik işləyir, nəzarət növbəli texniklərin (ELEKTRIK, AVTOMAT, MEXANIK) dövri turu ilə aparılır. Z14-də A kritiklikli qurğu var (qazan, nasoslar, soyuducu qurğu), ona görə bu tur C3-də növbə heyətinə daxil edilməlidir. |
| Z15 Soyunma və gigiyena | İstehsal prosesi yoxdur, keçid zonasıdır. Gigiyena yoxlaması hər postun çeklistinin birinci bəndindədir. |
| Z16 Ofis və idarəetmə | İnzibati sahədir, əməliyyat işi yoxdur. |
| Z17 Qabıq və tullantı sahəsi | Daimi iş yoxdur, qabıq qapalı konteynerdədir. Z17-CNV-01 qurğusu P02-yə aiddir. Konteyneri P01 operatoru çıxarır (xam sinif tullantı sahəsinə təmiz zonanı pozmadan girə bilir). |
| Z18 Yükləmə | Yükləmə yalnız göndəriş zamanı olur, daimi operator yoxdur. Z09-dan buraxılışı (FEFO/FIFO, partiya) P06 operatoru verir. |
| Z19 Təmizləmə və sanitariya materialları | Kilidli saxlanma otağıdır, işçi daimi orada olmur. |

## Açıq məsələlər (qrupla və T2 ilə)

1. **P06-da 2 nəfər** gücə (1500 kq/gün, qrup hələ təsdiqləməyib) bağlı fərziyyədir. Güc dəyişərsə, bu rəqəm də dəyişir.
2. **Ağ şokolad kampaniyası:** ağ şokolad Z02 və Z03-dən keçmir (A1 №3), bu zaman P01 və P02 operatorlarının yükü azalır. Onların başqa postlara köməyini və ya ayrıca saxlanmasını T2 C3-də həll edir.
3. **P07 gündüz postudur.** D5-in “hər postun hər növbədə operatoru var” yoxlamasında bu istisnadır (B1 qərar 4).
4. **Z14 turu:** texniklərin növbəli olub-olmadığı B2-dən (`03_vezifeler.csv`) asılıdır. Növbəli deyillərsə, Z14-ə post lazım ola bilər və `post_var` dəyişər.
5. **Operatorun yeri** (`yer` sütunu) mətn kimi verilib. D3-də planda nöqtə kimi qoyulacaq.

## Çeklistlər

`07_ceklist.csv`: hər postda 5–8 bənd (P07 gündüz anbardar üçün 5), növbə qəbulunda doldurulur. Rəqəm bəndlərinin yalnız vahidi yazılıb (°C, kq): hədd dəyərləri uydurulmayıb, onları texnoloji kart verəndə əlavə olunacaq. Süd allergeni bəndləri P03, P04, P05, P06-dadır.
