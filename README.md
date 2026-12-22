# Price Overlay (Path of Exile 2)

วางป้ายราคาตลาดทับไอเทมในเกม · ไม่มีการล็อกอิน เป็นแค่ overlay

ตอนนี้รองรับ: หน้าต่าง Favours ของ **Ritual**

## [⬇ ดาวน์โหลด PriceOverlay.exe](https://github.com/chanagundpt/poe2-price-overlay/releases/latest/download/PriceOverlay.exe)

โหลดไฟล์เดียว ดับเบิลคลิก ใช้ได้เลย ไม่ต้องติดตั้ง

![หน้าต่างโปรแกรม](developer/docs/screenshot.png)

## วิธีใช้

1. เปิด `PriceOverlay.exe` ครั้งแรกจะโหลดรูปไอเทมราว 1,100 รูป รอจนขึ้นว่า "พร้อม"
2. ตั้งค่าจอในเกมเป็น **วินโดว์แบบเต็มจอ** (Windowed Fullscreen) แทน Fullscreen ไม่อย่างนั้นป้ายราคาอาจไม่ขึ้น
3. เปิดหน้าต่าง Favours ในเกม ป้ายราคาจะขึ้นเอง

กด `F6` เพื่อเปิด/ปิดป้าย ปิดหน้าต่างโปรแกรมคือเลิกใช้

มีเวอร์ชันใหม่: ปุ่มล่างสุดจะเป็นสีทอง กดแล้วโปรแกรมดาวน์โหลดและเปิดใหม่เอง

Windows อาจขึ้น "Windows protected your PC" เพราะไฟล์ไม่มีลายเซ็นดิจิทัล กด More info แล้ว Run anyway ถ้าไม่มั่นใจ ดูโค้ดทั้งหมดหรือสร้างไฟล์เองได้ในโฟลเดอร์ [developer](developer)

## ความปลอดภัย

- **ไม่มีการล็อกอิน** ไม่ขอรหัสผ่าน ไม่ขอข้อมูลบัญชีเกมหรือ Steam
- **เป็นแค่ overlay** ดูภาพหน้าจอบริเวณหน้าต่าง Favours แล้ววางป้ายราคาทับ ภาพไม่ถูกบันทึกหรือส่งออกไปไหน
- ไม่อ่านหน่วยความจำเกม ไม่แก้ไฟล์เกม ไม่แทรกโค้ดเข้าเกม
- ไม่กดปุ่มหรือคลิกแทนผู้เล่น
- ไม่ต้องใช้สิทธิ์ Administrator
- ต่ออินเทอร์เน็ตแค่ 3 ที่ ผ่าน HTTPS เพื่อดาวน์โหลดอย่างเดียว: `api.poe2scout.com` (ราคา), `web.poecdn.com` (รูปไอเทม) และ GitHub (เช็กเวอร์ชันใหม่)
- ไม่อัปเดตตัวเองโดยไม่ถาม: ต้องกดปุ่มก่อน และตรวจ SHA256 ของไฟล์ก่อนติดตั้ง

โปรแกรมนี้ทำโดยผู้เล่น ไม่เกี่ยวข้องกับ Grinding Gear Games และ GGG ไม่ได้ตรวจหรือรับรอง

## อ่านป้าย

| ป้าย | ความหมาย |
|---|---|
| `1.5d` `12c` `8ex` | Divine, Chaos, Exalted ต่อ 1 ชิ้น (ไม่คูณจำนวนในกอง) |
| `~` นำหน้า | Unique: เป็นราคากลาง ไม่ได้ดู mod |
| `?` ต่อท้าย | รูปคล้ายไอเทมอื่นที่ราคาต่างกันมาก ให้เช็กเอง |
| ไม่มีป้าย | ไม่รู้จัก, เป็น rare, หรือ defer/ซื้อไปแล้ว |

ราคาอัปเดตเองทุก 30 นาที ถ้าโหลดไม่ได้จะใช้ราคาชุดล่าสุดและขึ้นเตือนสีแดง

ต้องใช้ Windows 10 (2004) ขึ้นไป ทดสอบกับจอ 16:9 ขนาด 1920x1080 และ 2560x1440

ลบโปรแกรม: ลบไฟล์ .exe และโฟลเดอร์ `%LOCALAPPDATA%\PriceOverlay`

## English

**[Download PriceOverlay.exe](https://github.com/chanagundpt/poe2-price-overlay/releases/latest/download/PriceOverlay.exe)**: one file, no installation.

Shows market prices over items in the game. Supported now: the Ritual Favours window. **No login, no account data. It is only an overlay**: it looks at screen pixels and draws labels on top. It does not read game memory, change game files, or send clicks or keys. It only downloads from `api.poe2scout.com` (prices), `web.poecdn.com` (item icons) and GitHub (new versions, installed only when you click the button). Run the game in Windowed Fullscreen, not Fullscreen; `F6` turns the labels on and off.

This product isn't affiliated with or endorsed by Grinding Gear Games in any way. Item icons and game art belong to Grinding Gear Games.

## ที่มา / credits

พัฒนาต่อจาก [PriceOverlay](https://github.com/drydream/priceoverlay) ของ drydream (MIT) / based on PriceOverlay by drydream.

## License

[MIT](LICENSE) ครอบคลุมเฉพาะโค้ด / covers the code only. ภาพจากเกม (`developer/src/anchor.png`, `developer/tests/samples/`) เป็นของ Grinding Gear Games / game images belong to Grinding Gear Games.
