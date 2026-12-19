# Navbatchi: kim qanday kiradi

## Qisqa javob

**Ha, bitta manzil (domen yoki IP) orqali hamma kira oladi**, lekin har kim o'z sahifasiga, o'z huquqi bilan:

| Kim | Manzil | Login | Nimani ko'radi/qiladi | Qayerdan kira oladi |
|---|---|---|---|---|
| **Bemor** | `/` (QR-kod shu manzilga olib boradi) | Yo'q. Faqat ism va telefon | Yo'nalish, shifokor, navbat olish, o'z navbati, baho | Hamma joydan (mehmon Wi-Fi) |
| **Resepshn** | `/reception` | Ha | Hamma shifokor holati, navbat, bemor yozish, ustuvor, tanaffus, bekor qilish | Faqat xodimlar Wi-Fi'si |
| **Shifokor** | `/doctor` | Ha, har shifokorning o'zi | Faqat o'z bemorlari: Keyingi bemor, Bemor kelmadi | Faqat xodimlar Wi-Fi'si |
| **Egasi** | `/owner` | Ha | Statistika, audit jurnali, shifokor qo'shish, filiallar | Xodimlar Wi-Fi'si (bulutli rejimda istalgan joydan) |
| **Zal ekrani** | `/tv` | Ha (bir marta kiriladi) | Katta raqamlar va QR | Faqat xodimlar Wi-Fi'si |

Misol: klinikaning manzili `http://navbat.klinika` bo'lsa, bemor shu manzilni QR orqali ochadi, resepshn `http://navbat.klinika/reception` ni ochadi. Domen bilan bulutli rejimda bu `https://klinika.sizningdomen.uz/reception` bo'ladi.

## Xavfsizlik qanday ishlaydi

1. **Manzilni yashirish himoya emas.** Bemor `/owner` manzilini bilib olsa ham: (a) xodimlar tarmog'idan tashqarida server uni rad etadi (403), (b) tarmoqda bo'lsa ham login va parolsiz API ruxsat bermaydi (401/403).
2. **Rollar serverda tekshiriladi**, sahifada emas. Shifokor tokeni bilan egasi ma'lumotini so'rab bo'lmaydi.
3. **Har kimning o'z logini.** Umumiy "admin/123" bo'lmaydi: har amal kim qilgani bilan audit jurnalga yoziladi.
4. **Parollar** kamida 8 belgi, serverda scrypt bilan hash qilinib saqlanadi. Noto'g'ri parol 5 marta kiritilsa, 5 daqiqaga bloklanadi.
5. **Bemor** boshqa bemorning navbatini ko'ra olmaydi: har navbatga tasodifiy uzun kod beriladi.

## Kim kimga login beradi

- **Egasi** yagona boshliq: shifokor qo'shganda uning logini va paroli yaratiladi.
- Resepshn logini egasi bilan birga yaratiladi.
- Xodim ketganda loginini o'chirish kerak.

## Hozir tayyor va hozir yo'q

**Tayyor (server):** login, rollar, navbat qoidalari, ustuvorlik, kelmadi, tanaffus, statistika, audit jurnali, tezlik cheklovi.

**Hali yo'q (keyingi qadamlar):**
- Har rol uchun **alohida sahifalar** (hozir faqat API va umumiy demo `index.html`)
- Parolni o'zgartirish va xodim loginini o'chirish tugmasi
- Ikki bosqichli kirish (2FA), ayniqsa bulutli rejim uchun
- Ichki tarmoqda HTTPS (mahalliy rejimda hozir HTTP, shuning uchun xodimlar Wi-Fi'si kuchli parolli va mehmon tarmog'idan ajratilgan bo'lishi shart)
- Telegram bot va eslatmalar

## Bemor yo'li (oddiy tilda)

1. Klinikaga kirib QR-plakatni ko'radi (Wi-Fi uchun alohida QR bo'lishi mumkin).
2. Telefon kamerasi bilan skanerlaydi: navbat sahifasi ochiladi, ro'yxatdan o'tish yo'q.
3. Yo'nalish va shifokorni tanlaydi, ismini yozadi.
4. Navbat raqamini va "sizdan oldin N kishi" ni ko'radi. Sahifa o'zi yangilanadi.
5. Navbati kelganda telefon xabar beradi, zal ekranida ham raqami chiqadi.
6. Qabuldan keyin baho qoldiradi.
