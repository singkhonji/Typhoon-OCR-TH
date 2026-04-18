นี่คือคำแนะนำขั้นตอนการทำงาน (Step-by-Step Instruction) สำหรับการใช้ **Claude Code** เพื่อสร้าง Web App ประมวลผลเอกสารด้วย **Typhoon OCR 1.5** โดยใช้โครงสร้างตามที่คุณต้องการครับ

### ขั้นตอนที่ 1: ตรวจสอบความพร้อมของระบบ (System Check)

ก่อนเริ่มงาน ให้ตรวจสอบว่าเครื่อง Ubuntu ของคุณติดตั้งเครื่องมือที่จำเป็นนอก Docker ครบถ้วนแล้ว:

1. **NVIDIA Driver & CUDA:** รัน nvidia-smi เพื่อเช็คว่ามองเห็น RTX 3060 และ VRAM 12GB หรือไม่ **1**  
2. **Ollama (Host):** ติดตั้ง Ollama บน Ubuntu โดยตรง และตรวจสอบสถานะด้วย systemctl status ollama  
3. **Docker & Docker Compose:** ติดตั้งให้เรียบร้อยเพื่อรัน Web Service

### ขั้นตอนที่ 2: เตรียมโมเดลใน Ollama

เปิด Terminal บน Ubuntu และรันคำสั่งเพื่อโหลดโมเดลที่คุณระบุ:  
ollama pull scb10x/typhoon-ocr1.5-3b  
*หมายเหตุ: หากต้องการความเร็วและประหยัดทรัพยากร รุ่น scb10x/typhoon-ocr1.5-2b ก็เป็นทางเลือกที่ได้รับคำแนะนำว่ามีประสิทธิภาพสูงบนการ์ดจอระดับนี้ **2, 3***

### ขั้นตอนที่ 3: การใช้ Claude Code สร้างโปรเจกต์

สร้างโฟลเดอร์โปรเจกต์ (เช่น thai-engineering-ocr) แล้วเปิด **Claude Code** ในโฟลเดอร์นั้น จากนั้นให้ส่ง Instruction ต่อไปนี้ให้ Claude Code:  
**Instruction สำหรับ Claude Code:**  
"สร้าง Web Application สำหรับทำ OCR เอกสารวิศวกรรมภาษาไทย โดยมีเงื่อนไขดังนี้:

* **Backend (FastAPI):**  
* มี API สำหรับ Upload ไฟล์ภาพ/PDF หลายไฟล์พร้อมกัน  
* ใช้ระบบ Background Tasks ในการประมวลผลทีละไฟล์เพื่อป้องกันระบบค้าง  
* เชื่อมต่อกับ Ollama ที่รันบน Host ผ่าน http://host.docker.internal:11434  
* มี Endpoint สำหรับเช็ค Status ความคืบหน้า (Progress) ของแต่ละไฟล์  
* **OCR Logic:** ต้องปรับขนาดภาพให้กว้าง **1,800 pixels** (Fixed width) ก่อนส่งให้โมเดลเพื่อความแม่นยำสูงสุด **3, 4** และใช้ **Temperature 0** เพื่อให้ผลลัพธ์คงที่ **5**  
* **Frontend (Streamlit หรือ React):**  
* หน้าจอ Drag & Drop สำหรับอัปโหลดหลายไฟล์  
* แถบ Progress Bar แสดงสถานะการประมวลผล (เช่น 1/10 ไฟล์เสร็จแล้ว)  
* แสดงผลลัพธ์เป็น **Markdown** และ **HTML Tables** (สำหรับตารางวิศวกรรม) ตามความสามารถของโมเดล **6, 7**  
* **Infrastructure (Docker):**  
* สร้าง Dockerfile สำหรับรัน Web Service  
* สร้าง docker-compose.yml ที่มีการตั้งค่า extra\_hosts: \- "host.docker.internal:host-gateway" เพื่อให้ Container คุยกับ Ollama บน Host ได้"

### ขั้นตอนที่ 4: รายละเอียดทางเทคนิคที่ Claude ต้องใส่ในโค้ด

เพื่อให้ได้ความถูกต้องเชิงวิศวกรรม คุณควรเน้นย้ำรายละเอียดเหล่านี้กับ Claude:

* **Specific Prompting:** โมเดล Typhoon OCR 1.5 ต้องการ Prompt เฉพาะทางเพื่อให้ทำงานได้ถูกต้อง **8, 9** โดยปกติจะใช้โครงสร้างที่กำหนดหน้าที่ให้เป็นตัวสแกนเอกสาร  
* **Structured Output:** โค้ดส่วนแสดงผลต้องรองรับการแสดงผลแบบตาราง (HTML) เพราะเอกสารวิศวกรรมมักมีตารางข้อมูลวัสดุ (BOM) ซึ่งโมเดลนี้อ่านได้แม่นยำมาก **7, 10**  
* **PDF Handling:** หากมีการอัปโหลด PDF Claude ควรเขียนโค้ดเพื่อแยกหน้า PDF เป็นภาพก่อนส่งให้โมเดล (ใช้ library เช่น pdf2image หรือ poppler-utils) **11**

### ขั้นตอนที่ 5: การรันและทดสอบระบบ

หลังจาก Claude Code สร้างไฟล์เสร็จแล้ว:

1. **Start Web Service:**  
2. docker-compose up \--build  
3. **Access App:** เข้าใช้งานผ่าน Browser (เช่น http://localhost:8501 สำหรับ Streamlit)  
4. **Monitoring:** ตรวจสอบ VRAM ในขณะประมวลผลด้วย nvidia-smi โดยโมเดลรุ่น 3B จะใช้ VRAM อย่างมีประสิทธิภาพบน RTX 3060 ของคุณ **1**

### สรุปแผนผังระบบ (System Architecture)

* **Hardware:** Ubuntu \+ RTX 3060 (นอก Docker)  
* **Inference Engine:** Ollama \+ Typhoon OCR 1.5 (นอก Docker)  
* **Web App Layer:** FastAPI \+ UI App (ใน Docker Container)  
* **Communication:** Web App เรียกใช้ Ollama API ผ่านเครือข่ายภายในของ Docker Gateway

