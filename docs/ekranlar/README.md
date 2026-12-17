# B5 · Ekran siyahısı və eskizlər

**Sahibi:** T5 · **Gözləyir:** A1 · **Açır:** C2 (T2, səlahiyyət matrisi), C7 (T5, `base.html` və `login.html`)
**Vəziyyət:** qaralama v0.5 · 08.12: kodlar real fayllarla tutuşduruldu — qurğular B3-ün `05_qurgular.csv`-sinə görə (Z05-də 5 qurğu: KON, CEN, NAS, TRZ, BRK; EK06-A, EK09, EK10), post adları və zonaları C1-in `06_postlar.csv`-sinə görə (EK03-A, EK03-B, EK10, EK11; P06-da növbədə 2 nəfər, EK10-da P07 anbardar postu), EK06-B və EK09-da köhnə zona adı düzəldildi; komponent və ehtiyat hissə kodları C4-ün `11_komponentler.csv` və C5-in `12_ehtiyat_hisseler.csv` faylları ilə tutuşduruldu (EK08: olmayan `Z02-QOV-01-FN01` → `Z02-QOV-01-BL01`, #412-də kipləyiciyə uyğun `SP-KIP-0001`; EK07: hissə adları C5-dəki kimi; EK09: reduktorun atributları C4-dən), `eskizler.pdf` yenidən yükləndi · 02.12: B1-in yeni versiyasına uyğunlaşdırıldı — 20 zona, adlar, sahələr və allergen (EK09, EK10, EK11), Z05-də yalnız konşlama qurğuları (rafinator və tərəzi B1-ə görə Z04-dədir), P05 → Z06, Z07 · 30.11 (axşam): B2-nin qrup qərarları tətbiq edildi — 5 briqada (A–E), gündüz heyəti, anbar postları, allergen keçidi (bölmə 7) · 30.11: T2 eskizləri yoxladı (bölmə 6), onun qeydlərinə görə EK03-B, EK04, EK08, EK12 və EK13 dəqiqləşdirildi (qərar 1–3 yeniləndi, 5–6 əlavə olundu) · 29.11: 24/7 rejim (07–15, 15–23, 23–07) və T5-in ilk 4 qərarı
**Eskizlər:** [Design kətanı](https://claude.ai/artifact/DJVYCJVZi3Uf1ap5DXRAfm) (hələlik yalnız sahibinə açıqdır, qrupa paylaşın) · bu qovluqda `eskizler.pdf`

> Eskizlərdəki adamlar, nasazlıqlar və rəqəmlər **nümunədir**, yalnız formatı göstərir. Zonalar (B1, `01_zonalar.csv`), qurğular (B3, `05_qurgular.csv`), postlar (C1, `06_postlar.csv`), komponentlər (C4, `11_komponentler.csv`) və ehtiyat hissələr (C5, `12_ehtiyat_hisseler.csv`) isə real fayllardandır, 08.12-də tutuşdurulub. Real dəyərlər T1 (01, 06, 07), T2 (03, 13) və T3 (05, 11, 12, 14, 15) CSV fayllarından gələcək. EK09-dakı reduktorun atributları C4-dəndir; yağ tipi və həcmi yoxlamada T3-dən istənən kimi iki ayrı atributdur (`yag_tipi`, `yag_hecmi_L`).

## Qısaca

- Tapşırıqdakı 11 ekranın hamısının eskizi var. Qrup daha 2 ekranı təsdiqləyib, onlar tapşırıq xəritəsinə əlavə olunur: EK12 İş jurnalı və EK13 İstifadəçilər. Səbəb: `09_selahiyyet.csv`-də bu modullar, bazada `work_logs` və `users` cədvəlləri var.
- 3 ekranın iki variantı ayrıca çəkilib: EK02 (operator, mexanik), EK03 (A: növbə rəisi, B: operator), EK06 (A: yeni nasazlıq, B: icra və bağlama). Cəmi 16 eskiz və 1 ekran xəritəsi.
- Operator ekranları planşet üçündür (1024×768, böyük düymələr), qalanları kompüter üçündür (1280×800). Səbəb: E2 meyarına görə operator çeklisti planşetdə 2 dəqiqəyə doldurmalıdır. Ölçülər fərziyyədir.
- Demo ssenarisinin 8 addımının hər biri ekrana bağlanıb (bölmə 5).
- URL-lər təklifdir, T4 ilə razılaşdırılır.
- Kətanda düymələr ekranlar arasında keçid edir (Play rejimi): T2 ilə yoxlamada demo ssenarisini klikləyib keçmək olar.
- **İş rejimi (qrup qərarı, 29.11):** zavod 24/7 işləyir, 3 növbə × 8 saat — Növbə 1: 07:00–15:00, Növbə 2: 15:00–23:00, Növbə 3: 23:00–07:00; 5 briqada (A–E) 5 günlük dövrlə işləyir: hər briqada 3 gün işləyir, 2 gün istirahət edir (B2, qrup qərarı 30.11). Eskizlərdəki demo günü (29.11) dövrün 1-ci günüdür, təhvil ardıcıllığı D → A → B → C (qaydalar bölmə 2-də).
- Hər ekranda anın tarixi və saatı yazılıb, çünki eskizlər demo gününün müxtəlif anlarıdır. Ona görə eyni nasazlığın müddəti fərqlənir: #418-in dayanması 10:54-də 12 dəq (EK05, EK10), 11:15-də 33 dəq (EK11), bağlananda, 11:27-də 45 dəq (EK06-B, EK04).
- **30.11 dəqiqləşdirmələri** (bölmə 7): yarımçıq işlər EK04, EK03-A və EK12-də bir qayda ilə işləyir (qərar 1); “yox” cavabının hər tədbirindən sonra nə baş verdiyi yazıldı (qərar 2); ehtiyat hissəni texnikin təsdiqsiz götürməsi təsdiqləndi, komponent və ehtiyat hissə kodlarının fərqi göstərildi (qərar 3); təhvil məlumatının necə saxlandığı (qərar 5); EK13 layihədə qalır (qərar 6). Bazaya bütün dəyişikliklər bölmə 7-də bir cədvəldədir (T4 üçün).

## 1. Ekran siyahısı

*Texniklər* = ELEKTRIK, AVTOMAT, MEXANIK.

| Kod | Ekran | URL (təklif) | Kim görür | Modul | Demo addımı | Quran tapşırıq |
|---|---|---|---|---|---|---|
| EK01 | Giriş | `/login` | hamı | — | 1 | C7, D4 |
| EK02 | Ana panel (rola görə) | `/` | hamı; BAS_MUH üçün EK11 açılır | — | 1, 2, 4 | C7 |
| EK03 | Növbə qəbulu (A: növbə rəisi, B: operator) | `/novbe/qebul` | OPER, NOV_REIS | növbə | 1, 7 | E1, E2 |
| EK04 | Növbə təhvili | `/novbe/tehvil` | NOV_REIS | növbə | 7 | E1, E2 |
| EK05 | Nasazlıqlar | `/nasazliq` | OPER, NOV_REIS, texniklər, LABORANT, BAS_MUH | nasazlıq | 4 | E4 |
| EK06 | Nasazlıq kartı (A: yeni, B: icra və bağlama) | `/nasazliq/yeni`, `/nasazliq/<id>` | EK05 ilə eyni | nasazlıq | 2, 3, 4, 6 | E4, E6, F1 |
| EK07 | Anbar qalıqları | `/anbar` | ANBARDAR, texniklər, NOV_REIS, BAS_MUH | anbar | 5 | E5 |
| EK08 | Anbar hərəkəti | `/anbar/hereket` | ANBARDAR; texniklər yalnız məxaric | anbar | 4, 5 | E6 |
| EK09 | Struktur: zona → qurğu → komponent | `/struktur` | hamı | struktur | — | E3 |
| EK10 | Zavod planı | `/plan` | hamı | struktur | 8 | D3, E8 |
| EK11 | İdarə paneli | `/idare` | BAS_MUH; NOV_REIS oxuyur | hamısı, yalnız oxuma | 5, 8 | F4 |
| EK12 | İş jurnalı | `/jurnal` | OPER, texniklər, LABORANT (allergen təsdiqi), NOV_REIS, BAS_MUH | iş jurnalı | — | E1, E2 (xəritəyə əlavə olunur) |
| EK13 | İstifadəçilər | `/admin/istifadeciler` | ADMIN; BAS_MUH oxuyur | istifadəçilər | — | D4 (xəritəyə əlavə olunur) |

## 2. Ümumi şablon (C7 üçün)

- **Başlıq zolağı** (bütün ekranlarda): platformanın adı · rola görə menyu · növbə nişanı (məs. “Briqada A · 07:00–15:00 · açıq”, dəyər açıq növbədən gəlir) · 🔔 xəbərdarlıq sayı · istifadəçinin adı və vəzifəsi · Çıxış.
- **Planşet:** düymə hündürlüyü ən azı 48 px, mətn ən azı 16 px; açılan siyahı əvəzinə böyük kartlar.
- **Status rəngləri** bütün ekranlarda eynidir və rəngin yanında həmişə mətn də yazılır:
  - nasazlıq: açıq — narıncı, qəbul edildi və icrada — mavi, bağlandı — boz;
  - dayanma və minimumdan aşağı qalıq — qırmızı, qalıq düz minimumdadırsa — narıncı;
  - planda zona: nasazlıq yoxdur — yaşıl, açıq nasazlıq — narıncı, dayanma — qırmızı.

**Növbə qaydaları** (bütün ekranlar üçün)

- Zavod 24/7 işləyir: Növbə 1 07:00–15:00, Növbə 2 15:00–23:00, Növbə 3 23:00–07:00. 5 briqada (A–E) 5 günlük dövrlə işləyir: hər briqada ardıcıl 3 gün işləyir (Növbə 1 → 2 → 3), sonra 2 gün istirahət edir (B2). Təhvil qrafikə görə növbəti briqadaya verilir, sabit A → B → C zənciri yoxdur.
- Eyni vaxtda yalnız bir aktiv növbə olur. Hər növbədə başlama və bitmə vaxtı, briqada və növbə rəisi yazılır (`shifts`).
- Təhvil: əvvəlki növbə “təhvildə” olur; növbəti briqadanın rəisi qəbul edəndə əvvəlki növbə bağlanır, yenisi açılır. Statuslar: qəbulda → açıq → təhvildə → bağlı.
- Növbə bağlananda heç nə silinmir: açıq nasazlıqlar, yarımçıq işlər və rəisin baxmadığı “yox” bəndləri növbəti briqadaya keçir. Onlar kopyalanmır, öz cədvəllərindən statusa görə seçilir (qərar 1, 2, 5).
- Ekranlardakı briqada, növbə və saat açıq növbədən gəlir; eskizlərdəki dəyərlər nümunədir.
- Gündüz heyəti (BAS_MUH, ANBARDAR, LABORANT, ADMIN) növbəyə bağlı deyil, briqadası “gündüz” yazılır. Hamısı 07:00–15:00 işləyir: ANBARDAR, LABORANT və ADMIN həftədə 7 gün (hər vəzifədə 2 nəfər), BAS_MUH 5 gün; həftəsonu idarə panelinə və xəbərdarlıqlara Növbə 1-in rəisi baxır (B2).

**Rola görə menyu**

| Rol | Menyu |
|---|---|
| OPER | Ana panel · Növbə · Nasazlıqlar · İş jurnalı · Struktur · Plan |
| NOV_REIS | Ana panel · Növbə · Nasazlıqlar · İş jurnalı · Anbar · Struktur · Plan · İdarə paneli |
| ELEKTRIK, AVTOMAT, MEXANIK | Ana panel · Nasazlıqlar · İş jurnalı · Anbar · Struktur · Plan |
| ANBARDAR | Ana panel · Anbar · Struktur · Plan |
| LABORANT | Ana panel · Nasazlıqlar · İş jurnalı · Struktur · Plan |
| BAS_MUH | İdarə paneli · Növbə · Nasazlıqlar · İş jurnalı · Anbar · Struktur · Plan · İstifadəçilər |
| ADMIN | Ana panel · İstifadəçilər · Struktur · Plan |

## 3. Ekranlar ətraflı

### EK01 · Giriş
- **Kim:** hamı. Girişsiz heç bir səhifə açılmır.
- **Sahələr:** login, parol. **Düymə:** Daxil ol.
- **Xəta:** “Login və ya parol səhvdir.” Hansı sahənin səhv olduğu deyilmir.
- **Sonra:** rola görə EK02 açılır, BAS_MUH üçün EK11.
- “Parolu unutdum” düyməsi yoxdur: parolu ADMIN sıfırlayır (EK13).
- **Məlumat:** `users`.

### EK02 · Ana panel
Hər rol yalnız öz bloklarını görür. Eskizdə 2 variant var: OPER (demo 1–2) və MEXANIK (demo 4). Operator eskizində post qəbul edilmiş vəziyyət çəkilib. Post qəbul edilməyibsə, blokda “Post qəbul edilməyib” statusu və aktiv “Növbəni qəbul et” düyməsi olur; iki vəziyyət eyni anda görünmür.

| Rol | Bloklar |
|---|---|
| OPER (planşet) | Mənim növbəm: briqada, növbə və saat, post, çeklist → “Çeklistə bax”; növbə qəbul edilməyibsə “Növbəni qəbul et” · böyük “Nasazlıq bildir” düyməsi · postumdakı açıq nasazlıqlar |
| Texniklər | Briqada və növbə · yalnız bu növbəyə aid, ona ötürülən nasazlıqlar (bu növbədə açılan və təhvil ilə keçən) → “Qəbul et” · mənim işlərim · iş jurnalı · xəbərdarlıqlar |
| NOV_REIS | Postlar qəbul edilibmi (EK03-A-nın xülasəsi) · bütün açıq nasazlıqlar · “Növbəni təhvil ver” · xəbərdarlıqlar |
| ANBARDAR | Minimumdan aşağı hissələr · son hərəkətlər · “Mədaxil” |
| LABORANT | “Nasazlıq bildir” · bildirdiklərim · allergen təsdiqi (EK12) |
| ADMIN | İstifadəçilər (EK13) keçidi |
| BAS_MUH | Ana panel əvəzinə EK11 açılır |

### EK03 · Növbə qəbulu
**A — Növbə rəisi.** Növbəti briqadanın rəisi əvvəlki növbənin təhvilini oxuyur: kim verdi (briqada, növbə, saat, rəis), istehsal, dayanmalar, açıq nasazlıqlar, yarımçıq işlər, qeyd. Yuxarıda növbə ardıcıllığı görünür: əvvəlki → yeni → növbəti briqada (məs. A 07:00–15:00 → B 15:00–23:00 → C 23:00–07:00). “Təhvili qəbul edirəm” düyməsi əvvəlki növbəni bağlayır, yenisini açır. Sonra növbə paneli görünür: hər post üçün yeni briqadanın operatoru, çeklist vəziyyəti (gözləyir / qəbul edildi / problem var) və “yox” cavabları. Başlıqdakı say cədvəllə eynidir: qəbul edilib / problem / gözləyir (məs. 4/6 · 1 problem · 1 gözləyir). Operator “Növbə rəisinə dedim” seçibsə, bənd cədvəlin altında “Baxılmalı” blokuna düşür: rəis **Nasazlıq aç** (EK06-A dolu açılır) və ya **Baxıldı** (qeyd məcburi) seçir (qərar 2).

**B — Operator (planşet).** Briqadası və növbəsi yuxarıda görünür. Postunu seçir → çeklist bəndlərinə cavab verir (hə/yox və ya rəqəm + vahid) → “Postu qəbul etdim”. Növbə dəyişəndə yeni briqadanın hər operatoru öz postunu qəbul edir; qəbul edilməyən post “qəbul gözləyir” görünür.

- **Qaydalar (E1):** əvvəlki növbə təhvil verilməyibsə yeni növbə açılmır; eyni vaxtda yalnız bir aktiv növbə olur. “Yox” cavabında “Nə gördünüz?” qeydi (ən azı 10 simvol) və tədbir seçimi məcburidir; bunlar olmadan düymə aktiv olmur. Hər tədbirdən sonra sistemdə nə baş verdiyi qərar 2-dədir.
- Operator postu seçəndə əvvəlki növbənin bu post üzrə təhvili görünür: qeyd, açıq nasazlıqlar, xəttdəki məhsul.
- 2 dəqiqə hədəfi (E2): bütün bəndlər bir ekrandadır, klaviatura yalnız rəqəm və qeyd üçün açılır.
- İş rejimi 24/7, 3 növbə × 8 saat, 5 briqada: təhvil qrafikə görə növbəti briqadanın rəisinə verilir.
- **Allergen bəndi (qrup qərarı, 30.11):** “Allergen təmizləməsini laborant təsdiqləyib”. Keçid yalnız gündüz olur, laborant təsdiqini EK12-də qeyd kimi yazır; gecə məhsul dəyişmir.
- **Məlumat:** `shifts`, `posts`, `checklist`, `shift_checks` (+ `tedbir`, `nasazliq_id`, `reis_qeyd`), `handovers`.

### EK04 · Növbə təhvili
- **Kim:** NOV_REIS yazır, BAS_MUH oxuyur.
- **Verən və alan:** yuxarıda cari növbə (briqada, növbə, saat, rəis) və təhvili alan növbəti briqada görünür, məs. A (07:00–15:00) → B (15:00–23:00).
- **Sahələr:** istehsal, kq — hər məhsul ayrıca (tünd, südlü, ağ) · xəttdəki son məhsul (A1 qərarı №4: növbəti növbə allergen təmizləməsinin lazım olub-olmadığını bilsin) · dayanmalar (nasazlıqlardan avtomatik, planlı dayanma əl ilə əlavə olunur) · növbəti növbəyə qeyd.
- **Avtomatik keçir** (burada dəyişdirilmir): açıq nasazlıqlar · yarımçıq işlər · rəisin baxmadığı “yox” bəndləri. Təhvildən əvvəl ekranda bu növbənin “davam edir” işləri görünür; “Təhvil ver” basılanda onlar “yarımçıq” olur (qərar 1).
- **Düymələr:** Təhvil ver · Qaralama saxla · “AI xülasə” (seçimli, F3: yalnız API açarı olarsa; növbə rəisi redaktə edib təsdiqləyir, təsdiqlənən mətn qeydə düşür).
- **Necə saxlanır:** qərar 5. Təhvildən sonra forma bağlanır, heç nə silinmir.
- Məcburi sahələri T2 C2-də seçir; eskizdə `*` ilə təklif olunub.
- **Məlumat:** `handovers` (+ `son_mehsul`), `handover_production`, `handover_stops`, `faults`, `work_logs`, `shift_checks`.

### EK05 · Nasazlıqlar
- **Kim:** OPER öz bildirdiklərini və postundakı nasazlıqları; LABORANT yalnız öz bildirdiklərini (postu yoxdur, gündüz heyətidir); texniklər öz işlərini və onlara ötürülənləri; NOV_REIS və BAS_MUH hamısını görür.
- **Sekmələr:** texniklər üçün Mənim işlərim · Mənə ötürülən · Hamısı; OPER üçün Bildirdiklərim · Postumda; LABORANT üçün Bildirdiklərim.
- **Filtrlər:** status, zona, kimə (elektrik / avtomatika / mexanik), kritiklik, tarix, növbə (cari və ya əvvəlki); tag ilə axtarış.
- **Sütunlar:** №, qurğu, komponent, növ, kimə, status, dayanma, açılıb, texnik.
- **Sıra:** əvvəl dayanma olanlar, sonra kritiklik (A → C), sonra açılma vaxtı.
- **Düymələr:** + Yeni nasazlıq (→ EK06-A) · sətrə klik → EK06-B.
- **Məlumat:** `faults`, `equipment`, `fault_types`, `users`.

### EK06 · Nasazlıq kartı
**A — Yeni nasazlıq (planşet; demo 2–3).** Addım-addım: zona (operatorun postundan əvvəlcədən seçilir) → qurğu → komponent (böyük kartlar, “Bilmirəm” də var) → nasazlıq növü (kataloqdan, komponent kateqoriyasına görə) → təsvir → “Xətt dayanıb?” hə/yox → Göndər.
- “Kimə gedəcək” növə görə avtomatik göstərilir (`fault_types.kime_oturulur`).
- Sağ panel — **AI: oxşar keçmiş nasazlıqlar** (F1): ən oxşar 3 bağlı nasazlıq, onların həlli, oxşarlıq faizi və mənbə nasazlığa keçid. Altında: “AI yalnız təklif edir, qərarı siz verirsiniz.”

**B — İcra və bağlama (demo 4, 6).**
- Başlıqda: №, status, kritiklik, dayanma sayğacı.
- Status xətti: Açıq → Qəbul edildi → İcrada → Bağlandı; hər addımda kim və nə vaxt.
- Düymələr statusa və rola görə dəyişir: **Qəbul et** (həmin ixtisasın texniki) · **İşə başla** · **+ Ehtiyat hissə götür** (→ EK08 məxaric, nasazlığa bağlı) · **Bağla** · **Başqasına ötür** (NOV_REIS).
- Bağlama forması: səbəb\*, görülən iş\*, dayanma müddəti (dəq). Xətt dayanıbsa (EK06-A-da “hə”), müddət məcburidir: açılma vaxtından avtomatik hesablanır, düzəltmək olar. Dayanmayıbsa müddət 0-dır, yoxsa EK11-dəki “bu gün dayanma” xətti saxlamayan nasazlıqları da sayar.
- İşlədilən ehtiyat hissələr və AI paneli burada da görünür.
- **Məlumat:** `faults`, `fault_types`, `components`, `stock_moves`.

### EK07 · Anbar qalıqları
- **Kim:** ANBARDAR yazır; texniklər, NOV_REIS, BAS_MUH oxuyur.
- **Sütunlar:** kod, ad, kateqoriya, qalıq, vahid, min, max, rəf.
- Minimumdan aşağı olan sətir qırmızıdır və siyahının başında durur.
- **Filtrlər:** kod və ya ad ilə axtarış, kateqoriya, “yalnız minimumdan aşağı”.
- **Düymələr (ANBARDAR):** + Mədaxil · İnventarizasiya düzəlişi · sətrə klik → hissənin hərəkət tarixçəsi.
- Qalıq = `SUM(stock_moves.miqdar)`, ayrıca saxlanmır (E5).

### EK08 · Anbar hərəkəti
- **Sekmələr:** Məxaric · Mədaxil · Düzəliş · Tarixçə.
- **Məxaric** nasazlıq kartından açılır: nasazlıq № və komponent (dolu, dəyişmir) · ehtiyat hissə (komponentin əsas ehtiyat hissəsi təklif olunur, başqası da seçilə bilər) · indiki qalıq → sonrakı qalıq · miqdar · “Məxaric et”. Sonrakı qalıq minimumdan aşağıdırsa xəbərdarlıq mətni görünür; qalıq çatmırsa düymə bağlıdır.
- **Kim götürür (qərar 3, 30.11-də təsdiqləndi):** texnik özü, anbardar təsdiqləmir; anbardar hər səhər axşam və gecə növbələrinin məxaricini yoxlayır.
- **İki kod:** komponent kodu (`Z05-KON-01-GB01`) zavodda yeri göstərir, nasazlıq ona açılır; ehtiyat hissə kodu (`SP-RUL-0003`) anbardakı malı göstərir, məxaric ona yazılır. Ətraflı: qərar 3.
- **Mədaxil:** hissə, miqdar, sənəd və ya təchizatçı qeydi.
- **Düzəliş:** sistemdəki say, faktiki say, fərq, səbəb\*.
- **Tarixçə:** vaxt, hissə, növ, miqdar (+/−), nasazlıq № və onun komponenti, istifadəçi, qeyd. Komponent anbardarın səhər yoxlaması üçündür: hissənin nə üçün götürüldüyü kartı açmadan görünür. Anbardar üçün nasazlıq nömrəsi adi mətndir, çünki onun nasazlıq modulu yoxdur (C2, bölmə 8, bənd 4).
- **Məlumat:** `stock_moves`, `spare_parts`, `components`, `faults`.

### EK09 · Struktur
- **Kim:** hamı oxuyur. Platformada struktur dəyişdirilmir, dəyişiklik CSV + `seed.py` ilə edilir (D5 qaydası).
- 3 sütun: Zonalar → Qurğular (tag, ad, kritiklik) → Komponentlər, sonra komponent kartı. Hər komponent 3 klikdə açılır (E3 meyarı).
- Yuxarıda tag və ya ad ilə axtarış; yol: Zavod › Zona › Qurğu › Komponent.
- **Komponent kartı:** tag, ad, kateqoriya, atributlar (cədvəl), mənbə (link və ya “fərziyyə”), ehtiyat hissə kodu, qalıq və rəf, son nasazlıqlar.
- **Düymə:** Bu komponentdə nasazlıq aç (→ EK06-A, sahələr dolu).
- **Məlumat:** `zones`, `equipment`, `components`, `spare_parts`.

### EK10 · Zavod planı
- Zonalar ölçüyə uyğun, U formalı material axını, təkrar emal axını (qırıq xətt), postlar nöqtə ilə göstərilir (D3).
- **Görünüş düyməsi:** Vəziyyət (nasazlıq yoxdur / açıq nasazlıq / dayanma — E8) və ya Gigiyena sinfi (xam / təmiz / ümumi / tullantı).
- Zonaya klik → yan kart: kod, ad, sahə, funksiya, gigiyena sinfi, allergen nişanı, postlar və növbədəki operator, qurğular, açıq nasazlıqlar.
- Eskizdəki plan sxematikdir; real plan T1-in `02_plan_eskiz.png` faylından qurulur.
- Zonalar B1-dəndir: 20 zona, cəmi 937 m² (keçidlər ayrıca). Blokun sahəsi m²-yə təxminən mütənasibdir. Allergen nişanı B1-in `allergen` sütunundandır (Z04, Z05, Z20).
- Anbar zonaları (Z09, Z10, Z11, Z20) istehsal postlarına bağlıdır (B2): kartda həmin postun operatoru görünür.
- **Məlumat:** `zones` (+ `allergen`, B1), `posts`, `equipment`, `faults`, `shift_checks`.

### EK11 · İdarə paneli
- **Göstəricilər:** açıq nasazlıqlar (onlardan neçəsi dayanmalı), bu gün dayanma (dəq), minimumdan aşağı hissələr, cari növbə (briqada, saat) və növbəti briqada.
- **Bloklar:** Növbədəkilər (qərar 4: ad, vəzifə, post; gündüz heyəti ayrıca) · Açıq nasazlıqlar (kritikliyə görə) · Xəbərdarlıqlar (anbar və qaydalar, F2) · Mini plan (→ EK10) · Zonalar üzrə dayanma.
- Hər blokdan tam siyahıya keçid var (EK05, EK07, EK10). Bu ekranda heç nə yazılmır.

### EK12 · İş jurnalı
- **Niyə:** `09_selahiyyet.csv`-də “iş jurnalı” modulu, bazada `work_logs` var; qrup ekranı tapşırıq xəritəsinə əlavə edir (E1, E2). Təhvildəki “yarımçıq işlər” və A1 qərarı №4-dəki allergen təmizləməsinin qeydi buraya düşür.
- **Kim:** OPER və texniklər yazır; LABORANT allergen təmizləməsinin təsdiqini yazır (qrup qərarı, 30.11); NOV_REIS və BAS_MUH oxuyur.
- **Sahələr:** qurğu, iş, başlama, bitmə (boşdursa iş “davam edir”), qeyd; briqada və növbə avtomatik yazılır.
- **Yarımçıq işlər — EK04 ilə bir qayda (qərar 1):** təhvil veriləndə “davam edir” qeydləri bağlanır və “yarımçıq” olur. Yuxarıdakı “Əvvəlki növbələrdən keçən yarımçıq işlər” bloku EK04 və EK03-A-dakı siyahının eynisidir.
- **Düymələr:** Yadda saxla · Bitir (bitmə vaxtı indi yazılır, status “bitdi”) · Davam etdirirəm — yarımçıq iş üçün: sizin adınıza yeni qeyd açılır.
- **Məlumat:** `work_logs` (+ `status`, `evvelki_id`).

### EK13 · İstifadəçilər
- **Niyə:** ADMIN rolu və “istifadəçilər” modulu var; qrup ekranı tapşırıq xəritəsinə əlavə edir (D4). Ekran layihədə qalır — qərar 6.
- **Kim:** ADMIN yazır, BAS_MUH oxuyur.
- **Sütunlar:** login, ad, vəzifə, briqada (A–E və ya “gündüz”), aktiv.
- **Düymələr:** + Yeni · Redaktə (vəzifə, briqada) · Parolu sıfırla · Deaktiv et / Aktiv et. İstifadəçi silinmir, çünki keçmiş qeydlər ona bağlıdır.
- **Deaktiv** (`active` = 0): daxil ola bilmir (EK01 ümumi xəta göstərir), növbədəkilər siyahısında və texnik seçimlərində görünmür, köhnə qeydlərdə adı qalır.
- İlk istifadəçilər `13_istifadeciler.csv`-dən seed ilə gəlir (D2); EK13 sonrakı dəyişikliklər üçündür.
- T4 `users` cədvəlinə `active` sahəsi əlavə edir: 1 — aktiv, 0 — deaktiv.

## 4. Rol × ekran (C2 ilə tutuşdurulub)

`-` görmür · `O` oxuyur · `Y` yazır · `T` təsdiqləyir. EK01 və EK02 hamı üçündür. T2 bunu C2-də modullar üzrə yazıb (`09_selahiyyet.csv`, 02.12): cədvəllə və C7-dəki menyularla uyğundur, yalnız LABORANT iş jurnalında `T`-dir.

| Ekran | OPER | NOV_REIS | Texniklər | ANBARDAR | LABORANT | BAS_MUH | ADMIN |
|---|---|---|---|---|---|---|---|
| EK03 Növbə qəbulu | Y (öz postu) | T | - | - | - | O | - |
| EK04 Növbə təhvili | - | Y | - | - | - | O | - |
| EK05 Nasazlıqlar | O | O | O | - | O | O | - |
| EK06 Nasazlıq kartı | Y (açır) | Y (açır, ötürür) | Y (açır, qəbul, icra, bağlama) | - | Y (açır) | O | - |
| EK07 Anbar qalıqları | - | O | O | Y | - | O | - |
| EK08 Anbar hərəkəti | - | O | Y (yalnız məxaric) | Y | - | O | - |
| EK09 Struktur | O | O | O | O | O | O | O |
| EK10 Zavod planı | O | O | O | O | O | O | O |
| EK11 İdarə paneli | - | O | - | - | - | O | - |
| EK12 İş jurnalı | Y | O | Y | - | T (allergen təsdiqi) | O | - |
| EK13 İstifadəçilər | - | - | - | - | - | O | Y |

## 5. Demo ssenarisi ekranlar üzrə

| # | Kim | Ekranlar | Nə edir |
|---|---|---|---|
| 1 | Proses operatoru | EK01 → EK02 → EK03-B | Daxil olur, postunu seçir, çeklisti doldurur |
| 2 | Proses operatoru | EK02 “Nasazlıq bildir” → EK06-A | Konş → reduktor → növ → təsvir → “dayanıb: hə” → Göndər |
| 3 | Sistem | EK06-A, sağ panel | 3 oxşar keçmiş nasazlığı həlli ilə göstərir |
| 4 | Mexanik | EK02 → EK06-B → EK08 (məxaric) | Qəbul et → İşə başla → Ehtiyat hissə götür |
| 5 | Sistem | EK08 xəbərdarlığı, EK07 qırmızı sətir, anbardar və baş mühəndisdə 🔔 | Qalıq minimumdan aşağı düşüb |
| 6 | Mexanik | EK06-B, bağlama forması | Səbəb, görülən iş, dayanma (dəq) → Bağla |
| 7 | Növbə rəisi | EK04 → EK03-A | A briqadasının rəisi 15:00-da təhvil verir; B-nin rəisi qəbul edib açıq məsələləri görür |
| 8 | Baş mühəndis | EK11 → EK10 | Növbədəkilər, açıq nasazlıqlar, xəbərdarlıqlar, zonaların vəziyyəti |

## 6. T2 ilə yoxlama: hər rol öz işini görə bilirmi?

**Yoxlandı:** T2, 30.11. Beş ekrana qeyd verdi (EK03-B, EK04, EK08, EK12, EK13), hamısı həmin gün düzəldildi: qərar 1–3 yeniləndi, 5–6 əlavə olundu (bölmə 7).

| Rol | İş | Ekran | Görə bilir? |
|---|---|---|---|
| OPER | Öz briqadasının növbəsində postunu qəbul etmək, çeklisti doldurmaq | EK03-B | ✓ |
| OPER | Nasazlıq bildirmək | EK02 → EK06-A | ✓ |
| OPER | Bildirdiyi nasazlığın vəziyyətini görmək | EK05, EK06-B | ✓ |
| NOV_REIS | Təhvili qəbul edib növbəni açmaq, postları izləmək | EK03-A | ✓ |
| NOV_REIS | Nasazlığı başqa ixtisasa ötürmək | EK06-B | ✓ |
| NOV_REIS | Növbəni növbəti briqadaya təhvil vermək | EK04 | ✓ |
| NOV_REIS | Operatorun rəisə bildirdiyi “yox” bəndinə baxmaq: nasazlıq açmaq və ya “Baxıldı” yazmaq | EK03-A | ✓ |
| Texniklər | Ona ötürülən nasazlığı görüb qəbul etmək | EK02, EK05 | ✓ |
| Texniklər | Ehtiyat hissə götürmək | EK06-B → EK08 | ✓ |
| Texniklər | İşi bağlamaq | EK06-B | ✓ |
| Texniklər | Komponentin atributlarına və ehtiyat hissəsinə baxmaq | EK09 | ✓ |
| Texniklər | Əvvəlki növbənin yarımçıq işini davam etdirmək | EK12 | ✓ |
| ANBARDAR | Qalıqları və minimumu izləmək | EK07 | ✓ |
| ANBARDAR | Mədaxil, inventarizasiya düzəlişi | EK08 | ✓ |
| ANBARDAR | Axşam və gecə növbələrinin məxaricini səhər yoxlamaq | EK08 (Tarixçə) | ✓ |
| LABORANT | Nasazlıq bildirmək (bax: sual 8) | EK06-A | ✓ |
| LABORANT | Allergen təmizləməsini təsdiqləmək | EK12 | ✓ |
| BAS_MUH | Zavodun vəziyyətini bir ekranda görmək | EK11, EK10 | ✓ |
| ADMIN | İstifadəçi yaratmaq, briqadasını dəyişmək, parolu sıfırlamaq, deaktiv etmək | EK13 | ✓ |

## 7. Qərarlar və açıq suallar

### T5-in qərarları (29.11; yoxlamadan sonra 30.11-də dəqiqləşdirildi)

Qrup bu məsələlərin qərarını T5-ə verib. Qərarlar eskizlərə tətbiq olunub; bazaya aid hissəni T4 təsdiqləyir (bütün dəyişikliklər bu bölmənin sonunda bir cədvəldədir).

**Qərar 1 — Yarımçıq işlər: EK04 və EK12 üçün bir qayda** (30.11-də dəqiqləşdirildi)
- `work_logs`-da hər qeydin statusu var:

| Status | Ekranda | Nə vaxt olur | Bitmə vaxtı |
|---|---|---|---|
| `davam_edir` | “Davam edir” | qeyd açılanda | boş |
| `bitdi` | “Bitib” | texnik **Bitir** basanda | indi |
| `yarimciq` | “Yarımçıq” | rəis **Təhvil ver** basanda: bu növbənin bütün `davam_edir` qeydləri | təhvil vaxtı |
| `davam_etdirildi` | “Davam etdirilib” | növbəti briqadanın texniki **Davam etdirirəm** basanda | dəyişmir |

- **Bir siyahı, üç ekran:** yarımçıq işlər = `status = yarimciq` olan bütün qeydlər. Eyni sorğu EK04-də (verən rəis), EK03-A-da (qəbul edən rəis) və EK12-də (növbəti briqadanın “Əvvəlki növbələrdən keçən” bloku) göstərilir. Qeyd kopyalanmır və təhvilə yazılmır, ona görə ekranlar bir-birindən fərqlənə bilmir.
- **Davam etdirirəm:** cari növbədə texnikin adına yeni qeyd açılır: eyni qurğu və iş, `evvelki_id` = köhnə qeyd, status `davam_edir`. Köhnə qeyd `davam_etdirildi` olur.
- Heç kim götürməsə, iş `yarimciq` qalır və hər növbəti təhvildə yenə görünür.
- Təhvildən əvvəl EK04 bu növbənin `davam_edir` işlərini göstərir: bitmiş işi texnik təhvildən əvvəl **Bitir** ilə bağlamalıdır.
- 29.11 variantından fərq: köhnə qeyd “Davam etdirirəm” anında yox, təhvil anında bağlanır. Buna görə EK04 və EK12 eyni siyahını göstərir və hər qeydin vaxtı yalnız öz növbəsinə düşür.
- Səbəb: işin hər hissəsini kimin, hansı növbədə etdiyi bəlli qalır; bütün hissələr `evvelki_id` zənciri ilə bağlıdır.
- Baza (T4): `work_logs`-a `status` və `evvelki_id`.

**Qərar 2 — “Yox” cavabı: nə məcburidir və sonra nə baş verir** (30.11-də tamamlandı)
- Məcburi: “Nə gördünüz?” qeydi (ən azı 10 simvol) və tədbir seçimi. Bunlar olmadan “Postu qəbul etdim” aktiv olmur.
- Post hər üç halda qəbul edilir: operator işə başlayır, problem ayrıca izlənir.

| Operatorun seçimi | Sistemdə nə olur | Növbə rəisinin ekranında (EK03-A) | Təhvildə (EK04) |
|---|---|---|---|
| **Özüm düzəltdim** | Cavab və qeyd yazılır, `tedbir = ozum`. Nasazlıq açılmır, heç kimə iş düşmür. Qeyd sahəsinin adı: “Nə gördünüz, nə etdiniz?” | Post “Qəbul edildi”; “yox” bəndi qeydi ilə görünür. Rəisdən heç nə tələb olunmur | Keçmir; postun çeklist tarixçəsində qalır |
| **Növbə rəisinə dedim** | `tedbir = reis`. Bənd rəisin “Baxılmalı” blokuna düşür, rəisin 🔔 sayı artır | Post “Problem var”. **Nasazlıq aç** → EK06-A zona və qeydlə dolu açılır; nasazlıq saxlananda `tedbir = nasazliq`, `nasazliq_id` yazılır. **Baxıldı** → rəisin qeydi məcburidir (`reis_qeyd`, ən azı 10 simvol), `tedbir = baxildi` | Rəis baxmayıbsa, “Baxılmamış çeklist problemləri” bölməsində növbəti rəisə keçir; o da eyni iki düyməni görür |
| **Nasazlıq açıram** | Post qəbul ediləndən sonra EK06-A zona və qeydlə dolu açılır. Nasazlıq saxlananda `tedbir = nasazliq`, `nasazliq_id` yazılır. Forma saxlanmadan bağlansa, `tedbir = reis` olur və bənd rəisə düşür | Post “Problem var · nasazlıq №” | Açıq nasazlıq kimi keçir (adi qayda) |

- EK03-A-da “problem” sayı: baxılmamış `reis` bəndi və ya açıq nasazlığa bağlı bəndi olan postlar.
- Səbəb: hər “yox”un sonu bəllidir: ya operator özü həll edib, ya nasazlıq açılıb, ya rəis baxıb. Heç biri sahibsiz qalmır.
- Baza (T4): `shift_checks`-ə `tedbir` (`ozum`, `reis`, `nasazliq`, `baxildi`), `nasazliq_id`, `reis_qeyd`.

**Qərar 3 — Ehtiyat hissəni kim götürür** (30.11-də təsdiqləndi)
- Texnik (mexanik, elektrik, avtomatçı) ehtiyat hissəni özü götürür və nasazlıq kartından məxaric edir; anbardar təsdiqləmir.
- Şərtlər: məxaric yalnız nasazlığı qəbul etmiş texnikin öz kartından açılır (`faults.texnik_id`); miqdar qalığı keçə bilməz; hərəkət silinmir, səhv olsa anbardar düzəliş yazır.
- Nəzarət: anbardar hər səhər EK08 tarixçəsində axşam və gecə növbələrinin (15:00–07:00) məxaricini yoxlayır, uyğunsuzluğu inventarizasiya düzəlişi ilə yazır. Qalıq minimumdan aşağı düşəndə anbardar və BAS_MUH xəbərdarlıq alır.
- Səbəb: zavod 24/7 işləyir, anbardar isə gündüz. 3 növbədən ikisində anbardar yoxdur, gecə dayanması onun təsdiqini gözləyə bilməz.

**Komponent kodu və ehtiyat hissə kodu fərqli şeylərdir:**

| | Komponent kodu | Ehtiyat hissə kodu |
|---|---|---|
| Nədir | Zavodda konkret yer: hansı qurğunun hansı hissəsi | Anbarda mal növü (kataloq sətri) |
| Format, nümunə | qurğu–kateqoriya–nömrə: `Z05-KON-01-GB01` (konşun reduktoru) | SP–kateqoriya–4 rəqəm: `SP-RUL-0003` (rulman 6205-2RS) |
| Cədvəl, fayl | `components.tag`, `11_komponentler.csv` | `spare_parts.kod`, `12_ehtiyat_hisseler.csv` |
| Qalıq | yoxdur: bir yer, bir ədəd | var: qalıq, min, max, rəf |
| Ona nə bağlanır | nasazlıq (`faults.komponent_tag`) | məxaric (`stock_moves.ehtiyat_hisse_kodu`) |

- Əlaqə: `components.ehtiyat_hisse_kodu` komponentin əsas ehtiyat hissəsini göstərir. Eyni ehtiyat hissə bir neçə komponentə uyğun ola bilər (məs. eyni rulman bir neçə qurğuda).
- EK08-də əsas ehtiyat hissə yalnız təklifdir, texnik başqasını seçə bilər. Demo: reduktorun əsas hissəsi `SP-RED-0001` (bütöv reduktor), amma reduktor təmir olunur, ona görə `SP-RUL-0003` (rulman) götürülür.
- `stock_moves` yalnız ehtiyat hissə kodunu və nasazlıq №-ni saxlayır. Hissənin hara taxıldığı nasazlığın komponentindən bilinir, təkrar yazılmır.

**Qərar 4 — Növbədəkilərin siyahısı**
- Aktiv növbə = `shifts`-də statusu “açıq” olan yeganə sətir.
- Növbədəkilər = həmin növbənin rəisi (`novbe_reisi_id`) + briqadanın aktiv üzvləri (`users.briqada` = növbənin briqadası, `active` = 1) + bu növbədə post qəbul edən hər kəs (`shift_checks`; başqa briqadadan əvəzə gələn operator da belə görünür).
- Operatorun postu `shift_checks`-dən gəlir; postu qəbul etməyən operator “post qəbul edilməyib” kimi görünür.
- Gündüz heyəti (`briqada` = gündüz) ayrıca göstərilir.
- Səbəb: yeni cədvəl lazım deyil, hamısı mövcud sahələrdən hesablanır.

**Qərar 5 — Təhvil məlumatı necə saxlanır** (30.11)
- Təhvil `handovers`-da bir sətirdir. Siyahılar ayrıca cədvəllərdədir. Başqa cədvəldə olan məlumat kopyalanmır, oradan statusa görə seçilir.

| EK04-də | Harada saxlanır |
|---|---|
| Verən, alan, vaxt, növbəti növbəyə qeyd | `handovers`: `shift_id`, `veren_id`, `qebul_eden_id`, `vaxt`, `qeyd` (mövcud) |
| Xəttdəki son məhsul | `handovers.son_mehsul` (yeni): `tund`, `sudlu`, `ag` |
| İstehsal, məhsul üzrə | `handover_production` (yeni cədvəl): `id`, `handover_id`, `mehsul`, `miqdar_kq`. Hər məhsul bir sətir; istehsal olmayan məhsul üçün 0 yazılır |
| Əl ilə yazılan planlı dayanma (məs. allergen təmizləməsi) | `handover_stops` (yeni cədvəl): `id`, `handover_id`, `sebeb`, `baslama`, `bitme`; dəqiqə = bitmə − başlama |
| Nasazlıq dayanmaları | `faults` (`dayanma`, `dayanma_deq`), kopyalanmır |
| Açıq nasazlıqlar | `faults`, bağlanmayanlar; kopyalanmır |
| Yarımçıq işlər | `work_logs`, `status = yarimciq` (qərar 1) |
| Baxılmamış “yox” bəndləri | `shift_checks`, `tedbir = reis` (qərar 2) |

- `handovers`-dakı `istehsal` və `dayanmalar` sahələri lazım deyil: cəmlər `SUM` ilə hesablanır, anbar qalığı kimi.
- **Qaralama saxla** `handovers` sətrini `vaxt` boş saxlayır. **Təhvil ver** bir əməliyyatda (transaction) dörd iş görür: `vaxt` yazılır, `davam_edir` işlər `yarimciq` olur, növbə “təhvildə” olur, forma bağlanır. Təhvildən sonra heç nə dəyişdirilmir.
- Səbəb: məhsul üzrə rəqəmlər sonra hesabatda toplanır, ayrıca sətir sorğunu sadə edir. Kopyalanmayan siyahılar iki ekranda fərqli ola bilmir.

**Qərar 6 — EK13 İstifadəçilər layihədə qalır** (30.11)
- Qrup 29.11-də ekranı tapşırıq xəritəsinə əlavə etməyi təsdiqləyib (D4); bu qərar ekranın həcmini bağlayır.
- ADMIN istifadəçi yaradır (login, ad, vəzifə, briqada, müvəqqəti parol), vəzifəni və briqadanı dəyişir, parolu sıfırlayır, deaktiv və yenidən aktiv edir. BAS_MUH yalnız oxuyur. İstifadəçi silinmir.
- Deaktiv (`active = 0`): daxil ola bilmir (EK01 ümumi xəta göstərir), növbədəkilər siyahısında və texnik seçimlərində görünmür, köhnə qeydlərdə adı qalır.
- Niyə lazımdır: briqada (A–E, gündüz) növbədəkilər siyahısının əsasıdır (qərar 4), işçi briqadanı dəyişəndə onu bir yerdə yazmaq lazımdır; parolu ADMIN sıfırlayır (EK01); işdən çıxanı silmək tarixçəni pozar, deaktiv etmək pozmur.
- İlk istifadəçilər `13_istifadeciler.csv`-dən seed ilə gəlir (D2); EK13 sonrakı dəyişikliklər üçündür.
- Baza (T4): `users`-ə `active` (1 — aktiv, 0 — deaktiv).

### Qrup qərarları (B2, 30.11)

T2-nin `03_novbe_rejimi.md` faylından. Eskizlər və bu sənəd onlara uyğunlaşdırılıb.

- **5 briqada (A–E):** 5 günlük dövr — hər briqada ardıcıl 3 gün işləyir (Növbə 1 → 2 → 3), sonra 2 gün istirahət edir; orta həftə 33,6 saat, istənilən 7 gündə ən çoxu 40 saat. Təhvil qrafikə görə növbəti briqadaya verilir. Eskizlərdəki demo günü dövrün 1-ci günüdür: D → A → B → C (gecə D təhvil verir, səhər A qəbul edir). EK13-də briqada A–E.
- **Gündüz heyəti:** 07:00–15:00; ANBARDAR, LABORANT, ADMIN həftədə 7 gün (hər vəzifədə 2 nəfər), BAS_MUH 5 gün. Həftəsonu idarə panelinə və xəbərdarlıqlara Növbə 1-in rəisi baxır: NOV_REIS-də EK11 (oxuma) və 🔔 onsuz da var, ekranlarda dəyişiklik lazım deyil.
- **Anbar və qəbul zonaları (Z01, Z09, Z10, Z11; B1-də ayrılan Z20 süd tozu anbarı da):** operatorlar işləyir, zonalar yaxınlıqdakı istehsal postlarına bağlanır (T1, `06_postlar.csv`); yeni vəzifə yoxdur. EK03-dəki post siyahısı `06_postlar.csv`-dən gəlir.
- **Allergen keçidi:** yalnız gündüz, təmizləməni laborant təsdiqləyir; gecə məhsul dəyişmir. Platformada laborant təsdiqi EK12-də qeyd kimi yazılır (LABORANT iş jurnalına yazır — C2, T2), EK03-B-dəki 4-cü bənd belədir: “Allergen təmizləməsini laborant təsdiqləyib” (`07_ceklist.csv`, T1). Bazaya dəyişiklik lazım deyil.

### Bazaya dəyişikliklər (T4 üçün)

T5-in qərarlarından çıxan bütün dəyişikliklər. Tapşırıq xəritəsindəki cədvəllərə əlavə olunur.

| Cədvəl | Dəyişiklik | Nə üçün | Qərar |
|---|---|---|---|
| `work_logs` | + `status`: `davam_edir`, `bitdi`, `yarimciq`, `davam_etdirildi` | yarımçıq işlər üçün bir qayda | 1 |
| `work_logs` | + `evvelki_id` → `work_logs.id` | davam etdirilən işin hissələri bir zəncirdə | 1 |
| `shift_checks` | + `tedbir`: `ozum`, `reis`, `nasazliq`, `baxildi` | “yox” cavabının tədbiri | 2 |
| `shift_checks` | + `nasazliq_id` → `faults.id` | bənddən açılan nasazlığa keçid | 2 |
| `shift_checks` | + `reis_qeyd` | rəisin “Baxıldı” qeydi | 2 |
| `handovers` | + `son_mehsul`; `istehsal` və `dayanmalar` çıxır | allergen təmizləməsi (A1 №4); cəmlər `SUM` ilə | 5 |
| `handover_production` (yeni) | `id`, `handover_id`, `mehsul`, `miqdar_kq` | məhsul üzrə istehsal | 5 |
| `handover_stops` (yeni) | `id`, `handover_id`, `sebeb`, `baslama`, `bitme` | əl ilə yazılan planlı dayanmalar | 5 |
| `users` | + `active`: 1 / 0 | deaktiv etmə | 6 |

B1-dən (T1): `zones`-a `allergen` sütunu (`süd` və ya boş). Tapşırıq xəritəsindəki sxemdə yoxdur; EK10-da zona kartı və plandakı nişan üçün lazımdır.

### Açıq suallar

| # | Sual | Kimə | Təklif |
|---|---|---|---|
| 1 | İş jurnalı və İstifadəçilər ekranları | qrup | **Həll olundu:** hər ikisi tapşırıq xəritəsinə əlavə olunur (EK12 → E1/E2, EK13 → D4) |
| 2 | Yarımçıq işlər təhvildə necə görünür? | T4 | **Həll olundu — qərar 1** (30.11-də dəqiqləşdirildi): `work_logs`-a `status` və `evvelki_id` lazımdır |
| 3 | Təhvildə istehsal bir rəqəmdir, yoxsa məhsul üzrə? | T2, T4 | **Həll olundu — qərar 5:** məhsul üzrə, `handover_production`-da hər məhsul bir sətir; son məhsul `handovers.son_mehsul`-da |
| 4 | Operator komponenti bilmirsə? | T2 | “Bilmirəm” seçilir, nasazlıq növbə rəisinə düşür, o ötürür |
| 5 | Ehtiyat hissəni kim götürür? | T2 (C2) | **Həll olundu — qərar 3** |
| 6 | “Kim növbədədir”? Növbənin statusları? | T4 | **Həll olundu — qərar 4.** Statuslar: qəbulda → açıq → təhvildə → bağlı |
| 7 | Xəbərdarlıqlar bazada saxlanırmı? | T4 | Xeyr, SQL ilə hesablanır (F2); 🔔 sayı aktiv xəbərdarlıqların sayıdır |
| 8 | LABORANT platformada nə edir? | T2 | Nasazlıq bildirir, strukturu və planı oxuyur |
| 9 | Planda zona rəngi nəyi göstərir: vəziyyəti, yoxsa gigiyena sinfini? | T1 | İkisini də, “Görünüş” düyməsi ilə |
| 10 | B4-də başlanğıc səhifənin adı “Şirə zavodu platforması” yazılıb | T4 | “Şokolad zavodu platforması” |
| 11 | Növbə rejimi | qrup | **Həll olundu (29.11, 30.11):** 24/7, 3 növbə × 8 saat (07–15, 15–23, 23–07), 5 briqada A–E (B2). A1-dəki “1 növbə” qeydini 00_razilasma.md-də yeniləyin |
| 12 | 3 briqada 24/7 işləyəndə hər briqada həftədə 7 × 8 = 56 saat işləyir; Əmək Məcəlləsində həftəlik norma 40 saatdır (168 ÷ 40 = 4,2) | T2 (C3) | **Həll olundu (B2, 30.11):** 5 briqada; orta həftə 33,6 saat, istənilən 7 gündə ən çoxu 40 saat |
| 13 | Növbə dəyişəndə icradakı nasazlıq kimdə qalır? | T2 (C2) | Növbəti briqadanın texniki “Qəbul et” ilə götürür; əvvəlki texnikin işi kartın tarixçəsində qalır |
| 14 | “Yox” cavabının tədbiri harada saxlanır, sonra nə olur? | T4 | **Həll olundu — qərar 2:** `shift_checks`-ə `tedbir`, `nasazliq_id`, `reis_qeyd` |
| 15 | Komponent kodu ilə ehtiyat hissə kodu eyni şeydirmi? | T3 | **Həll olundu — qərar 3:** yox; komponent zavodda yerdir, ehtiyat hissə anbarda maldır |
| 16 | EK13 layihədə qalırmı? | qrup | **Həll olundu — qərar 6:** qalır |
| 17 | Z01, Z09, Z10, Z11 postlarında kim işləyir? | T1, T2 | **Həll olundu (qrup, 30.11):** operatorlar; zonalar istehsal postlarına bağlanır |
| 18 | Allergen keçidini kim təsdiqləyir? | qrup | **Həll olundu (qrup, 30.11):** yalnız gündüz, laborant |
| 19 | Gündəlik istehsal: 500 kq (A1 №8, 1 növbə), yoxsa 1500 kq (3 növbə × 500)? | qrup (T1, T3) | B1 1500 kq/gün təklif edir. Eskizlər buna uyğundur: bir növbədə 440 kq (EK03-A, EK04) |

## 8. Fərziyyələr

- Ekran ölçüləri: planşet 1024×768, kompüter 1280×800. Zavodda hansı planşetin olacağı məlum deyil.
- URL-lər, status adları və rənglər təklifdir.
- Zonalardan (B1) başqa, eskizlərdəki adlar, kodlar və rəqəmlər uydurmadır, yalnız formatı göstərir.
- İş rejimi: 24/7, 3 növbə × 8 saat (qrup qərarı, 29.11); 5 briqada A–E və gündüz heyətinin rejimi — B2-nin qrup qərarları (30.11).
- Məhsul siyahısı sabitdir: tünd, südlü, ağ (A1, №3–4).

## Fayllar

| Fayl | Nə var |
|---|---|
| `README.md` | Bu sənəd: ekran siyahısı, rollar, suallar |
| `eskizler.pdf` | Bütün eskizlər: Design kətanından PDF kimi yükləyib bu qovluğa qoyun |
