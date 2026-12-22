# สำหรับคนเขียนโค้ด / for developers

ถ้าแค่อยากใช้โปรแกรม ไม่ต้องใช้โฟลเดอร์นี้ [โหลด PriceOverlay.exe](https://github.com/drydream/priceoverlay/releases/latest/download/PriceOverlay.exe) ได้เลย

ต้องมี Python 3.12 ขึ้นไป รันคำสั่งในโฟลเดอร์ `developer`

- **สร้าง exe**: ดับเบิลคลิก `build.bat` ได้ `PriceOverlay.exe` ที่โฟลเดอร์นอกสุด พร้อมค่า SHA256
- **เปิดจากโค้ด**: `pip install -r src/requirements.txt` แล้ว `python src/app.py`
- **เทสต์**: `python src/prices.py` หนึ่งครั้ง แล้ว `python tests/test_match.py`
