# F3 · Növbə xülasəsi (AI, seçimli)

**Vəziyyət:** hazır · 09.12 (seçimli tapşırıq, T5). Tələblər:

- “Xülasə düyməsi”: növbə təhvilində (EK04) “AI xülasə hazırla” düyməsi var;
- növbə qeydlərindən qısa xülasə hazırlanır, növbə rəisi onu redaktə edib təsdiqləyir, təsdiqsiz heç nə yazılmır;
- xülasədəki hər bənd mənbə qeydə bağlıdır: mənbəsiz bənd atılır, təsdiqdən sonra qeyddə hər bəndin yanında mənbəsi yazılır;
- “yalnız müəllim API açarı verərsə”: açar yoxdursa düymə görünmür, kart bunu yazır, qalan hər şey əvvəlki kimi işləyir.

## 1. Necə işləyir

![AI xülasə qaralaması](f3_sekiller/f3_01_qaralama.png)

1. Növbə rəisi “Təhvil” ekranında “AI xülasə hazırla” basır.
2. Server bu növbənin qeydlərini yığır (bölmə 2) və modelə göndərir. Modelə verilən qaydalar: yalnız qeydlərə əsaslan, heç nə uydurma; 3–7 qısa bənd yaz, vacib olanlar əvvəl gəlsin; hər bənddə mənbə identifikatoru olsun; cavab JSON formatında olsun.
3. Cavab yoxlanır: naməlum identifikatorlar silinir, mənbəsiz bənd atılır (ekranda neçə bəndin atıldığı yazılır).
4. Rəis bəndləri redaktə edir və lazımsızları silir. Mənbə nişanına basanda nasazlıq kartı və ya hissənin anbar tarixçəsi yeni pəncərədə açılır, təhvil forması itmir.
5. “Təsdiqlə və qeydə əlavə et” basılanda hər bənd “• mətn (mənbə: nasazlıq #12, çeklist P04/2)” kimi “Növbəti növbəyə qeyd” sahəsinə əlavə olunur. Bazaya yalnız E1-in “Qaralama saxla” və ya “Təhvil ver” düymələri yazır.

![Təsdiqdən sonra](f3_sekiller/f3_02_tesdiq.png)

## 2. Mənbələr

| İd | Nə | Mətnə düşür | Keçid |
|---|---|---|---|
| `C` | çeklistin “yox” cavabı | post, bənd, operatorun qeydi, tədbir, rəisin qeydi və ya “rəis hələ baxmayıb” | — |
| `N` | bu növbədə açılan və ya bağlanan nasazlıq | qurğu, komponent, növ, təsvir, status, dayanma, texnik, səbəb, görülən iş | nasazlıq kartı |
| `J` | iş jurnalı | qurğu, iş, status, qeyd | `/jurnal` (yazılanda) |
| `D` | təhvilə yazılmış əl ilə dayanma | səbəb, vaxt, dəqiqə | — |
| `A` | anbardan məxaric | hissə, miqdar, nasazlıq, indiki qalıq və minimumdan aşağı olub-olmaması | hissənin tarixçəsi |

Xülasə yalnız bazada olan qeydlərdəndir. Formaya yazılıb hələ saxlanmayan dayanma və istehsal göndərilmir: dayanma xülasəyə düşsün deyə əvvəlcə “Qaralama saxla” basın.

## 3. Açarı qoşmaq

Repo kökündə `.env` faylı yaradın. Bu fayl `.gitignore`-dadır, Git-ə düşmür:

```
ANTHROPIC_API_KEY=sk-ant-...
```

`python3 -m flask run` `.env`-i özü oxuyur (python-dotenv). Açarı yazandan sonra serveri yenidən başladın: təhvil ekranında düymə görünəcək.

- Model defolt olaraq `claude-haiku-5-5`-dir (Claude-un ən sürətli və ən ucuz modeli). Dəyişmək üçün: `LLM_MODEL=claude-sonnet-5-5`.
- Müəllim OpenAI açarı veribsə: `OPENAI_API_KEY=...` və `LLM_MODEL=<müəllimin dediyi model>`. Model yazılmasa, düymə görünmür.
- Açarı kodda, README-də, sənəddə və ya commit-də saxlamayın; yalnız lokal `.env`-də olsun.
- İnternet lazımdır. Xəta olsa, kart onu yazır (məsələn, 401 — açar səhvdir), təhvil forması işləməyə davam edir.
- Kartda “SSL sertifikatı yoxlanmadı” yazılırsa (macOS-da python.org-dan qurulmuş Python): Finder → Applications → Python 3.x → “Install Certificates.command” faylını bir dəfə işə salın, sonra serveri yenidən başladın.

## 4. API

`POST /api/shifts/summary` — yalnız NOV_REIS, öz briqadasının açıq növbəsi üçün; `X-CSRF-Token` tələb olunur. Bazaya yazmır.

Cavab: `bullets` (`text`, `sources`), `sources` (`type`, `label`, `url`), `dropped` (atılan bənd sayı), `model`.

| Kod | Nə vaxt |
|---|---|
| 503 `AI_NOT_CONFIGURED` | açar yoxdur |
| 404 `SHIFT_NOT_FOUND` | briqadanın açıq növbəsi yoxdur |
| 409 `NO_SOURCES` | növbədə qeyd yoxdur; model çağırılmır |
| 502 `AI_ERROR` | AI xidməti cavab vermədi (internet, açar, limit) |
| 502 `AI_BAD_RESPONSE` | cavab JSON deyil və ya mənbəli bənd yoxdur |

OpenAPI: `docs/openapi/f3.yaml`; Swagger-də “Shift Summary (AI)”.

## 5. Fayllar

| Fayl | Nə var |
|---|---|
| `ai/llm.py` | Claude API və OpenAI müştərisi, SDK-sız (yeni asılılıq yoxdur) |
| `app/xulase.py` | mənbələr, endpoint, cavabın yoxlanması |
| `app/novbe.py` | təhvil səhifəsinə `ai_xulase` (açar varsa model, yoxsa `null`) |
| `app/static/js/novbe.js`, `app/static/css/novbe.css` | düymə və “AI xülasə” kartı |
| `app/__init__.py`, `app/shifts.py` | blueprint və Swagger siyahısı (bir sətir) |
| `docs/openapi/f3.yaml` | OpenAPI |
| `tests/test_f3.py` | 9 test |

## 6. Necə yoxlamaq

```zsh
python3 -m unittest tests.test_f3 -v     # 9 test, real AI çağırılmır
python3 -m unittest discover tests       # hamısı OK olmalıdır (bizdə 254 test)
```

Açarla, əl ilə (serveri `.env`-dəki açarla başladın):

1. `nov_reis_a` → Növbə → növbəni açın.
2. `oper_a1` → Növbə → P04: bir bəndə “Yox”, qeyd, “Növbə rəisinə dedim”, qalanlarına cavab → “Postu qəbul etdim”; sonra konşda nasazlıq açın.
3. `mexanik_a` → nasazlığı qəbul edin, işə başlayın, ehtiyat hissə götürün.
4. `nov_reis_a` → Növbə → Təhvil → “AI xülasə hazırla” → bəndləri yoxlayın, birini dəyişin → “Təsdiqlə və qeydə əlavə et” → qeyd sahəsində bəndlər və mənbələr → “Qaralama saxla”.

Açarsız: təhvildə “AI xülasə hazırla” düyməsi yoxdur, kartda “Serverdə AI açarı yoxdur” yazılır.

Brauzerdə (Chrome, Playwright) sınaq modeli ilə yoxlanıb (server real AI əvəzinə qeydlərdən sabit cavab qurur): qaralama, mənbə keçidləri, mənbəsiz bəndin atılması, redaktə, silmə, təsdiq, qaralamanın saxlanması və səhifə yenilənəndən sonra qalması; açarsız server. Real Claude API ilə yoxlanmayıb: burada internet və açar yoxdur. Açarla ilk dəfə yuxarıdakı 4 addımı keçin.

## 7. Qərarlar

- **Claude API, Haiku 5.5:** qısa xülasə üçün ən sürətli və ucuz modeldir. API versiyası `2026-10-21`; bu versiyada `temperature` göndərilmir. SDK əvəzinə `urllib` işlədilib, yeni paket lazım deyil.
- **Mənbə identifikatorları ASCII-dir** (C, N, J, D, A), ki model onları dəyişməsin. Ekranda isə adları yazılır (“Çeklist P04/2”).
- **Mənbə istinadları qeydin mətnində qalır:** növbəti növbə hər bəndin haradan gəldiyini görür.
- **Endpoint POST-dur və CSRF tələb edir:** hər çağırış pullu sorğudur və başqa saytdan işə salına bilməz.
- **Qeydlər xarici AI xidmətinə yalnız düymə basılanda gedir.** Göndərilən: çeklist qeydləri, nasazlıqlar, işlər, dayanmalar, məxaric; ad olaraq yalnız işçilərin adları. Bunu qrup və müəllim bilməlidir.

## 8. Qrup üçün qeydlər

- **T4:** `app/shifts.py`-də Swagger siyahısına bir sətir, `app/__init__.py`-də bir blueprint əlavə olunub.
- **G2 (README):** “AI necə işləyir” bölməsi üçün `docs/f1_ai_paneli.md` və bu sənəd.
