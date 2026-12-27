<!-- ขั้นตอนต่อ Discord กับ MasterControl และ OpenClaw สำหรับเจ้าของ -->
# ต่อ Discord

มีสองส่วนแยกกัน ทำส่วนไหนก่อนก็ได้

- **ส่วนที่ 1 การเตือน** MasterControl ส่งเข้า Discord เอง ใช้ได้แม้ OpenClaw ปิด
- **ส่วนที่ 2 แชตและปุ่มอนุมัติ** คุยกับบอต OpenClaw ในแชตส่วนตัวของ Discord

token และ webhook URL เหมือนรหัสผ่าน อย่าส่งในแชตหรือให้ใครดู

## ส่วนที่ 1 การเตือน

1. สร้างเซิร์ฟเวอร์ Discord ส่วนตัวที่มีคุณคนเดียว ถ้ายังไม่มี
2. ที่ห้องที่จะให้เตือน กด Edit Channel > Integrations > Webhooks > New Webhook > Copy Webhook URL
3. ในโฟลเดอร์โปรเจกต์ คัดลอก `.env.example` เป็น `.env` แล้ววาง URL หลัง `DISCORD_WEBHOOK_URL=`
4. ช่องสำรอง: ใส่ `TELEGRAM_BOT_TOKEN` และ `TELEGRAM_CHAT_ID` ด้วย
5. รัน `python -m core.notify` แล้วดูว่าข้อความถึงทั้งสองแอป
6. ปิดแล้วเปิดตัวเตือนใหม่ เพื่อให้อ่านค่าใน `.env`

## ส่วนที่ 2 แชตและปุ่มอนุมัติ

1. เปิด [Discord Developer Portal](https://discord.com/developers/applications) กด **New Application** แล้วตั้งชื่อ
2. หน้า **Bot** เปิด **Message Content Intent** แล้วกด **Reset Token** เพื่อคัดลอก token
3. หน้า **OAuth2** ในส่วน URL Generator เลือก `bot` และ `applications.commands` สิทธิ์ที่ต้องใช้คือ View Channels, Send Messages, Read Message History และ Embed Links เปิดลิงก์ที่ได้ แล้วเพิ่มบอตเข้าเซิร์ฟเวอร์ส่วนตัวของคุณ
4. ใน Discord เปิด User Settings > Developer > Developer Mode แล้วคลิกขวาที่รูปตัวเอง กด **Copy User ID**
5. คลิกขวาที่ไอคอนเซิร์ฟเวอร์ > Privacy Settings แล้วเปิด Direct Messages
6. ในโฟลเดอร์โปรเจกต์ รันคำสั่งนี้ แล้ววาง User ID กับ token ตามที่ถาม

```powershell
.\.venv\Scripts\python.exe scripts\connect_discord.py
```

สคริปต์ตรวจ token กับ Discord, สำรอง `openclaw.json`, ติดตั้งส่วนเสริม Discord ทางการรุ่นเดียวกับ OpenClaw, เก็บ token ใน `~/.openclaw/.env` แล้วรีสตาร์ต Gateway บอตจะตอบเฉพาะบัญชีของคุณในแชตส่วนตัว ส่วน Telegram ยังใช้ได้เหมือนเดิม

**ลองหลังติดตั้ง** ส่ง `/todo` แล้วสั่งงานที่ต้องมีปุ่มอนุมัติหนึ่งอย่าง กด Deny หนึ่งครั้งและ Allow หนึ่งครั้ง

**ย้อนกลับ** คัดลอกไฟล์ `openclaw.json.pre-discord-*` ทับ `openclaw.json` แล้วรัน `openclaw gateway restart`
