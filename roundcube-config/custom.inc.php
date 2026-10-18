<?php
// เมลภายในองค์กร: ต่อกับ mailserver_lab ภายใน docker network (ใบรับรอง self-signed จึงปิด verify_peer)
$ssl = ['ssl' => ['verify_peer' => false, 'verify_peer_name' => false, 'allow_self_signed' => true]];
$config['imap_conn_options'] = $ssl;
$config['smtp_conn_options'] = $ssl;
$config['product_name'] = 'ZenvyShop Mail';
$config['username_domain'] = 'team.zenvyshop.xyz';

// เปิด webmail สู่สาธารณะผ่าน Cloudflare Tunnel (ไม่มี Access) → เสริมกันเดารหัส
$config['proxy_whitelist'] = ['127.0.0.1', '172.18.0.1', '172.18.0.0/16']; // เชื่อ X-Forwarded-For จาก tunnel เพื่อนับไอพีผู้ใช้จริง
$config['login_rate_limit'] = 3;      // ลองรหัสได้ 3 ครั้ง/นาที ต่อไอพี
$config['session_lifetime'] = 30;     // นาที
$config['x_frame_options'] = 'deny';
$config['log_logins'] = true;
$config['login_autocomplete'] = 0;
$config['display_product_info'] = 0;
