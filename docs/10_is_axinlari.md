# C2 — İş axınları və səlahiyyət qaydaları

Əsas: `03_vezifeler.csv` (B2), ekran eskizləri EK01–EK13 (B5, qaralama v0.4). Matris: `09_selahiyyet.csv`.

## 1. Matrisin oxunması

| İşarə | Mənası |
|---|---|
| `-` | modulu görmür |
| `O` | yalnız oxuyur |
| `Y` | oxuyur və yazır (aşağıdakı məhdudiyyətlərlə) |
| `T` | oxuyur və təsdiqləyir (öz axınına aid qeydləri də yazır) |

### Xananın göstərmədiyi məhdudiyyətlər (kodda ayrıca yoxlanmalıdır)

| Rol | Modul | Məhdudiyyət | Ekran |
|---|---|---|---|
| OPER | növbə | yalnız öz postunun çeklisti | EK03-B |
| OPER | nasazlıq | açır; siyahıda öz bildirdiklərini və postunu görür | EK05, EK06-A |
| LABORANT | nasazlıq | açır; siyahıda yalnız öz bildirdiklərini görür (postu yoxdur, gündüz heyətidir) | EK05, EK06-A |
| NOV_REIS | növbə | təhvili yazır və qəbul edir | EK03-A, EK04 |
| NOV_REIS | nasazlıq | açır və başqasına ötürür | EK06-B |
| Texniklər | nasazlıq | açır; yalnız öz ixtisasına ötürüləni qəbul edir | EK06-B |
| Texniklər | anbar | yalnız məxaric, yalnız qəbul etdiyi nasazlığın kartından | EK08 |
| OPER, texniklər | iş jurnalı | yalnız öz qeydlərini yazır və dəyişir; yarımçıq işi “Davam etdirirəm” ilə yeni qeyd kimi götürür | EK12 |
| LABORANT | iş jurnalı | allergen təmizləməsini təsdiqləyir (bölmə 7) | EK12 |
| BAS_MUH | istifadəçilər | yalnız oxuyur | EK13 |

Modul olmayan ekranlar: zavod planı (EK10) hamıya oxumaq üçün açıqdır; idarə paneli (EK11) BAS_MUH və NOV_REIS üçündür, orada heç nə yazılmır.

## 2. Növbə qəbulu

Növbələr: 07:00–15:00, 15:00–23:00, 23:00–07:00. Növbənin statusu: qəbulda → açıq → təhvildə → bağlı.

1. **NOV_REIS (gələn)** əvvəlki briqadanın təhvilini oxuyur.
2. **NOV_REIS (gələn)** “Təhvili qəbul edirəm, növbəni aç” basır: əvvəlki növbə bağlanır, yenisi açılır.
3. **OPER** postunu seçir və əvvəlki növbənin bu post üzrə təhvilini oxuyur.
4. **OPER** çeklistin bütün bəndlərini cavablandırır.
5. “Yox” cavabında qeyd (ən azı 10 simvol) və tədbir məcburidir:
   - *Özüm düzəltdim* — yalnız qeyd olunur;
   - *Nasazlıq açıram* — nasazlıq forması açılır; saxlanmasa, bənd növbə rəisinə düşür;
   - *Növbə rəisinə dedim* — rəisin “Baxılmalı” siyahısına düşür.
6. **OPER** “Postu qəbul etdim” basır. “Yox” cavabı olsa da post qəbul edilir.
7. **NOV_REIS** postları izləyir; “Baxılmalı” bəndi üçün nasazlıq açır və ya “Baxıldı” yazır (qeyd məcburi). Baxılmayan bənd təhvillə növbəti növbəyə keçir.

## 3. Növbə təhvili

1. **NOV_REIS (verən)** təhvil formasını doldurur; yarımçıq saxlaya bilər (“Qaralama saxla”).
2. Sistem dayanmaları, açıq nasazlıqları və davam edən işləri avtomatik göstərir.
3. **NOV_REIS (verən)** “Təhvil ver” basır: vaxt yazılır, davam edən işlər “yarımçıq” olur, növbə “təhvildə” olur, forma bağlanır.
4. **NOV_REIS (alan)** qəbul edir (bölmə 2). Qəbul edilənə qədər yeni növbə açılmır.
5. Yarımçıq işi gələn texnik “Davam etdirirəm” ilə öz adına götürür.

### Təhvil formasının sahələri

| Sahə | Məcburi | Necə dolur | Səbəb |
|---|---|---|---|
| İstehsal, kq (tünd, südlü, ağ) | Bəli (0 da yazılır) | əl ilə | boş xana ilə “istehsal olmayıb” qarışmasın |
| Xəttdəki son məhsul | Bəli | əl ilə seçim | allergen (süd) təmizləməsi bundan asılıdır (bölmə 7) |
| Növbəti növbəyə qeyd | Bəli | əl ilə | gələn rəis vəziyyəti bilməlidir; qeyd yoxdursa “yoxdur” yazılır |
| Nasazlıq dayanmaları | — | avtomatik | nasazlıq kartlarından gəlir |
| Digər dayanmalar | Xeyr | əl ilə (səbəb, başlama, bitmə) | hər növbədə olmur |
| Açıq nasazlıqlar | — | avtomatik | siyahı kopyalanmır |
| Yarımçıq işlər | — | avtomatik | iş jurnalından gəlir |
| Baxılmamış çeklist problemləri | — | avtomatik | itməsin |

## 4. Nasazlıq: açılır → qəbul → icra → bağlanır

1. **OPER, LABORANT, NOV_REIS və ya texnik** nasazlıq açır: zona, qurğu, komponent, növ, təsvir, xətt dayanıb ya yox. Status: **Açıq**.
2. Sistem keçmiş oxşar nasazlıqları göstərir (yalnız təklif).
3. Sistem nasazlığı növünə görə elektrikə, avtomatikaya və ya mexanikə ötürür. Komponent “Bilmirəm” seçilibsə, **NOV_REIS** müəyyən edib ötürür.
4. **Texnik** “Qəbul et” basır. Status: **Qəbul edildi**. Nasazlıq başqa texniklərin yeni işlər siyahısından çıxır.
5. **Texnik** “İşə başla” basır. Status: **İcrada**.
6. Lazım olsa, texnik ehtiyat hissə götürür (bölmə 5).
7. **Texnik** səbəbi və görülən işi yazıb bağlayır; ikisi də məcburidir. Xətt dayanıbsa (açılanda “hə”), dayanma müddəti də məcburidir: açılma vaxtından avtomatik hesablanır, texnik düzəldə bilər. Xətt dayanmayıbsa, müddət 0-dır, yoxsa idarə panelindəki gündəlik dayanma xətti saxlamayan nasazlıqları da sayar. Status: **Bağlandı**; kart yalnız oxunur.

**NOV_REIS** nasazlığı başqasına ötürə bilər. Növbə dəyişəndə bağlanmamış nasazlıq gələn briqadaya keçir və onun texniki “Qəbul et” ilə götürür (təklif, bölmə 8, bənd 5).

Hər status dəyişikliyində kim və nə vaxt yazılır.

## 5. Ehtiyat hissənin götürülməsi

1. **Texnik** qəbul etdiyi, “İcrada” statusunda olan nasazlığın kartında “+ Ehtiyat hissə götür” basır.
2. Hissəni və miqdarı seçir. Komponentin əsas ehtiyat hissəsi təklif olunur, başqası da seçilə bilər.
3. Miqdar qalıqdan çoxdursa, məxaric edilmir.
4. “Məxaric et”: hərəkət (−) yazılır və nasazlığa bağlanır. Anbardarın təsdiqi tələb olunmur (zavod 24/7 işləyir, anbardar gündüzdür).
5. Qalıq minimumdan aşağı düşsə, **ANBARDAR** və **BAS_MUH** xəbərdarlıq görür.
6. **ANBARDAR** hər səhər 15:00–07:00 məxaricini yoxlayır; fərqi düzəlişlə yazır.

## 6. Anbara mədaxil

1. **ANBARDAR** mal gələndə “+ Mədaxil” açır.
2. Hissəni, miqdarı və sənəd qeydini (qaimə nömrəsi) yazır.
3. Hərəkət (+) saxlanır; qalıq hərəkətlərin cəmi kimi hesablanır.
4. İnventarizasiyada fərq çıxarsa, ayrıca “Düzəliş” yazılır; səbəb məcburidir. Köhnə hərəkət silinmir və dəyişdirilmir.

## 7. Allergen keçidi

Qrup qərarı (B2, 30.11). Tünd şokoladda süd olmamalıdır, ona görə südlü və ya ağ şokoladdan tünd şokolada qayıtmazdan əvvəl xətt təmizlənir.

1. **NOV_REIS** keçidi yalnız Növbə 1-də (07:00–15:00) planlaşdırır. Gecə məhsul dəyişmir: təcili halda da xətt eyni məhsulla davam edir və ya səhəri gözləyir.
2. **OPER** xətti təsdiqlənmiş prosedurla təmizləyir. Təmizləmə iş jurnalına yazılır, təhvildə planlı dayanma kimi görünür.
3. **LABORANT** təmizləməni yoxlayır və iş jurnalında (EK12) təsdiq yazır.
4. Təsdiq olmadan tünd şokolad istehsalı başlamır.
5. **NOV_REIS** təhvildə xəttdəki son məhsulu yazır (bölmə 3): növbəti növbə təmizləmənin lazım olub-olmadığını buradan bilir.
6. **OPER** növbə qəbulunda çeklistdəki “Allergen təmizləməsini laborant təsdiqləyib” bəndinə cavab verir (`07_ceklist.csv`, T1).

## 8. Qrupun təsdiqləməli olduğu məsələlər

Aşağıdakılar bu sənəddə **təklifdir**:

1. Təhvildə məcburi sahələr (bölmə 3).
2. Başqasına ötürüləndə status yenidən “Açıq” olsun.
3. Səhv və ya təkrar açılmış nasazlıq: eskizlərdə ləğv statusu yoxdur. Təklif: NOV_REIS səbəb yazıb bağlasın və bağlama növü ayrıca qeyd olunsun: “təkrar” və ya “səhv” (bazada ayrıca sahə, T4). Belə nasazlıqlar AI oxşar nasazlıq axtarışına (F1) və dayanma statistikasına düşmür.
4. Anbardarın menyusunda “Nasazlıqlar” yoxdur, amma hərəkət tarixçəsində nasazlıq nömrəsi keçiddir. Təklif: matrisdə `-` qalsın, nömrə anbardar üçün adi mətn olsun. Səhər yoxlaması üçün tarixçədə nömrənin yanında komponent də göstərilsin (məsələn, #418 · Z05-KON-01-GB01): hissənin nə üçün götürüldüyü kartı açmadan görünür (EK08, T5).
5. Növbə dəyişəndə bağlanmamış nasazlığı (qəbul edilmiş və ya icrada olan) gələn briqadanın texniki “Qəbul et” ilə götürsün; əvvəlki texnikin işi kartın tarixçəsində qalır (EK03-A-da təklif kimi qeyd olunub).
