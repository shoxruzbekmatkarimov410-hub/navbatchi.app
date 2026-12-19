# Navbatchi: klinikaga o'rnatish qo'llanmasi

> Holat: server (`main.py`, `core.py`) tayyor. O'rnatish skripti (`deploy/install.sh`) hali **sinalmagan**:
> avval o'z test kompyuteringda sinab ko'r, keyin klinikada ishlat.
> Bemor, resepshn, shifokor va egasi **sahifalari** hali yozilmagan (hozir faqat API va demo `index.html` bor).

## 1. Ikki xil joylashtirish

| | A. Mahalliy (tavsiya, boshlash uchun) | B. Bulutli (domen bilan) |
|---|---|---|
| Server qayerda | Klinika ichida, kichik kompyuter | Ijaraga olingan server (VPS) |
| Internet uzilsa | Ishlayveradi | Ishlamaydi |
| Manzil | `http://navbat.klinika` yoki IP | `https://klinika.sizningdomen.uz` |
| Xodim sahifalari | Faqat xodimlar Wi-Fi'sidan ochiladi | Istalgan joydan (faqat login himoyasi) |
| Egasi uydan ko'rishi | Qo'shimcha VPN kerak | Darrov |
| Bemor ma'lumoti qayerda | Klinikaning o'zida | Tashqi serverda (huquqiy tomonini tekshiring) |

Boshlash uchun **A** ni tanla: internetga bog'liq emas va ma'lumot klinikada qoladi.

## 2. Jihozlar (A rejim)

- Mini-PC yoki eski normal kompyuter (4 GB RAM yetadi, **SSD** bo'lsin)
- **UPS**: svet o'chganda baza buzilmasligi uchun
- Wi-Fi router (ikkita tarmoq qo'ya oladigani)
- Zal ekrani uchun TV va brauzer ochadigan qurilma
- Chop etilgan **QR-plakat** (kirishda va resepshnda)
- Zaxira nusxa uchun tashqi disk yoki USB

## 3. Tarmoq sxemasi

Routerda **ikkita Wi-Fi** bo'ladi:

1. **"Klinika-Xodimlar"**: kuchli parol, faqat resepshn, shifokor, egasi va TV ulanadi. Masalan tarmoq `192.168.10.0/24`.
2. **"Klinika-Bemorlar"** (mehmon): bemorlar ulanadi. Routerda **client isolation** (qurilmalar bir-birini ko'rmasin) yoqiladi va xodimlar tarmog'iga yo'l yopiladi.

Serverga **doimiy IP** bering, masalan `192.168.10.10` (routerda "DHCP reservation").

Nima uchun bu muhim: bemorlar faqat navbat sahifasini ko'radi. Xodimlar sahifalari (`/reception`, `/doctor`, `/owner`, `/tv`) faqat xodimlar tarmog'idan ochiladi, bu qoidani serverning o'zi (Caddy) qo'llaydi.

**Manzil nomi:** routerda "local DNS" bo'lsa `navbat.klinika` → `192.168.10.10` deb yozing. Bo'lmasa QR-kodga IP manzilning o'zini qo'ying. (`.local` nomlar Android telefonlarda ishonchli ishlamaydi.)

## 4. Serverga Linux o'rnatish

1. Ubuntu Server 24.04 LTS ni flesh-diskdan o'rnating.
2. Alohida foydalanuvchi yarating, kuchli parol qo'ying, SSH'ni yoqing.
3. `sudo apt update && sudo apt upgrade -y`

## 5. Dasturni o'rnatish

Loyiha papkasini (main.py, core.py, requirements.txt, deploy/ va h.k.) serverga ko'chiring, so'ng:

```
cd navbatchi
sudo STAFF_NET=192.168.10.0/24 ./deploy/install.sh
```

Skript nima qiladi: kerakli dasturlarni o'rnatadi, `/opt/navbatchi` ga joylaydi, alohida cheklangan foydalanuvchi bilan servisni yoqadi (kompyuter o'chib yonsa o'zi ishga tushadi), Caddy (sahifalarni cheklovchi) va devorni sozlaydi, kunlik zaxira vazifasini qo'yadi.

Oxirida ekranda **owner** va **reception** parollari bir marta chiqadi. Saqlab qo'ying. Yo'qolsa: `sudo journalctl -u navbatchi | grep BIRINCHI`.

## 6. Birinchi sozlash

Egasi paneli (`/owner`) yozilguncha sozlash vaqtincha API oynasi orqali qilinadi. Ishlab turgan tizimda `/docs` yopiq (Caddy uni yashiradi), shuning uchun o'z kompyuteringdan SSH tunnel och:

```
ssh -L 8000:127.0.0.1:8000 foydalanuvchi@192.168.10.10
```

so'ng o'z brauzeringda `http://127.0.0.1:8000/docs` ni och. Bu server oldidagi Caddy'ni aylanib o'tadi, shuning uchun faqat SSH paroli bor odam kira oladi.

1. `Authorize` tugmasida `owner` va uning paroli bilan kiring.
2. `POST /doctors` orqali haqiqiy shifokorlarni kiriting (xona, yo'nalish, tajriba, shifokor logini va paroli, kamida 8 belgi).
3. Boshlang'ich 5 ta soxta shifokor bazada turadi. O'chirish tugmasi hali yo'q, shuning uchun serverda: `sudo -u navbatchi sqlite3 /opt/navbatchi/navbatchi.db "DELETE FROM doctors WHERE id IN (1,2,3,4,5);"` (navbat yozilmagan paytda). Keyingi versiyada buni tugma qilamiz.
4. Resepshn parolini resepshn xodimiga bering, egasi parolini faqat egasiga.

## 7. Tekshiruv ro'yxati (topshirishdan oldin)

- [ ] Telefon "Klinika-Bemorlar" Wi-Fi'ga ulanib, QR orqali navbat oladi
- [ ] Shifokor "Keyingi bemor" bossa, zal ekrani yangilanadi
- [ ] Bemor telefonidan `/owner` ochilmaydi (403 chiqadi)
- [ ] Noto'g'ri parol 5 marta kiritilsa, bloklanadi
- [ ] Serverni o'chirib yoqing: dastur o'zi turdimi?
- [ ] `sudo navbatchi-backup` ishlaydi va `/var/backups/navbatchi` da fayl paydo bo'ladi
- [ ] Zaxira nusxadan tiklashni sinab ko'rdingizmi (fayl nusxasini `navbatchi.db` o'rniga qo'yish)

## 8. O'qitish (30-60 daqiqa)

- **Resepshn:** bemorni qo'lda yozish, ustuvor belgisi, tanaffus, bekor qilish.
- **Shifokor:** faqat bitta narsa: **Keyingi bemor**. Kelmasa: "Bemor kelmadi".
- **Egasi:** statistika va "kim nima qildi" jurnali.
- Qog'ozga bitta sahifalik yo'riqnoma chiqarib resepshnga qoldiring.

## 9. Zaxira nusxa

Server har kuni 02:00 da baza nusxasini oladi va 30 kun saqlaydi. Lekin nusxa **o'sha diskning o'zida** turibdi, disk buzilsa u ham yo'qoladi. Shuning uchun haftada bir marta `/var/backups/navbatchi` ni tashqi diskka ko'chiring (yoki shu ishni avtomatlashtiring).

## 10. Masofadan yordam va yangilash

Har safar borib yurmaslik uchun VPN (masalan WireGuard) qo'yish mumkin. Buni **klinika bilan yozma kelishib** qiling: sen serverga kira olasan, demak bemor ma'lumotiga ham yo'l ochiladi.

Yangilash: yangi fayllarni nusxalang, `sudo systemctl restart navbatchi`.

## 11. Muammo bo'lsa

| Belgi | Nima qilish |
|---|---|
| Sayt ochilmayapti | `sudo systemctl status navbatchi` va `sudo systemctl status caddy` |
| Xodim sahifasi 403 | Qurilma xodimlar Wi-Fi'siga ulanmagan yoki `STAFF_NET` noto'g'ri |
| Xatoning sababi | `sudo journalctl -u navbatchi -n 100` |
| Parol yo'qolgan | Parolni tiklash tugmasi hali yo'q: serverda yangi parol hash'ini bazaga yozish kerak (keyingi versiyada qo'shamiz) |
| Svet o'chib yonganda baza xato | Zaxira nusxani tiklang, UPS qo'ying |

## 12. Huquqiy eslatma

Bemor ismi va telefoni **shaxsiy ma'lumot**. Klinika bilan shartnomada nima saqlanishi, qancha muddat, kim javobgar ekani yozilsin. O'zbekistonda shaxsiy ma'lumotlar to'g'risidagi qonun bor, birinchi klinikadan oldin yurist yoki tajribali odam bilan tekshiring.
