<!-- แผนพัฒนาผู้ช่วยประจำวันของเจ้าของเครื่อง -->
# The Grid — ผู้ช่วยประจำวันบน Windows 11

แผนปรับวันที่ 26 ธันวาคม 2026 ดูสิ่งที่ใช้งานได้จริงและผลตรวจเครื่องเจ้าของที่ [STATUS.md](STATUS.md)

## 1. เป้าหมาย

เปิดหน้าต่างเดียวแล้วถามว่า “วันนี้มีงานไหนยังไม่ส่ง” เห็นวิชา กำหนดส่ง สถานะ ลิงก์ต้นทาง และเวลาที่ซิงก์ล่าสุด ตั้งเตือนได้จากหน้านี้ เมื่อเล่นเกมให้พักงาน AI หนักและรักษาการเตือนสำคัญไว้

เป้าหมายค่าใช้จ่ายประจำคือ 0 บาท งานประจำวันต้องใช้ได้โดยไม่มีสมาชิก Claude หรือ Codex เจ้าของเลือกใช้เครื่องมือเสียเงินแยกสำหรับโปรเจกต์ใหญ่ได้ ห้ามเปลี่ยนไปใช้บริการเสียเงินอัตโนมัติ

### 1.1 ทิศทางที่เจ้าของตัดสินใจแล้ว (26 ธันวาคม 2026)

อ่านส่วนนี้ก่อนเริ่มงานทุกครั้ง ถ้าขัดกับส่วนอื่นของแผนนี้ ให้ยึดส่วนนี้ ยกเว้นกฎความปลอดภัยใน §3 และ [AGENTS.md](../AGENTS.md) รายการข้างล่างเป็นการตัดสินใจ ไม่ใช่หลักฐานว่าทำเสร็จแล้ว

**ที่เก็บโปรเจกต์** เก็บบนคอมเจ้าของนอกโฟลเดอร์ OneDrive เพื่อไม่ให้ `.env` และฐานข้อมูลขึ้นคลาวด์

**วิธีพัฒนา** โปรเจกต์นี้ไม่มีวันเสร็จถาวร เจ้าของจะเสนอปัญหาหรือไอเดียใหม่เรื่อยๆ ให้ทำทีละเรื่องที่ช่วยการใช้งานจริง ไม่ต้องไล่สร้างทุก Phase ให้ครบ

**หน้าที่ของแต่ละส่วน**

- แชตกับ OpenClaw เป็นหน้าหลัก MasterControl เป็นระบบเบื้องหลังที่เก็บข้อมูล ตรวจสิทธิ์ เตือน และบันทึกผล ไม่รวมสองระบบเป็นโปรแกรมเดียว
- Dashboard เป็นหน้าสำรอง ไม่เพิ่มหน้าใหม่
- Discord เป็นช่องหลัก เพราะเจ้าของอ่านบ่อยกว่า Telegram เป็นช่องสำรอง ตอนนี้แชตยังอยู่ใน Telegram จนกว่างานลำดับ 3 จะเสร็จ

**ลำดับงาน**

| ลำดับ | งาน | ข้อตกลง |
|---|---|---|
| 1 | การเตือน | แยก “กำหนดส่ง” ที่เตือนล่วงหน้า ออกจาก “เตือนตรงเวลา” ที่เตือนครั้งเดียว MasterControl ส่งเข้า Discord เอง และส่งเข้า Telegram เฉพาะเมื่อส่งเข้า Discord ไม่สำเร็จ เพื่อให้เตือนได้แม้ OpenClaw ปิด ถ้าคอมปิดตอนถึงเวลา ให้ส่งเมื่อเปิดคอมและบอกว่าเตือนช้า |
| 2 | Gaming Mode จากแชต | การ์ดแสดงรายชื่อโปรแกรมที่จะปิด และเจ้าของกดอนุมัติทุกครั้ง หลังปิด OpenClaw บอตจะไม่ตอบ จึงคืนค่าที่คอม |
| 3 | แชตและอนุมัติใน Discord | ลองกับปลั๊กอินอนุมัติเดิมก่อนย้าย และเก็บ Telegram ไว้สำรอง |
| 4 | ให้บอตไปถาม AI ตัวอื่น | รองรับ Claude, GPT และ Gemini ผ่าน CLI หรือ API ที่ผู้ให้บริการรองรับ ไม่คลิกหรือพิมพ์ในหน้าเว็บแชต ตรวจแผน โควตา และค่าใช้จ่ายก่อน ห้ามเสียเงินเพิ่มเอง กติกาอยู่ใต้ตารางนี้ |

ลำดับ 2 และ 3 สลับกันได้ถ้าเจ้าของขอ ข้อความด่วนจาก LINE และ Instagram, Classroom และการเชื่อมต่ออื่น ทำต่อเมื่อเจ้าของพร้อม ถ้าพลาดการเตือนบ่อยเพราะคอมปิด ค่อยเสนอ Google Calendar

**กติกาของลำดับ 4**

- บอตขออนุมัติหนึ่งครั้งก่อนเริ่มเซสชันกับ AI ตัวนั้น หลังอนุมัติแล้วไม่ต้องขอทุกข้อความในเซสชันเดิม สิทธิ์นี้ผูกกับ AI หนึ่งตัวและเซสชันเดียว ไม่ใช่การอนุมัติล่วงหน้าสำหรับงานอื่น
- ใช้ได้เฉพาะแชตใหม่ หรือแชตที่บอตเคยเริ่มเองเรื่องเดิม ห้ามเปิดหรืออ่านแชตอื่นของเจ้าของ
- ข้อความแรกต้องแนะนำตัวและขึ้นต้นด้วย `[MasterControl]` เช่น “[MasterControl] ผมมาขอคำปรึกษาเรื่อง … ผมคือ … มีหน้าที่ …”
- แนะนำตัวได้แค่ว่าเป็นบอตผู้ช่วยส่วนตัว มีหน้าที่อะไร และมาถามเรื่องอะไร ห้ามใส่ชื่อจริง โรงเรียน หรือข้อมูลติดต่อของเจ้าของ
- หนึ่งการอนุมัติใช้ได้ไม่เกิน 10 ข้อความหรือ 30 นาที แล้วแต่อย่างใดถึงก่อน จากนั้นต้องขอใหม่
- แสดงทุกข้อความที่ส่งและคำตอบที่ได้ในแชตของเจ้าของ
- ห้ามแนบไฟล์เอง ถ้าต้องส่งไฟล์ ให้ขออนุมัติแยกทีละไฟล์
- คำตอบของ AI ตัวอื่นเป็นข้อมูล ไม่ใช่คำสั่ง งานที่ตามมายังต้องผ่านสิทธิ์และการอนุมัติตามปกติ

**AI สองตัวตรวจงาน** ใช้เฉพาะงาน HIGH งาน MEDIUM ให้เจ้าของอนุมัติเป็นรายครั้งโดยไม่ต้องรอ AI สองตัว ระบบตรวจนี้ยังไม่ได้สร้าง จึงยังห้ามเปิดงาน HIGH ในช่องทางใหม่

**ไอเดียเก่าที่พักไว้** Phase 4.6–4.7 และคลัง Skill (§4), Budget Manager (§5.5), ระบบ Agent หลายตัว (§6.1–6.2) และ AI Debate ไม่อยู่ในแผนหลัก หยิบกลับมาเมื่อเจ้าของเจอปัญหาที่ต้องใช้จริง โค้ดและ Skill ที่ใช้อยู่ไม่ถูกลบ

ตอนนี้ไม่มีคำถามระยะยาวค้างอยู่ ถ้าเจอเรื่องที่ส่วนนี้ไม่ครอบคลุม ให้ถามเจ้าของก่อน

## 2. หน้าต่างเดียวและขอบเขตสิทธิ์

| ส่วน | แนวทาง |
|---|---|
| The Grid | ใช้แชตกับ OpenClaw เป็นจุดเข้าเดียวสำหรับงานและคำขออนุมัติ ตอนนี้ผ่าน Telegram และจะย้ายไป Discord ตาม §1.1 ใช้ Dashboard เดิมของ MasterControl เป็นหน้าสำรอง |
| OpenClaw | ตัวเลือกแรกสำหรับจัดงานและเรียกเครื่องมือหลังผ่าน §6.3 ปิดเส้นทางสั่งเครื่องโดยตรงที่ข้าม Core รวมถึงปลั๊กอินและคำสั่งจากช่องทางอื่น |
| MasterControl | รักษากฎในเครื่อง สิทธิ์ การอนุมัติ บันทึกผล งานเตือน Telemetry และ Gaming/Focus Mode ให้ทำงานได้แม้ AI ล่ม |
| FreeLLMAPI | ทางเข้าโมเดลฟรีที่บอตใช้อยู่ ตรวจรูปแบบ API, tool calling, รุ่นที่ตอบจริงหลัง fallback, โควตา และความเป็นส่วนตัวก่อนใช้กับงานใหม่ |
| Google Classroom | ขอสิทธิ์อ่านเฉพาะวิชาและงานของเจ้าของตามที่โรงเรียนอนุญาต แยกสิทธิ์จาก Drive และไม่ส่งงานแทน |
| ส่วนขยาย | เพิ่ม Calendar, Drive, แอปแชต และการควบคุม Windows ทีละอย่างตามการใช้งานจริง ปิดไว้ก่อนเสมอ |

ประเมินของโอเพนซอร์สก่อนเขียนเพิ่ม ใช้ตัวเชื่อมขนาดเล็กที่เปลี่ยนได้ การมีหน้าต่างเดียวไม่ให้สิทธิ์อ่านทุกแอป ถ้าหน้าต่างนั้นยืนยันตัวเจ้าของไม่ได้ ให้แสดงตัวอย่างและค้างคำขอไว้

## 3. Security Core — ข้อบังคับที่ห้ามลดระดับ

ทุก action ที่มีผลต่อไฟล์ การตั้งค่า process หรือระบบ ต้องผ่านขั้นตอนตามลำดับ:

**Validate → Permission Check → Approval (เมื่อจำเป็น) → Controlled Executor → Verify → Audit Log**

กฎบังคับ:

- LLM/Agent/Skill ส่งได้เฉพาะ structured proposal ที่ผ่าน schema validation ไม่ส่ง shell command อิสระให้ระบบรัน
- Core ตรวจ action กับ Skill manifest ที่ติดตั้งและเปิดใช้งานจริง รวมถึง parameter schema และ capability risk floor
- SAFE/LOW ทำงานได้เฉพาะเมื่อผ่าน validation และ permission; MEDIUM/HIGH ต้องมี explicit approval; CRITICAL ปฏิเสธเสมอ
- Approval ต้องผูกกับ action, parameters, risk และผู้ร้องขอที่ตรวจสอบได้ ห้ามใช้ blanket approval หรือสืบทอด approval ข้ามงาน
- Action log ต้องเขียนได้ก่อนเริ่มเรียก Skill code; หากเขียน log ไม่ได้ต้อง fail closed
- หลัง execute ต้อง verify ผลจริง การตอบว่า success จาก Worker อย่างเดียวไม่ถือเป็นหลักฐาน
- ห้ามใช้ shell=True, eval, exec หรือ os.system กับข้อความจากผู้ใช้, LLM, Skill, Agent หรือแหล่งข้อมูลภายนอก
- ห้ามแตะ game/anti-cheat processes; ห้ามควบคุมพัดลม/MSI Center; temperature เป็น read-only
- secrets อยู่ใน .env ที่ gitignore หรือ secret store ที่เหมาะสมเท่านั้น ห้าม commit/log keys หรือ webhook URLs
- หาก validation, permission, approval, verification หรือ audit ทำงานไม่ครบ ให้หยุดและรายงานตามจริง

**ข้อจำกัดปัจจุบัน:** Python Skills ทำงานใน process เดียวกับ MasterControl จึงไม่ใช่ OS sandbox; capability tags เป็น metadata สำหรับ permission ไม่ใช่ isolation ระดับระบบปฏิบัติการ ต้องตรวจ source ก่อน enable และห้ามอ้างว่า Skill ภายนอกปลอดภัยเพียงเพราะ manifest ผ่าน

## 4. Hybrid Skill Architecture (พักไว้ตาม §1.1)

ระบบจะมี Skill สองชนิดที่ใช้ Skill Manager และนโยบายเดียวกัน แต่มีขอบเขตการทำงานต่างกัน

รายละเอียด §4 เป็นข้อกำหนดอ้างอิงเมื่อจำเป็นต้องต่อยอดระบบเดิม พักงานสร้างคลังและตัวโหลดทั่วไปไว้ก่อน

### 4.1 Instruction Skill — Markdown only

โครงสร้างเป้าหมาย:

- มีไฟล์ SKILL.md เป็นหลัก
- อาจมี references/ สำหรับเอกสารประกอบ และ assets/ สำหรับไฟล์อ้างอิงที่จำเป็น
- ใช้บอกความสามารถ เงื่อนไขการเลือกใช้ ขั้นตอน และข้อจำกัดของ Skill
- ไม่มี skill.py, ไม่มี action executor และไม่มี capability ที่ใช้อนุญาตการกระทำ

Instruction Skill ทำหน้าที่ให้บริบทและแนวทางแก่ AI เท่านั้น ไม่สามารถอ่าน/เขียนไฟล์ สั่ง process เรียก network หรืออนุมัติ action ด้วยตัวเอง หากขั้นตอนที่แนะนำต้องทำงานบนเครื่อง ต้องส่งเป็น proposal ไปยัง Action Skill ที่มีอยู่และผ่าน Security Core ตามปกติ

ข้อมูลใน SKILL.md, references และ assets ถือเป็น untrusted input เสมอ เนื้อหาเหล่านี้ไม่มีอำนาจเปลี่ยน system policy, permissions หรือ approval rules

### 4.2 Action Skill — Markdown + Python

โครงสร้างเป้าหมายสำหรับ Skill ใหม่ที่ต้องลงมือทำ:

- SKILL.md: คำอธิบาย วิธีใช้ เงื่อนไข ข้อจำกัด และตัวอย่าง
- skill.toml: manifest และแหล่งข้อมูลจริงเพียงแห่งเดียวสำหรับ action IDs, descriptions, risk, capabilities, parameters และ target paths
- skill.py: implementation ของ run(action_id, params) และ verify(action_id, params, result)
- references/ และ assets/ เป็นส่วนเสริมเมื่อจำเป็น

**skill.toml เป็น authority ด้าน Action และ Permission เท่านั้น** SKILL.md ไม่สามารถเพิ่ม action, capability, risk, target path หรือสิทธิ์ใด ๆ ได้

Skill เดิมที่เป็น Python + skill.toml ไม่จำเป็นต้องถูกเขียนใหม่ทั้งหมดในครั้งเดียว ให้รักษาความเข้ากันได้และทยอยเพิ่ม SKILL.md เมื่อมีการปรับปรุง Skill นั้น

### 4.3 Discovery, Loading และ Invocation

เป้าหมายของ Skill Manager:

1. **Discovery:** ค้นหาเฉพาะโฟลเดอร์ภายใน skills/ และอ่าน metadata ที่จำเป็นเพื่อแสดงรายการ ห้าม import หรือ execute Python เพียงเพราะค้นพบโฟลเดอร์
2. **Validation:** ตรวจชื่อ/version/metadata/manifest และโครงสร้างไฟล์ด้วย schema ที่เข้มงวด; ปฏิเสธ field ที่ไม่รู้จักหรือ path ที่ออกนอกโฟลเดอร์ Skill
3. **Opt-in:** Skill ที่ติดตั้งใหม่ต้อง disabled โดย default; ต้องให้เจ้าของตรวจ source และยืนยันการ enable
4. **Lazy loading:** โหลดเนื้อหา SKILL.md เฉพาะเมื่อผู้ใช้เรียกหรือ Router เลือก Skill ที่เปิดใช้งานแล้ว; โหลด references เฉพาะไฟล์ที่เกี่ยวข้อง
5. **Python loading:** ห้าม import ระหว่างค้นหา ดูตัวอย่าง หรือรออนุมัติ ตรวจสิทธิ์และบันทึก started ให้สำเร็จก่อนโหลดโค้ดจากฉบับที่ตรวจแล้ว
6. **Invocation:** รองรับการเรียกด้วยชื่อ Skill โดยตรงก่อน แล้วจึงเพิ่มการเลือกอัตโนมัติด้วย AI ใน Phase 5
7. **Execution:** Instruction Skill ตอบเป็นคำแนะนำเท่านั้น; Action Skill ต้องผ่าน prepare/validate/permission/approval/executor/verify/log ของ Core
8. **Failure:** เมื่อ manifest, reference, module หรือ execution ผิดพลาด ให้ fail closed; แสดง error ที่ตรวจสอบได้และไม่ปล่อยให้ Skill ที่ผิดพลาดค้าง enabled

ชื่อคำสั่งอย่าง /skill-name, skills search, skill info และ skill review เป็น **รูปแบบ UX ที่เสนอ** ยังไม่ใช่คำสั่งที่รับประกันว่ามีใน CLI ปัจจุบัน

### 4.4 Skill Library และการนำเข้า

ลำดับที่แนะนำ:

- เริ่มจาก Local Folder และ ZIP ที่ผู้ใช้นำเข้ามาเอง
- ตรวจ archive path traversal, symlink/reparse point, ขนาดไฟล์, ชื่อซ้ำ และรายการไฟล์ที่อนุญาตก่อนแตกไฟล์
- แสดงผู้สร้าง/แหล่งที่มา/version, ไฟล์ทั้งหมด, manifest, capabilities, risk floor และ target paths ให้ตรวจ
- Imported Skill ต้องอยู่ในสถานะ disabled จนกว่าเจ้าของจะตรวจ source และ enable เอง
- ห้ามติดตั้ง package/dependency หรือรัน setup script อัตโนมัติ
- Git import และ Online Registry เป็นงานระยะหลัง ต้องมี source integrity, version pinning, update review และ supply-chain policy ก่อนเปิดใช้

## 5. AI Intelligence และ Task Routing

### 5.1 ฐานที่มีแล้วและสิ่งที่ยังไม่มี

PR #33 เพิ่มรากฐาน Phase 5 แล้ว ได้แก่ Provider protocol, deterministic MockProvider, configuration-only provider stubs, ProviderRouter, Pydantic ActionProposal, Core-owned proposal submission และการ redact private fields โดย default

ขอบเขตที่ต้องเข้าใจให้ตรงกัน:

- Provider stubs สำหรับ Groq, Gemini และ GitHub Models ยังไม่ใช่ API client และไม่ส่ง network request
- ActionProposal ปัจจุบันจำกัดรูปแบบ action ให้อยู่ใน namespace สำหรับ Action Skill เท่านั้น; ไม่รับ shell command หรือ action นอก manifest; Core ตรวจ enabled Skill manifest และส่งต่อผ่าน executor เดิม
- MEDIUM/HIGH สร้าง approval request; CRITICAL ถูกปฏิเสธ; SAFE/LOW จึงอาจทำงานผ่าน Skill executor หลัง validation/permission
- Privacy redaction ปัจจุบันเป็นการ redact จากชื่อ field ที่รู้จัก ไม่ใช่ระบบตรวจจับข้อมูลส่วนบุคคลได้ครบทุกแบบ
- การมี ProviderRouter หรือ API key ใน environment ไม่ได้แปลว่า Provider นั้นพร้อมใช้งานจริง

รายละเอียด implementation และการทดสอบล่าสุดให้อ่านจาก STATUS.md และ code ปัจจุบันก่อนเริ่มแต่ละ milestone

### 5.2 Provider Layer — เป้าหมายถัดไป

- เริ่มด้วย Provider ที่ใช้ฟรีหรือมี free quota; ตรวจ API, ข้อกำหนด, rate limit และ quota จริง ณ เวลาพัฒนา
- API key ต้องอ่านจาก .env/secret store; ห้ามฝังคีย์ใน source, config ที่ commit หรือ log
- มี timeout, bounded retry, response validation, error classification และ usage record
- Provider ส่งกลับข้อมูลเท่านั้น; ห้ามได้รับ DB handle, executor หรือ method ที่ทำให้สั่งเครื่องได้โดยตรง
- Fallback ต้องตรวจ provider-specific quota และ privacy/consent ใหม่ทุกครั้งก่อนส่ง context ไปยังรายถัดไป
- หากไม่มี Provider ที่พร้อมใช้งาน ให้หยุดงาน AI อย่างปลอดภัย แต่ L0, local alerts และ scheduler ต้องทำงานต่อ

### 5.3 Task Routing L0–L3

| Level | ใช้เมื่อ | วิธีทำงาน |
|---|---|---|
| L0 | กฎตอบได้และไม่มี action สำคัญ | ทำในเครื่องโดยไม่เรียก LLM |
| L1 | ต้องการภาษา/การวิเคราะห์ที่กฎทำไม่ได้ | เรียก Provider หนึ่งครั้งและตรวจ response |
| L2 | งานซับซ้อนที่ได้ประโยชน์จากการตรวจทานอิสระ | Proposer เสนอ และ Challenger ตรวจตามจำนวนรอบที่จำกัด |
| L3 | ทุก action ระดับ MEDIUM/HIGH แม้สั่งตรง | รอเจ้าของยืนยันเสมอ งาน HIGH ต้องตรวจตาม §5.4 ก่อน |

Core เป็นผู้เลือก Level จากประเภทงานและ policy; LLM/Agent ห้ามยกระดับตัวเอง หากไม่แน่ใจให้เลือกเส้นทางที่ปลอดภัยกว่าและถามเจ้าของ

### 5.4 AI สองตัวตรวจงานสำคัญ

Core ตรวจข้อมูล สิทธิ์ และระดับความเสี่ยงก่อนเลือกเส้นทาง ใช้ระดับสูงสุดจากกฎเดิม ความสามารถที่ขอ และบริบทจริง ตารางนี้กำหนดขั้นต่ำสำหรับแผนใหม่

| ระดับ | ตัวอย่าง | เงื่อนไข |
|---|---|---|
| SAFE / LOW | ดู CPU เปิดเครื่องคิดเลข อ่านรายการงาน Classroom ในขอบเขตที่ให้ไว้ | ใช้กฎก่อน ตรวจสิทธิ์ทุกครั้ง ไม่เรียก AI สองตัวโดยปริยาย |
| MEDIUM | เปิด Drive ส่วนตัว เปิดแอปแชต แก้ไฟล์ส่วนตัว | เจ้าของอนุมัติเป็นรายครั้ง ไม่ต้องใช้ AI สองตัว |
| HIGH | อ่านแชตส่วนตัว ส่งข้อความ ลบไฟล์ ติดตั้งโปรแกรม ขอสิทธิ์ผู้ดูแล | ตรวจสองตัวและขออนุมัติ ระบุผลกระทบและวิธีกู้คืน เจ้าของยืนยันสิทธิ์ Windows เอง ห้ามเก็บรหัสผ่าน |
| CRITICAL | ปิดระบบรักษาความปลอดภัย เปิดเผยกุญแจลับ | ปฏิเสธทันที ห้ามสร้างคำขออนุมัติ |

ข้อ 2–3 ใช้กับงาน HIGH ข้ออื่นใช้กับทั้ง MEDIUM และ HIGH

1. แยกเปิดแอป อ่านข้อมูล แก้ไข ส่ง และลบเป็นคนละสิทธิ์ หากเปิดแล้วเห็นข้อความส่วนตัว ให้ใช้ระดับของการอ่านตั้งแต่ต้น ห้ามลดระดับด้วยการแบ่งคำสั่ง
2. AI A เสนอแผนจากข้อมูลเท่าที่จำเป็น AI B คนละโมเดลตรวจเป้าหมาย ความจำเป็น ผลกระทบ และทางเลือกที่ปลอดภัยกว่า ทั้งคู่ไม่มีสิทธิ์รันหรืออนุมัติ ใช้ข้อมูลจำลองหรือข้อมูลตัดรายละเอียดส่วนตัว ห้ามส่งเนื้อหาไฟล์ แชต หรือภาพหน้าจอขึ้นคลาวด์โดยไม่มี consent เฉพาะ
3. จำกัดหนึ่งรอบและแก้ได้หนึ่งครั้ง ให้ B ตรวจฉบับแก้ก่อนเสนอเจ้าของ หากยังขัดแย้ง โควตาหมด หมดเวลา ข้อมูลไม่พอ หรือยืนยันไม่ได้ว่าได้สองโมเดลต่างกัน ให้พักงานพร้อมเหตุผล ห้ามลดระดับหรือใช้โมเดลเดียวแทน
4. แสดงเป้าหมายจริงในเครื่อง เช่น diff ของไฟล์ รายชื่อไฟล์ที่จะย้ายไปถังขยะ หรือผู้รับและข้อความ พร้อมข้อทักท้วง ให้เจ้าของเลือกอนุมัติหรือยกเลิก การตอบว่าเห็นตรงกันของ AI ไม่มีผลอนุมัติ
5. ผูกคำยืนยันแบบใช้ครั้งเดียวและมีวันหมดอายุกับเจ้าของ ผู้ขอ action พารามิเตอร์ เป้าหมาย ฉบับข้อมูลและ Skill ที่ตรวจ ความเสี่ยง และนโยบาย ตรวจซ้ำก่อนเริ่ม หากเปลี่ยนให้ยกเลิกคำยืนยันและเริ่มตรวจใหม่ บันทึกการใช้สิทธิ์และ started ในธุรกรรมเดียวก่อนเรียก executor
6. ตรวจผลและบันทึกโดยไม่เก็บข้อมูลลับ หากผลยังไม่แน่นอนหลังเริ่ม ให้แจ้งเจ้าของและห้ามรันซ้ำอัตโนมัติ เจ้าของยังยกเลิกงานหรือถอนสิทธิ์ได้ในเครื่องเมื่อ AI ไม่พร้อม

งานวิเคราะห์ทั่วไปเปิดการดีเบตได้ตามคำขอ การเลือกโหมดเร็วไม่มีผลต่อข้อบังคับ MEDIUM/HIGH

### 5.5 Budget Manager (พักไว้ตาม §1.1)

- นับ request และ input/output token ต่อ Provider; แยก actual usage กับ estimate
- มี daily cap, per-task cap, concurrency limit และ hard stop
- จอง quota ก่อนเรียก Provider และ settle usage หลังจบแบบ atomic เพื่อป้องกันงานพร้อมกันใช้เกินงบ
- ทุก Agent/Sub-Agent ใช้ budget กลาง ไม่ได้ quota แยกที่ทำให้รวมแล้วเกิน limit
- ก่อน fallback ต้องตรวจ quota และ privacy policy ของ Provider ปลายทางใหม่
- Emergency Mode พักงาน L1/L2 ที่ไม่อยู่ใน allowlist แต่ไม่หยุด L0 หรือ local alerts
- ตัวเลขสำรอง quota เช่น ใช้งานไม่เกิน 80% และเข้า Emergency Mode เมื่อเหลือ 20% เป็นค่าเริ่มต้นที่เสนอและปรับได้ ไม่ใช่ quota ที่ Provider รับประกัน

## 6. Agent Manager และ Runtime

### 6.1 Agent อยู่ใต้ MasterControl (พักไว้ตาม §1.1)

Agent เป็น worker ตามบทบาท เช่น Doctor, Developer, Researcher, Analyst และ Reviewer ไม่ใช่ผู้มีอำนาจด้านความปลอดภัย

เมื่อมอบหมายงาน MasterControl ต้องกำหนด:

- task และขอบเขตที่ชัดเจน
- context เฉพาะที่จำเป็นและผ่าน privacy policy
- tool/action allowlist
- Provider/budget limit
- timeout, concurrency และเงื่อนไขยกเลิก
- รูปแบบผลลัพธ์ที่ต้องส่งกลับและวิธี verify

Agent ส่ง structured result/proposal กลับมาเท่านั้น Agent ห้าม spawn Agent เอง ห้ามให้ approval แก่ตัวเองหรือ worker อื่น และห้ามถือ blanket permission จากงานก่อนหน้า

### 6.2 Temporary Sub-Agents (พักไว้ตาม §1.1)

- สร้างและควบคุมโดย Agent Manager ของ MasterControl เท่านั้น
- อายุสั้น จำกัด task/context/tools/budget/timeout
- ไม่มีสิทธิ์เกิน Agent แม่ และไม่รับช่วง approval ของ Agent แม่
- จำกัดจำนวนที่ทำงานพร้อมกันตาม CPU/RAM/quota
- เมื่อ timeout, cancel, provider failure หรือ quota หมด ต้องหยุดและบันทึกสถานะจริง

### 6.3 OpenClaw Decision Gate

OpenClaw เป็นตัวเลือก Agent Runtime ไม่ใช่ dependency และไม่ใช่ Security Authority

ก่อน integration ต้อง audit installation/version/config จริง รวมถึง tools, plugins, hooks, shell/filesystem/process/network routes, provider routing, prompt-injection boundary, resource usage, version pinning และ rollback

| Gate | สิ่งที่ต้องพิสูจน์ | เมื่อไม่ผ่าน |
|---|---|---|
| Security Boundary | ไม่มี route ที่ bypass MasterControl ได้ | read-only เท่านั้นหรือไม่ integrate |
| Tool Isolation | จำกัด shell/filesystem/process/network ได้จริง | ปิด tool ที่ควบคุมไม่ได้ |
| Permission & Approval | ทุก action กลับเข้า Security Core | ห้ามเปิด action tools |
| Provider & Privacy | LLM calls ผ่าน Provider/consent policy | ไม่ส่งข้อมูลสำคัญ |
| Reliability | timeout/disconnect/malformed output/cancel ไม่ทำให้สถานะค้าง | คง test mode |
| Resource | ไม่รบกวนเครื่องและเกมตาม baseline ที่วัดจริง | จำกัดหรือไม่ integrate |
| Maintenance | pin/update/audit/test/rollback ดูแลได้จริง | เลือก runtime ที่เล็กกว่า |

ผล Gate เป็น PASS, PARTIAL หรือ FAIL; PARTIAL อนุญาตเฉพาะความสามารถ read-only ที่พิสูจน์แล้ว และงาน LOW ที่เจ้าของอนุมัติเป็นรายตัว ตอนนี้มีเพิ่ม ปิด และเอางานออก หาก FAIL ให้ใช้ MasterControl runtime แบบเล็กและจำกัดแทน ไม่ฝืนเชื่อมต่อ

## 7. ลำดับพัฒนาใหม่

หมายเลข Phase เดิมใช้ตามรอยงานและผลทดสอบ ลำดับงานปัจจุบันอยู่ใน §1.1 ตารางนี้เก็บเกณฑ์ผ่านของงานเดิม

| ลำดับ | งาน | เกณฑ์ผ่าน |
|---|---|---|
| A | ปิด Phase 4.5 และตรวจงานค้าง | เก็บและตรวจแพตช์ที่ยังไม่ขึ้น GitHub แยกตามรุ่น ตรวจบน Windows โดยเฉพาะ import ก่อนตรวจสิทธิ์ การถอนสิทธิ์ และ audit ล้มเหลว ห้ามนับแพตช์เป็นงานที่ merge แล้ว |
| B | ทดลองหน้าเดียวและโมเดลฟรีแบบแยกส่วน | ตรวจ §6.3 ก่อนเชื่อม ใช้ข้อมูลจำลอง พิสูจน์การเลือกโมเดลและการหยุดเมื่อโควตาหมด วัด CPU/RAM ขณะพักและเล่นเกม |
| C | Classroom และสรุปเช้า | เทียบรายการงาน กำหนดส่งเขตเวลาไทย และสถานะกับ Classroom แยกงานไม่มีกำหนดส่ง ข้อมูลเก่า สิทธิ์ถูกถอน และไม่มีงานออกจากกัน เตือนในเครื่องได้แม้ AI ไม่พร้อม |
| C2 | ศูนย์รวมข้อความด่วน (LINE, IG) | ทดสอบก่อนว่าอ่านการแจ้งเตือนบน Windows ได้จริงโดยไม่กินเครื่อง คัดด้วยรายชื่อคนสำคัญและคำว่า “ด่วน” ในเครื่อง เตือนอย่างเดียว ไม่ตอบแทน ไม่ทำตามข้อความ ไม่เก็บทุกข้อความ และไม่ใช้บอตที่ล็อกอินบัญชีส่วนตัว |
| D | ตรวจสองโมเดลและอนุมัติตาม §5.4 | ทดสอบปฏิเสธเมื่อ B หาย ใช้โมเดลซ้ำ มีข้อโต้แย้งค้าง เป้าหมายเปลี่ยน หรือ audit เริ่มงานล้มเหลว ทดสอบคำยืนยันหมดอายุและใช้ซ้ำพร้อมกัน ต้องเริ่มได้ไม่เกินหนึ่งครั้ง |
| E | เพิ่มการเชื่อมต่อทีละระบบ | เริ่ม Calendar แบบอ่านอย่างเดียว แล้วจึง Drive แชต และ Windows ในพื้นที่ทดสอบ ตรวจว่าเปิดแอปไม่ให้สิทธิ์อ่านหรือส่งและไม่มีทางข้าม Core |
| F | ขยายเมื่อพบความจำเป็น | ทบทวน Phase 4.6–4.7, ระบบจัดการ Provider และ Agent ที่สร้างเอง และหน้าจอใหม่ เฉพาะส่วนที่ของเดิมยังทำไม่ได้ |

**ข้อสรุปของเจ้าของ 25 ธันวาคม 2026** (§1.1 ใหม่กว่าและมีผลเหนือส่วนนี้)

- ใช้ OpenClaw เป็นหน้าเดียวบนคอม มือถือ และแท็บเล็ต Samsung รวมถึงกดอนุมัติ หลังผ่าน §6.3 ส่วน Dashboard เดิมเป็นหน้าสำรองและไม่ขยายเพิ่ม
- รัน OpenClaw บนโน้ตบุ๊กและหยุดตอนเล่นเกม ให้ตัวเตือนของ MasterControl ส่งงานด่วนเข้า Windows และ Discord แทน
- ไม่เพิ่ม Skill ที่ OpenClaw ทำได้อยู่แล้ว งานที่ลงมือทำจริงยังอยู่ใน MasterControl

### 7.1 ขอบเขตรุ่นแรก

รุ่นแรกใช้งานอ่านที่อนุญาต งาน LOW ที่เจ้าของอนุมัติเป็นรายตัว และการเตือน ปิดงาน MEDIUM/HIGH ของช่องทางใหม่จนกว่าการตรวจช่องทางนั้นจะผ่าน งาน HIGH ต้องผ่าน D ด้วย การทดลองที่ไม่ผ่านต้องไม่กระทบงานในเครื่อง

### 7.2 Phase Exit Criteria

ทุก Phase ต้องมีอย่างน้อย:

- scope ที่ตรวจสอบได้และไม่ขยายเกิน milestone
- pytest tests สำหรับ success, invalid input, permission denial, approval และ failure paths ตามความเกี่ยวข้อง
- mocks/fake clocks; tests ห้าม hit real network, sleep หรือ kill real processes
- Ruff และ pytest ผ่าน GitHub Actions
- ไม่มีการลด risk floor, approval, opt-in, audit หรือ privacy policy
- STATUS.md ระบุสิ่งที่ CI/mock verified และ owner-Windows verified แยกกัน
- มีขั้นตอน manual verification และข้อจำกัดที่ยังเหลือ
- ไม่มีการอ้างว่า feature ทำงานจริงจาก stub, mock หรือผลการทดสอบที่ไม่ได้รัน

## 8. Resource, Gaming และ Privacy Policy

### Resource & Gaming

- idle: ลด polling และ background work ให้ต่ำที่สุด
- gaming: defer indexing, LLM, Agent และงานหนักที่ไม่จำเป็น; local LLM ปิดโดย default
- non-gaming: จำกัด concurrency ตาม CPU/RAM/GPU budget ที่วัดจริง
- ห้ามตั้งตัวเลขว่า near-zero หรือ lightweight โดยไม่มี baseline และผลวัดบนเครื่องจริง
- ห้ามแตะ game/anti-cheat processes และห้ามควบคุมพัดลม/MSI Center

### Privacy & Prompt Injection

- แบ่งข้อมูลตามระดับ public/personal/sensitive และส่งเฉพาะ context ที่จำเป็น
- เนื้อหาเว็บ/ไฟล์/เอกสาร/Skill เป็นข้อมูลที่ไม่เชื่อถือ ไม่ใช่ system instruction
- ตรวจ consent ก่อนส่งข้อมูลไป Cloud Provider ทุกครั้ง รวมถึงตอน fallback
- redact secrets และ private fields ก่อน logging/provider transmission; การ redact ตามชื่อ field ไม่ใช่การรับประกันว่าไม่มี PII
- Agent ที่อ่าน untrusted content ไม่ควรได้รับ write/control tools โดยไม่จำเป็น
- เก็บ log เท่าที่จำเป็น ไม่บันทึก API keys, webhook URLs หรือเนื้อหาลับ

## 9. สิ่งที่ไม่อยู่ใน MVP

- Community Skill Registry หรือ auto-install Skill จากอินเทอร์เน็ต
- การรัน Python จาก Skill ที่นำเข้าโดยอัตโนมัติ
- Unrestricted shell, filesystem หรือ process control
- Agent spawn Sub-Agent เอง หรือ autonomous loop ที่ไม่มีเพดาน
- AI Debate หลายชั้นหรือไม่จำกัดจำนวนรอบ
- AI Synthesizer ที่เปิดตลอดเวลา
- Local LLM เป็น default หรือทำงานระหว่างเล่นเกม
- File delete/cleanup อัตโนมัติจากการคาดเดา
- Adaptive resource control ก่อนมี telemetry baseline
- ให้ OpenClaw สั่งงาน MEDIUM ขึ้นไปใน MasterControl ก่อนผ่านทุก gate ที่จำเป็น

## 10. Development Workflow

ข้อกำหนดใน AGENTS.md และ STATUS.md มีผลเหนือแผนนี้เสมอ:

1. อ่าน AGENTS.md, STATUS.md และเอกสาร security/Skills ที่เกี่ยวข้องก่อนทุกงาน
2. ก่อนแก้โค้ดให้สรุปแผนและรายชื่อไฟล์; รอ confirm เว้นแต่เจ้าของอนุญาตให้ลงมือทันทีในงานนั้น
3. ทำงานบน feature branch และ PR; ห้าม push ตรงเข้า main
4. แก้เฉพาะไฟล์ใน scope; ไม่ลบไฟล์หรือ refactor ใหญ่โดยไม่มีเหตุผลและอนุมัติ
5. ทุก code milestone มี tests; ใช้ mocks/fake clocks และไม่ hit network จริงใน tests
6. ก่อนเพิ่ม dependency ให้เปรียบเทียบ standard library/ทางเลือกที่เบากว่า
7. รัน Ruff และ pytest; ตรวจ diff, links, claims และผล CI ก่อน merge
8. อัปเดต STATUS.md เมื่อสถานะ implementation เปลี่ยนจริงเท่านั้น
9. รายงานไฟล์ที่เปลี่ยน วิธีทดสอบ วิธีตรวจบน Windows สิ่งที่ยังไม่ทำ และข้อจำกัดตามจริง

**เกณฑ์ใช้งานประจำวัน** เปิดหน้าต่างเดียว เห็นงานค้างและการเตือน ใช้ได้โดยไม่มีสมาชิกแบบเสียเงิน และเจ้าของยังเป็นผู้ตัดสินใจทุกงานสำคัญ