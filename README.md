---
name: Internal Mail (mail-lab)
type: architecture
updated: 2026-10-18
---

# ระบบเมลภายในองค์กร (mail-lab)

## ระบบนี้ทำอะไร
เมลสำหรับ **ทีมคุยกันเองเท่านั้น** บนโดเมน `@team.zenvyshop.xyz` (เช่น `staff1@team.zenvyshop.xyz`)
- ส่ง/รับได้เฉพาะระหว่างกล่อง `@team` — ส่งออกนอก (Gmail/Hotmail) จะ bounce `external mail is disabled (internal-only mail system)` **ตั้งใจให้เป็นแบบนี้**
- **ไม่ใช่เมลร้าน**: เมลติดต่อลูกค้า = `support@zenvyshop.xyz` และเมลลืมรหัสผ่าน = `no-reply@` ใช้ Hostinger (ดู [[architecture/environment]])
- เหตุผล: ส่งออกจาก VPS นี้ Hotmail บล็อกไอพี (S3150), ยังไม่มี PTR → เสี่ยงเข้าสแปม

## องค์ประกอบ (docker compose ที่ `/home/xver/Project/mail-lab/` — ไม่อยู่ใน git)
| ชื่อ | หน้าที่ | พอร์ต (ผูก 127.0.0.1 เท่านั้น) |
|---|---|---|
| `mailserver_lab` | docker-mailserver (Postfix+Dovecot) | 25/465/587/993 |
| `roundcube_lab` | เว็บเมล Roundcube (login ด้วยชื่อสั้น เช่น `staff1`) | 8081 |
| `mailadmin_lab` | หน้าเว็บสร้าง/รีเซ็ตรหัส/ลบบัญชี (Flask+gunicorn) | 8082 |
| `cloudflared_mail` | Cloudflare Tunnel (`--network host`, `restart unless-stopped`) | — |

- ผู้ใช้เห็นแค่ `https://webmail.zenvyshop.xyz` และ `https://mailadmin.zenvyshop.xyz` (443) ผ่าน Cloudflare Access
- ตัวสแกนไวรัส/สแปมปิด (ประหยัดแรม) · fail2ban เปิด · ใบรับรอง self-signed (ใช้ภายใน Docker เท่านั้น)

## ตั้งค่าตั้งแต่ต้น (ทำซ้ำได้)
1. **เตรียมโฟลเดอร์** `mail-lab/` มี `compose.yaml` (3 service ข้างบน), `roundcube-config/custom.inc.php`, `admin/` (`app.py`, `Dockerfile`, `requirements.txt`: flask 3.0.3, passlib 1.7.4, gunicorn 22.0.0) และ `.gitignore` กันความลับ
2. **ใบรับรอง self-signed** (ไม่มีไฟล์ → container crash loop): สร้าง `data/config/ssl/mail.lab.zenvyshop.xyz-key.pem`, `-cert.pem`, `demoCA/cacert.pem` ด้วย openssl
3. **จำกัดภายใน** `data/config/postfix-main.cf`:
   `transport_maps = texthash:/tmp/docker-mailserver/internal-transport`
   และ `data/config/internal-transport`:
   ```
   team.zenvyshop.xyz   :
   *                    error:5.7.1 external mail is disabled (internal-only mail system)
   ```
4. **Roundcube** `custom.inc.php`: `username_domain=team.zenvyshop.xyz`, ปิด verify cert ภายใน, `login_rate_limit=3`, `session_lifetime=30`, `x_frame_options=deny`, `proxy_whitelist` ให้ชื่อ IP จริงผ่าน Cloudflare
5. **ความลับ**: `.admin.env` (ผู้ใช้ `admin` + รหัสสุ่ม + secret key) สิทธิ์ 600 — ห้ามลง git/แชท
6. **เปิดระบบ**: `cd mail-lab && sudo docker compose up -d --build`
7. **สร้างบัญชีแรก**: `sudo docker exec mailserver_lab setup email add user@team.zenvyshop.xyz <รหัส>` (หลังจากนั้นใช้หน้า mailadmin)
8. **Cloudflare Tunnel** (Zero Trust → Networks → Tunnels → สร้าง tunnel ใหม่ ได้ token):
   `sudo docker run -d --name cloudflared_mail --network host --restart unless-stopped cloudflare/cloudflared:latest tunnel --no-autoupdate run --token <TOKEN>`
   - ต้อง `--network host` เสมอ ไม่งั้น `localhost:8081` ชี้ผิดที่ → **502 Bad gateway**
   - Published application routes: `webmail.zenvyshop.xyz`→`http://localhost:8081`, `mailadmin.zenvyshop.xyz`→`http://localhost:8082`
   - ถ้า DNS ไม่ถูกสร้าง (NXDOMAIN): เพิ่ม CNAME ใน Cloudflare DNS ชี้ `<tunnel-id>.cfargotunnel.com` (Proxied)
9. **Cloudflare Access** (บังคับทั้งสอง hostname — ห้ามเปิดโดยไม่มี): Zero Trust → Access controls → Applications → Self-hosted, Policy Allow + Emails
   - ใช้ **อีเมลจริงภายนอก** (Gmail) เท่านั้น — **ห้ามใช้ @team** เพราะโค้ด OTP ส่งไปไม่ถึง (เมลภายในรับจากภายนอกไม่ได้)
   - webmail: เพิ่มอีเมลพนักงานทุกคนที่ต้องเข้า, Session 30 days · mailadmin: เฉพาะผู้ดูแล

## ใช้งานประจำวัน
- **สร้างบัญชีพนักงาน**: เปิด `mailadmin.zenvyshop.xyz` (ผ่าน Access → ล็อกอิน `admin`) → สร้าง (เว้นรหัสว่าง = สุ่มและแสดงครั้งเดียว) · ลืมรหัส → รีเซ็ตที่หน้าเดียวกัน หรือ `setup email update user@team.zenvyshop.xyz <รหัสใหม่>`
- พนักงานเข้า `webmail.zenvyshop.xyz` ล็อกอินด้วยชื่อสั้น (ไม่ต้องใส่โดเมน)
- ลบบัญชีไม่ลบไฟล์เมลเก่าในดิสก์

## ปัญหาที่เจอบ่อย
| อาการ | สาเหตุ | แก้ |
|---|---|---|
| Safari "หาเซิร์ฟเวอร์ไม่พบ" | ไม่มี DNS ของ hostname | เพิ่ม CNAME ตามข้อ 8 |
| 502 Bad gateway | cloudflared ไม่ใช่ `--network host` | สร้างใหม่ตามข้อ 8 |
| ล็อกอิน/สร้างบัญชีแล้ว **connection timeout ทุกคน** | fail2ban แบน IP Roundcube `172.18.0.3` หลังมีคนล็อกอินผิด (มักเพราะเบราว์เซอร์เติม `@lab...` เก่า) | ปลดแบนด้านล่าง; พิมพ์ชื่อสั้นเอง |
| โค้ด Access ไม่มา | ใส่อีเมล @team | ใช้อีเมลจริง และให้ Policy ตรงกัน |
| ส่งหา Gmail ได้ bounce | ตั้งใจ internal-only | ดูหัวข้อ "ถ้าจะส่งออกนอก" |

### ปลดแบน fail2ban
```bash
sudo docker exec mailserver_lab fail2ban-client status dovecot            # ดู Banned IP list
sudo docker exec mailserver_lab fail2ban-client set dovecot unbanip 172.18.0.3
sudo docker exec mailserver_lab grep auth_failed /var/log/mail/mail.log | tail   # ดูว่าใครพลาด
```
- 172.18.0.3 คือ Roundcube ไม่ใช่เครื่องผู้ใช้ — ปลดปลอดภัย · แบนหมดอายุเองราว 1 ชม.
- ปัญหาเชิงโครงสร้าง: fail2ban เห็นผู้ใช้ทุกคนเป็น IP เดียว ใครพลาดคนเดียว → ทุกคนโดน
- แนวทางแก้ถาวร (ยังไม่ทำ): (1) ส่ง IP จริงผู้ใช้จาก Roundcube ไป Dovecot, หรือ (2) ยกเว้น IP Roundcube ใน `ignoreip` (ลดการป้องกัน ต้องตัดสินใจเอง) — `data/config/fail2ban-jail.cf` ที่เคยเขียนไว้ **ไม่มีผล**

## ถ้าจะส่งออกนอก (ยังไม่เปิด)
1. relay ผ่าน SMTP Hostinger (แนะนำ: โดเมนหลักมี SPF/DKIM แล้ว) หรือ 2. ส่งตรงจาก VPS ต้องขอผู้ให้บริการตั้ง PTR และเสี่ยง Hotmail ปฏิเสธ

## ผลทดลองส่งออกภายนอก (2026-10-18)
- Gmail: SPF/DKIM/DMARC PASS เข้ากล่องหลัก · Hotmail: `550 5.7.1 block list (S3150)` ถูกบล็อกช่วงไอพี VPS
- เรคคอร์ด DNS ของ `lab.zenvyshop.xyz` ใน Cloudflare (A `mail.lab`, MX/SPF, DKIM, DMARC) ไม่จำเป็นกับระบบภายใน ลบได้

## ที่ยังต้องทำ / ข้อควรระวัง
- สำรองกล่องเมล `data/mail-data` (backup-db.sh ยังไม่รวม) และสำรองนอกเครื่อง
- ไฟร์วอลล์ VPS: ufw ปิด, MySQL 3307/Redis 6379/phpMyAdmin 8080 ฟัง 0.0.0.0
- ปิดทั้งชุด: `cd mail-lab && sudo docker compose down` (cloudflared_mail แยก: `sudo docker stop cloudflared_mail`)
