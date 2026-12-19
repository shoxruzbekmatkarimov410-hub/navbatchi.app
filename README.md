# Navbatchi backend (1-bosqich)

Klinika navbat tizimining haqiqiy serveri: login, rollar, navbat, statistika, audit log.

## Ishga tushirish (Windows/Mac/Linux)

    python -m venv .venv
    .venv\Scripts\activate        (Windows)   yoki   source .venv/bin/activate   (Mac/Linux)
    pip install -r requirements.txt
    python test_core.py           (5 ta test "OK" chiqishi kerak)
    uvicorn main:app --reload

Birinchi ishga tushganda terminalda **owner** va **reception** parollari bir marta chiqadi. Saqlab qo'ying.
Sinash oynasi: http://127.0.0.1:8000/docs  (Authorize tugmasi orqali login qiling)

## Rollar
- bemor: kirish shart emas, faqat /public/... (ism, telefon, shifokor)
- reception: navbatni ko'radi, bemor yozadi, tanaffus
- doctor: faqat o'z navbati, /me/next, /me/miss
- owner: hammasi + /stats, /audit, shifokor va uning loginini yaratish (POST /doctors)

## Xavfsizlik (hozir bor)
scrypt bilan parol hash, imzolangan token (8 soat), login urinishlariga chegara (5 ta / 5 daqiqa),
tasodifiy boshlang'ich parollar, har bir amal audit logda, SQL so'rovlar parametrlangan,
bemorga faqat o'z navbati ko'rinadi (tasodifiy kod bilan).

## Hali yo'q (keyingi qadamlar)
HTTPS, ma'lumotni shifrlash, ma'lumotlar bazasi zaxirasi, frontend ulanishi, Telegram bot, oflayn (mahalliy server) joylashtirish.
