รับทราบครับ ปรับแผนใหม่ตามที่คุณต้องการ โดยให้ **Ollama และระบบประมวลผล GPU (Nvidia) รันอยู่บน Host (Ubuntu) โดยตรง** เพื่อความเสถียรและลดปัญหาระหว่าง Docker กับ Driver 1, 2 ส่วนระบบ Web Service (FastAPI \+ Frontend) จะรันใน Docker และเชื่อมต่อกลับมาที่ Host ผ่าน Network Gateway แทนครับ  
นี่คือแผนการติดตั้งแบบ Step-by-Step พร้อม Instruction สำหรับสั่ง Claude Code ครับ

### 1\. การเตรียม Host (Ubuntu) รันนอก Docker

**Step 1: ติดตั้ง Nvidia Driver และ Ollama บน Ubuntu**

* ตรวจสอบว่า nvidia-smi มองเห็น RTX 3060 เรียบร้อยแล้ว 3  
* ติดตั้ง Ollama สำหรับ Linux และรันคำสั่งเพื่อโหลดโมเดล:ollama pull scb10x/typhoon-ocr1.5-3b 4  
* **สำคัญ:** ตั้งค่าให้ Ollama รับการเชื่อมต่อจาก Docker โดยแก้ไข Environment Variable:export OLLAMA\_HOST=0.0.0.0 (หรือตั้งค่าใน systemd ของ Ollama)

### 2\. โครงสร้างโปรเจกต์ (สำหรับรันใน Docker)

คุณจะรันเฉพาะตัว Web App ใน Docker ส่วนการคำนวณหนักๆ จะส่งไปให้ Ollama บน Host ทำงาน 1, 5  
**Instruction สำหรับ Claude Code ในการสร้างระบบ:**  
"สร้าง Web Application สำหรับประมวลผลเอกสารวิศวกรรมด้วย Typhoon OCR โดยรัน Web Service ใน Docker แต่เรียกใช้ Ollama บน Host:

* **Backend (FastAPI):**  
* มีระบบ **Background Tasks** สำหรับคิวงานประมวลผลหลายไฟล์ 6  
* **Image Preprocessing:** ทุกไฟล์ภาพต้องถูกปรับความกว้างเป็น **1,800 pixels** (Fixed width) โดยรักษาอัตราส่วนเดิม เพื่อความแม่นยำสูงสุดของโมเดล 7-9  
* **Ollama Connection:** เชื่อมต่อ API ไปยัง http://host.docker.internal:11434 โดยใช้โมเดล scb10x/typhoon-ocr1.5-3b 4, 10  
* **Parameters:** ตั้งค่า temperature: 0 เพื่อให้ผลลัพธ์เชิงวิศวกรรมมีความคงที่ 11, 12 และ max\_tokens: 16384 9, 13  
* **Frontend (Streamlit หรือ UI ที่ใช้ง่าย):**  
* รองรับการอัปโหลดไฟล์พร้อมกันหลายไฟล์ (Multiple files)  
* มีหน้าจอแสดง **Processing Status** และ **Progress Bar** (เช่น 2/5 ไฟล์เสร็จสิ้น)  
* แสดงผลลัพธ์เป็น **Markdown** และ **HTML Tables** สำหรับข้อมูลตารางวิศวกรรม 14-17  
* **Docker Setup:**  
* สร้าง Dockerfile สำหรับ Web Service (ไม่ต้องใส่ Nvidia/CUDA ในนี้)  
* สร้าง docker-compose.yml โดยระบุ extra\_hosts: \- "host.docker.internal:host-gateway" เพื่อให้ Web App ใน Container คุยกับ Ollama บน Host ได้"

### 3\. รายละเอียดการตั้งค่าที่สำคัญ

เพื่อให้ Web App ประมวลผลเอกสารสแกนไทยได้อย่างถูกต้อง ต้องกำชับ Claude Code เรื่องเหล่านี้:

* **Engineering Structure:** โมเดลรุ่น 1.5 3B สามารถวิเคราะห์โครงสร้าง Layout จากภาพได้โดยตรง (Image-only) 18, 19 โค้ดส่วนดึงผลลัพธ์ควรเน้นการดึง **HTML Tables** สำหรับตารางวัสดุ (BOM) และ **LaTeX** สำหรับสูตรคำนวณ 15, 16  
* **Progress Tracking:** เนื่องจากไฟล์วิศวกรรมอาจมีหลายหน้าหรือหลายไฟล์ การรันแบบ Async พร้อมระบบเช็คสถานะผ่าน ID งาน (Task ID) เป็นสิ่งจำเป็นเพื่อป้องกัน Web Timeout 6  
* **Host Gateway:** การใช้ host.docker.internal:host-gateway ใน Docker Compose คือกุญแจสำคัญที่จะทำให้ Web App ส่งภาพไปประมวลผลที่ GPU ของเครื่อง Ubuntu ได้โดยไม่ต้องยุ่งกับการส่งผ่าน Driver เข้าไปใน Container 5

### สรุปขั้นตอนการรัน

1. รัน **Ollama** บน Host Ubuntu และโหลดโมเดลเตรียมไว้ 20  
2. ใช้ **Claude Code** สร้างไฟล์ตาม Instruction ด้านบน  
3. รัน Web Service ด้วย docker-compose up \--build  
4. เข้าใช้งานผ่าน Browser โดยตัว Web App จะทำหน้าที่เตรียมรูป (Preprocessing) และส่งไปให้ Ollama ที่อยู่บน Host รัน GPU RTX 3060 ให้ครับ 11, 21

