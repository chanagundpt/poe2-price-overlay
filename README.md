# Price Overlay (Path of Exile 2)

วางป้ายราคาตลาดบนไอเทมในเกม · ไม่มีการล็อกอิน เป็นแค่ overlay

กด `F1` ในเกม 1 ครั้ง โปรแกรมดูภาพหน้าจอ 1 ภาพ แล้วแสดงราคาไอเทมที่เจอ 10 วินาที

หาราคาได้ 4 แบบ:

- **หน้าต่าง Favours ของ Ritual**: กด `F1` ราคาขึ้นบนรูปไอเทม
- **ชื่อไอเทมบนจอ**: กด `F1` โปรแกรมอ่านตัวหนังสือ เช่น `3x Artificer's Orb` ในหน้า Runeshape Combinations แล้ววางราคารวมไว้ข้างชื่อ (เกมต้องเป็นภาษาอังกฤษ)
- **Ctrl+C**: ชี้ไอเทมในเกมแล้วกด Ctrl+C ราคาจะขึ้นข้างเมาส์
- **ช่องค้นหา** ในหน้าต่างโปรแกรม: พิมพ์ชื่อภาษาอังกฤษบางส่วน

## [⬇ ดาวน์โหลด PriceOverlay.exe](https://github.com/chanagundpt/poe2-price-overlay/releases/latest/download/PriceOverlay.exe)

โหลดไฟล์เดียว ดับเบิลคลิก ใช้ได้เลย ไม่ต้องติดตั้ง

![หน้าต่างโปรแกรม](developer/docs/screenshot.png)

## วิธีใช้

1. เปิด `PriceOverlay.exe` ครั้งแรกจะโหลดรูปไอเทมราว 1,100 รูป รอราว 1 นาที โปรแกรมจะอยู่ที่ไอคอนมุมขวาล่างของจอ
2. ตั้งค่าจอในเกมเป็น **วินโดว์แบบเต็มจอ** (Windowed Fullscreen) แทน Fullscreen ไม่อย่างนั้นป้ายราคาอาจไม่ขึ้น
3. เปิดหน้าต่าง Favours หรือหน้าที่มีชื่อไอเทม แล้วกด `F1` ราคาจะขึ้นใน 1-2 วินาที เปลี่ยนหน้าหรือเลื่อนรายการแล้วให้กดใหม่

เปิด/ปิดการใช้งานได้ที่ปุ่มสลับในหน้าต่างโปรแกรมหรือคลิกขวาที่ไอคอน (ถ้าปิดเอฟเฟกต์ภาพเคลื่อนไหวใน Windows ไว้ หน้าต่างจะไม่เล่นอนิเมชัน) โปรแกรมทำงานเบื้องหลังเป็นไอคอนเล็กที่มุมขวาล่างของจอ (อาจอยู่หลังลูกศร ^) จุดเขียว = เปิดใช้งาน จุดแดง = ปิดอยู่ คลิกเพื่อเปิดหน้าต่าง คลิกขวาแล้วเลือก "ออกจากโปรแกรม" เพื่อเลิกใช้

มีเวอร์ชันใหม่: ปุ่มล่างสุดจะเป็นสีทอง กดแล้วโปรแกรมดาวน์โหลดและเปิดใหม่เอง

Windows อาจขึ้น "Windows protected your PC" เพราะไฟล์ไม่มีลายเซ็นดิจิทัล กด More info แล้ว Run anyway ถ้าไม่มั่นใจ ดูโค้ดทั้งหมดหรือสร้างไฟล์เองได้ในโฟลเดอร์ [developer](developer)

## ความปลอดภัย

- **ไม่มีการล็อกอิน** ไม่ขอรหัสผ่าน ไม่ขอข้อมูลบัญชีเกมหรือ Steam
- **เป็นแค่ overlay** ดูภาพหน้าต่างเกม 1 ภาพต่อการกด `F1` 1 ครั้ง ไม่อ่านเองเบื้องหลัง แล้ววางป้ายราคาทับ อ่านตัวหนังสือในเครื่องนี้เอง ภาพไม่ถูกบันทึกหรือส่งออกไปไหน
- ไม่อ่านหน่วยความจำเกม ไม่แก้ไฟล์เกม ไม่แทรกโค้ดเข้าเกม
- ไม่กดปุ่มหรือคลิกแทนผู้เล่น
- อ่านข้อความที่คัดลอก (clipboard) เฉพาะเมื่อกด Ctrl+C ตอนเกมอยู่หน้าสุด และใช้เฉพาะข้อความที่เป็นไอเทม
- ไม่ต้องใช้สิทธิ์ Administrator
- ต่ออินเทอร์เน็ตแค่ 3 ที่ ผ่าน HTTPS เพื่อดาวน์โหลดอย่างเดียว: `api.poe2scout.com` (ราคา), `web.poecdn.com` (รูปไอเทม) และ GitHub (เช็กเวอร์ชันใหม่)
- ไม่อัปเดตตัวเองโดยไม่ถาม: ต้องกดปุ่มก่อน และตรวจ SHA256 ของไฟล์ก่อนติดตั้ง

โปรแกรมนี้ทำโดยผู้เล่น ไม่เกี่ยวข้องกับ Grinding Gear Games และ GGG ไม่ได้ตรวจหรือรับรอง ผู้ใช้รับความเสี่ยงเอง ([กฎของ GGG](https://www.pathofexile.com/developer/docs): อ่านจอหรือ clipboard ได้ 1 ครั้งต่อการกดปุ่มเอง 1 ครั้ง)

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

Shows market prices over items in the game. It recognises icons in the Ritual Favours window, reads item names written on the screen (English game), and prices an item you copy with Ctrl+C. It runs behind a small icon next to the clock. **No login, no account data. It is only an overlay**: it takes one picture of the game window for each press of `F1`, and at item text you copy, and draws labels on top. It does not read game memory, change game files, or send clicks or keys. It only downloads from `api.poe2scout.com` (prices), `web.poecdn.com` (item icons) and GitHub (new versions, installed only when you click the button). Run the game in Windowed Fullscreen, not Fullscreen. Labels stay for 10 seconds.

This product isn't affiliated with or endorsed by Grinding Gear Games in any way. Item icons and game art belong to Grinding Gear Games.

## ที่มา / credits

พัฒนาต่อจาก [PriceOverlay](https://github.com/drydream/priceoverlay) ของ drydream (MIT) / based on PriceOverlay by drydream.

## License

[MIT](LICENSE) ครอบคลุมเฉพาะโค้ด / covers the code only. โมเดลอ่านตัวหนังสือ / text reading models: [Apache 2.0](developer/src/models/README.md). ฟอนต์ / font Alegreya: [OFL 1.1](developer/src/font/LICENSE). ภาพจากเกม (`developer/src/anchor.png`, `developer/tests/samples/`) เป็นของ Grinding Gear Games / game images belong to Grinding Gear Games.
