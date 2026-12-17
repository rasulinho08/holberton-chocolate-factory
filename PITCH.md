# KakaoOS · 3 dəqiqəlik demo ssenarisi

**Hazırlıq (pitch-dən 5 dəq əvvəl):**
1. `GEMINI_API_KEY` təyin et, serveri işə sal, Chrome-da `localhost:5000` aç (səs yalnız localhost/https-də işləyir).
2. İkinci tab: `/tv` → `F` (tam ekran) → `S` (səs açıq). Projektora bu tabı qoy.
3. Mikrofona icazə ver (bir dəfə "Səslə bildir"-ə bas, icazə ver, bağla).

---

### 0:00 — Problem (20 san)
"Zavodda nasazlıq kağızla və ya telefonla bildirilir, baş mühəndis xəttin vəziyyətini ancaq sexə gedəndə görür, nasazlıq baş verəndən **sonra** reaksiya verilir."

### 0:20 — Canlı Rəqəmsal Əkiz (40 san) · `/tv`
- "Bu, sexdəki böyük ekrandır. Kakao paxlasından yükləməyə qədər bütün xətt canlıdır."
- Qırmızı zonaları göstər: "Z01 və Z02-də dayanma var, axın kəsilib, aşağı axın buferlə işləyir."
- **`D` bas** → ekran qırmızı yanır, səsli elan: *"Diqqət! … zonasında dayanma"*. Sağ yuxarıda "SİMULYASİYA" yazılır, bazaya heç nə yazılmır. Yenə `D` basıb söndür.

### 1:00 — Səslə nasazlıq (50 san) · operator kimi
- Login səhifəsi → "Operator" (1 klik) → Nasazlıqlar → **🎙 Səslə bildir**.
- Danış: *"Konşlama maşınında reduktordan güclü səs gəlir, korpus titrəyir, xətt hələ işləyir."*
- AI kartı: qurğu **Z05-KON-01**, komponent **Reduktor**, növ **Səs, titrəmə**, kimə: **Mexanik**, dayanma: **Yox**.
- "Formu doldur" → hər şey seçilib → **Göndər**. "Əlcəkli operator 3 kliklə yox, 1 cümlə ilə bildirir."
- (Vaxt varsa) **📷 Fotoyla bildir**: qurğunun şəklini at, Gemini nə gördüyünü yazır.

### 1:50 — Proqnoz (40 san) · baş mühəndis kimi · `/idare`
- "🔮 Proqnozlaşdırıcı texniki xidmət": "Qovurma aparatı ~7 saat ərzində yenidən nasazlaşacaq, ehtimal 97%. Tövsiyə: bu növbədə PM. Ehtiyat hissə anbarda var ✓."
- "Reaktiv yox, **proaktiv** texniki xidmət. Model izah oluna bilir: MTBF + eksponensial etibarlılıq."

### 2:30 — Sürət (20 san)
- `Ctrl+K` → "qov" yaz → qurğu, zona, ehtiyat hissəsi, "Nasazlıq bildir" bir yerdə. → "AI-dan soruş: kritik nasazlıqlar".
- 🌙 ilə dark mode.

### 2:50 — Bağlanış (10 san)
"KakaoOS: zavodu **görür** (rəqəmsal əkiz), **eşidir** (səsli bildiriş) və **qabaqcadan xəbər verir** (proqnoz)."

---

**Münsif sualları üçün:**
- *AI uydura bilərmi?* Yox. AI yalnız bazadakı kataloqdan seçir, hər tag server tərəfdə yoxlanır, uydurma tag atılır. Göndərməzdən əvvəl insan təsdiqləyir.
- *İnternet yoxdursa?* Platforma tam işləyir. AI chat lokal SQL ilə, səsli bildiriş lokal açar-söz analizi ilə cavab verir.
- *Təhlükəsizlik?* Rol əsaslı icazələr, CSRF, parollar hash ilə saxlanır, API açarı loglanmır.
