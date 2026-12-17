# E7 — Test ssenariləri və nümunə məlumat yoxlaması

| Rol | Addım | Gözlənilən nəticə | Alınan nəticə |
| :--- | :--- | :--- | :--- |
| **NOV_REIS** | `POST /api/shifts/open` ilə öz briqadası üçün növbə açır; artıq açıq/qəbulda/təhvildə növbə varsa təkrar açmağa cəhd edir. | İlk sorğuda `201` və `receiving` (`qebulda`) növbə yaradılır; təkrar cəhddə `409 SHIFT_CONFLICT` qayıdır. | |
| **OPER** | `GET /api/shifts/checklists/<post_code>` ilə post çeklistini götürür, `yox` cavabında qeydsiz/tədbirsiz göndərir, sonra `>=10` simvol qeyd və tədbirlə göndərir. | Qeydsiz/tədbirsiz `yox` cavabında `400 VALIDATION_ERROR` qayıdır; qeyd + tədbirlə `200` qayıdır və cavab saxlanılır. | |
| **OPER** | `/nasazliq/yeni` ekranından və ya `POST /api/faults` ilə qurğu, nasazlıq növü, təsvir və `has_downtime` göndərərək nasazlıq açır. | `201` ilə `open` (`aciq`) statuslu nasazlıq yaradılır. | |
| **ELEKTRIK / MEXANIK / AVTOMAT** | `POST /api/faults/<id>/accept` → `POST /api/faults/<id>/start` → `POST /api/faults/<id>/close` (`cause`, `work_performed`, `downtime_minutes`) ardıcıllığını icra edir. | Status `accepted` (`qebul`) → `in_progress` (`icrada`) → `closed` (`baglandi`) keçir; `sebeb`, `gorulen_is`, `dayanma_deq` və `baglanma` dolur. | |
| **NOV_REIS** | `POST /api/shifts/handover/submit` ilə təhvili göndərir; eyni briqadadan `NOV_REIS` və ya `OPER` təhvili qəbul etməyə cəhd edir; növbəti briqadanın `NOV_REIS`-i `POST /api/shifts/handover/accept` edir. | Eyni briqada qəbul edə bilmir (`403 FORBIDDEN`); fərqli briqadanın `NOV_REIS`-i qəbul edəndə köhnə növbə `closed` (`bagli`) olur və yeni `receiving` (`qebulda`) növbə açılır. | |
| **E7 / Baza yoxlaması** | `e7_numune_melumat.py` işlədildikdən sonra bazada `faults` və `status = 'baglandi'` sayını yoxlayır. | Bazada ən azı `15` bağlı nasazlıq (`baglandi`) və eyni qurğuda təkrarlanan qeydlər var. | |
