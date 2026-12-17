# E4 · Nasazlıq ekranları (T5)

**Vəziyyət:** hazır · 08.12. E4 iki hissədir: backend API-ni T4 yazıb (`app/faults.py`, `docs/openapi/e4.yaml`), ekranlar T5-indir (bu sənəd). Ekranlar bazaya yazmır, hər əməliyyatı `/api/faults/...` ilə edir. B5 eskizlərinə uyğundur: EK05 (siyahı), EK06-A (yeni nasazlıq), EK06-B (kart). Tapşırığın meyarı — demo ssenarisinin 2-ci (operator bildirir) və 6-cı (mexanik bağlayır) addımları — brauzerdə yoxlanıb (bölmə 4).

## 1. Ünvanlar və kim nə görür

| Ünvan | Eskiz | Kim | Nə edir |
|---|---|---|---|
| `/nasazliq` | EK05 | OPER, NOV_REIS, texniklər, LABORANT, BAS_MUH | siyahı: rola görə sekmələr, filtrlər |
| `/nasazliq/yeni` | EK06-A | OPER, NOV_REIS, texniklər, LABORANT | nasazlıq bildirmək |
| `/nasazliq/<id>` | EK06-B | siyahıdakı kimi | kart: qəbul, icra, bağlama, ötürmə |

- Giriş `selahiyyet_lazim("nasazliq")` ilədir (C2 matrisi): ANBARDAR və ADMIN 403 alır, BAS_MUH oxuyur, amma bildirə bilmir (`/nasazliq/yeni` 403). Hansı nasazlığı kimin görməsini API həll edir: operator öz bildirdiklərini və postundakıları, laborant öz bildirdiklərini, texnik öz ixtisasınınkıları görür.
- Menyudakı “Nasazlıqlar” bəndi marşrut yazılan kimi öz-özünə görünür (T4-ün `menyu_ucun`).

**Sekmələr (EK05):**

| Rol | Sekmələr |
|---|---|
| Texnik | Mənim işlərim (qəbul etdiyi və icradakı) · Mənə ötürülən (ixtisasına gələn açıq işlər) · Hamısı |
| OPER | Bildirdiklərim · Postumda (aktiv növbədə qəbul etdiyi postun qurğuları) |
| LABORANT | Bildirdiklərim |
| NOV_REIS, BAS_MUH | Açıq · Hamısı |

Texnikin “Mənim işlərim” sekməsi boşdursa, səhifə “Mənə ötürülən” ilə açılır.

## 2. Fayllar

| Fayl | Nə var |
|---|---|
| `app/nasazliq.py` | 3 marşrut və səhifəyə verilən məlumat (bölmə 5) |
| `app/__init__.py` | blueprint qeydiyyatı: T4-ün `faults` blueprint-indən sonra 3 sətir |
| `app/templates/nasazliq/ekran.html` | üç ekran üçün bir şablon |
| `app/static/js/nasazliq.js` | üç ekran; məlumatı E4 API-sindən alır |
| `app/static/js/ortaq.js` | API, DOM və Bakı vaxtı köməkçiləri: E2 (`novbe.js`) ilə ortaq |
| `app/static/css/nasazliq.css` | ekranların düzülüşü; komponentlər `main.css`-dəndir (C7) |
| `tests/test_e4_ekranlar.py` | 15 test |
| `docs/e4_sekiller/` | 7 şəkil |

E2-də dəyişənlər (E4 ilə əlaqə üçün): `novbe.js` köməkçiləri `ortaq.js`-dən götürür və nasazlıq keçidlərini qurur; `templates/novbe/ekran.html` `ortaq.js`-i yükləyir; mesaj yerinin stili `novbe.css`-dən `main.css`-ə keçib (`.mesajlar`, `.bos-kart`).

## 3. Ekranlar

Şəkillər demo hekayəsi ilə çəkilib: 29.11, Briqada A (07:00–15:00). Nasazlıqlar E4 API-si ilə açılıb, qəbul edilib və bağlanıb.

### 3.1 Nasazlıq bildir (EK06-A, demo 2)

![Operator bildirir](e4_sekiller/e4_01_operator_bildirir.png)

- Addımlar bir ekrandadır: qurğu → komponent → nasazlıq növü → təsvir → “Xətt dayanıb?” → Göndər. Hər addım əvvəlkini seçəndən sonra görünür; “Göndər” hər şey seçilməyincə bağlıdır və nəyin çatmadığı yanında yazılır.
- Operatorun zonası postundan seçilir (“Zona: Z05 Konşlama (postunuzdan) · Dəyiş”); başqaları əvvəlcə zonanı seçir. Qurğularda kritiklik yazılır, kritik qurğular əvvəldədir.
- Komponenti bilməyən “Bilmirəm” seçir: onda qurğunun bütün kataloqu kateqoriyalara görə göstərilir, komponenti sonra növbə rəisi müəyyənləşdirir.
- “Kimə gedəcək” növə görə avtomatik yazılır (`fault_types.kime_oturulur`). Sağda bu qurğunun son nasazlıqları görünür.
- Göndərəndən sonra nasazlığın kartı açılır: “Nasazlıq №6 açıldı və mexanikə ötürüldü”.
- Struktur səhifəsindən dolu açmaq olar: `/nasazliq/yeni?komponent=Z05-KON-01-GB01` (və ya `?qurgu=...`, `?zona=...`).

### 3.2 Çeklistdən nasazlıq (E2 ilə əlaqə, qərar 2)

![Çeklist bəndindən](e4_sekiller/e4_03_cekden_forma.png)

- Operator çeklistdə “Yox” deyib “Nasazlıq açıram” seçibsə, “Postu qəbul etdim”dən sonra forma özü açılır: bəndin mətni, operatorun qeydi təsvirdə, qurğular yalnız həmin postunkudur (E4 başqasını qəbul etmir).
- Nasazlıq bəndə bağlanır (`shift_check_id`): bənd rəisin “Baxılmalı” blokundan çıxır, çeklistdə və rəisin panelində “Nasazlıq №… →” keçidi görünür. Forma saxlanmasa, bənd rəisdə qalır, rəis “Nasazlıq aç” ilə eyni formanı açır.

### 3.3 Siyahı (EK05)

![Siyahı](e4_sekiller/e4_02_siyahi.png)

![Mexanikin siyahısı](e4_sekiller/e4_07_mexanik_siyahi.png)

- Sütunlar eskizdəki kimidir: №, qurğu (kritiklik), komponent, növ, kimə, status, dayanma, açılıb (vaxt, kim), texnik.
- Sıra: açıq nasazlıqlarda əvvəl dayanma, sonra qurğunun kritikliyi (A → C), sonra köhnədən yeniyə; bağlananlar sonda. Dayanan sətir qırmızımtıldır, dayanma dəqiqəsi səhifə açıq qaldıqca artır.
- Filtrlər: axtarış (tag, №, təsvir), status, zona, kimə, kritiklik, tarix (bu gün, son 7 gün, son 30 gün), cari növbə. Filtr seçilən sekmədəki ən son 200 nasazlığa tətbiq olunur.

### 3.4 Kart: qəbul, icra, bağlama (EK06-B, demo 4 və 6)

![Bağlama forması](e4_sekiller/e4_04_mexanik_bagla.png)

![Bağlanmış kart](e4_sekiller/e4_05_kart_baglandi.png)

- Başlıqda №, qurğu, komponent, status, kritiklik və dayanma sayğacı; altında status xətti: Açıq → Qəbul edildi → İcrada → Bağlandı.
- Düymələr rola və statusa görədir: **Qəbul et** (həmin ixtisasın texniki), **İşə başla** və **Bağla** (işi qəbul edən texnik).
- Bağlama: səbəb\*, görülən iş\*, dayanma müddəti. Xətt dayanıbsa müddət açılma vaxtından avtomatik hesablanır (10:42–11:27 → 45 dəq), texnik düzəldə bilər; dayanmayıbsa 0-dır və dəyişmir.
- Bağlanmış kart yalnız oxunur. Qurğu və komponent struktur səhifəsinə keçiddir. Sağda bu qurğunun tarixçəsi.
- Sol sütunda “İşlədilən ehtiyat hissələr” (E6): icradakı işin texniki “+ Ehtiyat hissə götür” görür; anbarı oxuya bilənlər götürülmüş hissələri və qalığı görür: `docs/anbar_e5_e6_f5.md`.
- Sol sütunda AI-nin “Oxşar keçmiş nasazlıqlar” paneli (F1): `docs/f1_ai_paneli.md`.

### 3.5 Növbə rəisi: komponent və ötürmə

![Rəis](e4_sekiller/e4_06_reis_komponent_otur.png)

- “Bilmirəm” deyilən nasazlıqda **Komponenti müəyyənləşdir**: yalnız növün kateqoriyasına uyğun komponentlər təklif olunur.
- **Başqasına ötür** (açıq nasazlıqda): növü (və onunla ixtisası) və ya konkret texniki dəyişir. Texniklər ixtisasa görə süzülür, növbədəki briqada əvvəldədir. Seçilən texnikdən başqası həmin işi qəbul edə bilmir.

## 4. Necə yoxlamaq

```bash
python -m unittest tests.test_e4_ekranlar -v     # 15 test
python -m unittest discover tests                # hamısı: 125 test
```

Əl ilə (baza sıfırdan):

```bash
rm -f instance/zavod.db
SEED_PASSWORD='Sinaq2026' python seed.py
python -m flask run --port 5001
```

1. `nov_reis_a` → Növbə → növbəni aç.
2. `oper_a1` (başqa brauzerdə və ya gizli pəncərədə) → Növbə → P04 → 2-ci bənd (Konş) “Yox”, qeyd, “Nasazlıq açıram” → “Postu qəbul etdim” → forma qeydlə dolu açılır → Z05-KON-01 → Reduktor → Səs, titrəmə → Xətt dayanıb: Hə → Göndər.
3. `mexanik_a` → Nasazlıqlar → “Mənə ötürülən” → nasazlıq → Qəbul et → İşə başla → səbəb, görülən iş → Bağla.
4. `laborant1` → Nasazlıqlar → + Yeni nasazlıq → Z05 → Z05-NAS-01 → Bilmirəm → növ → Xətt dayanıb: Yox → Göndər.
5. `nov_reis_a` → həmin nasazlıq → komponenti seç → Saxla; texnik seç → Ötür.
6. `oper_a1` → Nasazlıqlar → “Bildirdiklərim”; `bas_muh1` → kartda düymə yoxdur.

Brauzerdə (Chrome, Playwright) yoxlanıb: yuxarıdakı axın (planşet və kompüter), siyahının sırası və filtrləri, başqa texnikə təyin edilmiş iş, baş mühəndis və anbardarın girişi, E2-nin növbə axınları (dəyişiklikdən sonra yenidən). Səhifədə JavaScript xətası olmayıb.

## 5. Səhifəyə nə verilir və niyə

E4 API-si bunları vermir, ona görə `nasazliq.py` səhifəyə yalnız oxumaq üçün qoyur (`#nasazliq-melumat` JSON-u, `<` qaçırılır):

- qurğu və komponent adları, qurğunun kritikliyi — siyahı və kart üçün (API yalnız tag qaytarır);
- operatorun aktiv növbədəki postu — zonanı əvvəlcədən seçmək və “Postumda” sekməsi üçün;
- çeklist bəndi (`?cek=`) — yalnız bəndi yazan istifadəçiyə və növbə rəisinə (API-nin qaydası ilə eyni);
- texniklər — yalnız növbə rəisinin kartında, ötürmə üçün;
- cari növbənin başlanğıcı — “Cari növbə” filtri üçün.

## 6. T4 üçün qeydlər (E4 API)

Ekranlar bunlarla işləyir; API-də olsa, sadələşər.

1. **Fault obyektində adlar və kritiklik yoxdur.** `equipment_name`, `component_name`, `criticality` əlavə olunsa, səhifəyə struktur xəritəsi qoymaq lazım olmaz.
2. **Texniklər siyahısı üçün endpoint yoxdur.** “Başqasına ötür” üçün səhifə siyahını özü qoyur. Təklif: `GET /api/faults/technicians?role=MEXANIK`.
3. **Qəbul və icra vaxtları saxlanmır** (API-nin öz qeydi). Status xəttində vaxt yalnız açılma və bağlanmadadır; C2 “hər status dəyişikliyində kim və nə vaxt” istəyir — audit cədvəli qrup qərarıdır (C6).
4. **Ötürmə qeyd olunmur, status dəyişmir.** C2-nin 7-ci bölməsində “ötürüləndə status yenidən Açıq olsun” təklifi var; API ötürməyə yalnız açıq nasazlıqda icazə verir, ona görə fərq yaranmır.
5. **Siyahıda kritiklik filtri, mətn axtarışı və sıra yoxdur** (`ORDER BY id DESC`). Ekran ən son 200 nasazlığı özü süzür və sıralayır; məlumat çoxalsa, server tərəfində lazım olacaq.
6. **`my-jobs` texnikə öz bildirdiklərini də qatır.** Ekran sekmələr üçün `/api/faults` filtrlərini işlədir.
7. **E1 ilə kiçik fərq:** `shifts.py`-da nasazlığın bağlı statusu `bagli` yazılıb, `faults` cədvəlində isə `baglandi`dır. E1 bağlı nasazlığı göstərmədiyi üçün indi problem yaratmır.
8. **E4 API-sinin öz testləri hələ yoxdur** (README-də qeyd olunub). `tests/test_e4_ekranlar.py` yalnız ekranların söykəndiyi əlaqəni yoxlayır: çeklist bəndindən açılan nasazlıq E1-də `fault_id` kimi görünür.

## 7. Hələ yoxdur

- **Ana paneldən “Nasazlıq bildir” (EK02).** Ana panel hazır olanda `/nasazliq/yeni`-yə keçid.
- **Struktur səhifəsindən (EK09, T1).** “Bu komponentdə nasazlıq aç” düyməsi `/nasazliq/yeni?komponent=<tag>` ünvanına aparmalıdır; forma dolu açılır.
