
import os, json, time, random, string, asyncio
from datetime import datetime, timezone, timedelta
from aiohttp import web, ClientSession, FormData

MASTER_BOT_TOKEN = os.environ.get("BOT_TOKEN", "YOUR_MASTER_BOT_TOKEN").strip()
MASTER_ADMIN_ID = int(os.environ.get("ADMIN_ID", "8853022207"))
PING_URL = os.environ.get("PING_URL", os.environ.get("RENDER_EXTERNAL_URL", "")).strip()
DEFAULT_SUPPORT_USER = os.environ.get("SUPPORT_USER", "Amit_tricks").lstrip("@").strip()

BACKUP_CHAT_ID = MASTER_ADMIN_ID
IST = timezone(timedelta(hours=5, minutes=30))
DB_FILE = "factory_bots_db.json"
START_TIME = time.time()

# Standard Animated Telegram Custom Emoji IDs
CE = {
    "crown": '<tg-emoji emoji-id="5368324170671202286">👑</tg-emoji>',
    "fire": '<tg-emoji emoji-id="5424972470023104089">🔥</tg-emoji>',
    "gift": '<tg-emoji emoji-id="5463289097336405244">🎁</tg-emoji>',
    "money": '<tg-emoji emoji-id="5372981976804366741">💰</tg-emoji>',
    "check": '<tg-emoji emoji-id="5206607081334906820">✅</tg-emoji>',
    "warn": '<tg-emoji emoji-id="5447644880824181073">⚠️</tg-emoji>',
    "star": '<tg-emoji emoji-id="5438496463044752972">⭐</tg-emoji>',
    "bell": '<tg-emoji emoji-id="5458603043203327669">📢</tg-emoji>',
    "rocket": '<tg-emoji emoji-id="5445284980978621387">🚀</tg-emoji>',
    "gem": '<tg-emoji emoji-id="5471952986970267163">💎</tg-emoji>',
}

DEFAULT_BOT_CFG = {
    "banner_img": "https://images.unsplash.com/photo-1614680376593-902f74cf0d41?q=80&w=1200&auto=format&fit=crop",
    "banner_text": (
        f"{CE['gift']} <b>Yono777 Jurassic Voucher Coming</b> {CE['fire']}{CE['fire']}\n\n"
        f"{CE['star']} <b>Code Time - Now</b>\n\n"
        f"{CE['bell']} <b>Fasttt Join All Channel For Jurassic Voucher Code</b> 👇👇👇\n\n"
        f"{CE['warn']} <b>All Channel Joined Krke Continue Dabao Apko Main Menu Mil Jaega</b>"
    ),
    "note_text": f"{CE['gem']} <b>Join The Above Channel To Earn More Money</b>",
    "banner_on": True,
    "note_on": True,
    "maint_mode": False,
    "join_btn_text": "👥 Join",
    "cont_btn_text": "✅ Continue",
    "how_link": "https://t.me/+25wehwsKm4RlNTU1",
    "currency": "₹",
    "signup_bonus": 10.0,
    "daily_bonus": 15.0,
    "refer_bonus": 20.0,
    "min_withdraw": 100.0,
    "btn_cols": 2,
    "active_channels": [],
    "down_channels": []
}

def merge_cfg(old_cfg):
    cfg = json.loads(json.dumps(DEFAULT_BOT_CFG))
    if isinstance(old_cfg, dict):
        cfg.update(old_cfg)
    return cfg

def load_db():
    if os.path.exists(DB_FILE):
        try:
            with open(DB_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                data.setdefault("master_users", {})
                data["master_cfg"] = merge_cfg(data.get("master_cfg", {}))
                data.setdefault("master_stock", [])
                data.setdefault("keys", [])
                data.setdefault("builders", {})
                data.setdefault("clones", {})
                data.setdefault("support_user", DEFAULT_SUPPORT_USER)
                data.setdefault("last_backup_mid", None)
                for c in data["clones"].values():
                    c["config"] = merge_cfg(c.get("config", {}))
                return data
        except Exception:
            pass
    return {
        "master_users": {},
        "master_cfg": merge_cfg({}),
        "master_stock": [],
        "keys": [],
        "builders": {},
        "clones": {},
        "support_user": DEFAULT_SUPPORT_USER,
        "last_backup_mid": None
    }

DB = load_db()
RUNNING_TASKS = {}
HTTP_SESSION = None
SYNC_PENDING = False

def save_db():
    global SYNC_PENDING
    try:
        with open(DB_FILE, "w", encoding="utf-8") as f:
            json.dump(DB, f, indent=2, ensure_ascii=False)
        SYNC_PENDING = True
    except Exception as e:
        print("DBSaveErr:", e)

def format_uptime():
    sec = int(time.time() - START_TIME)
    hrs, rem = divmod(sec, 3600)
    mins, s = divmod(rem, 60)
    return f"{hrs}h {mins}m {s}s"

async def get_session():
    global HTTP_SESSION
    if HTTP_SESSION is None or HTTP_SESSION.closed:
        HTTP_SESSION = ClientSession()
    return HTTP_SESSION

async def tg_api(token, method, payload):
    url = f"https://api.telegram.org/bot{token}/{method}"
    try:
        cs = await get_session()
        async with cs.post(url, json=payload, timeout=30) as r:
            return await r.json()
    except Exception as e:
        return {"ok": False, "description": str(e)}

async def send_msg(token, cid, text, markup=None):
    p = {"chat_id": cid, "text": text, "parse_mode": "HTML", "disable_web_page_preview": True}
    if markup:
        p["reply_markup"] = markup
    return await tg_api(token, "sendMessage", p)

async def send_photo(token, cid, photo, caption, markup=None):
    p = {"chat_id": cid, "photo": photo, "caption": caption, "parse_mode": "HTML"}
    if markup:
        p["reply_markup"] = markup
    res = await tg_api(token, "sendPhoto", p)
    if not res.get("ok"):
        return await send_msg(token, cid, caption, markup)
    return res

async def delete_msg(token, cid, mid):
    if mid:
        await tg_api(token, "deleteMessage", {"chat_id": cid, "message_id": int(mid)})

# Converts Telegram message custom_emoji entities into <tg-emoji> HTML tags automatically!
def extract_html_with_custom_emojis(msg):
    text = msg.get("text", "")
    entities = msg.get("entities", [])
    if not text or not entities:
        return text
    # UTF-16 offset conversion
    utf16_bytes = text.encode("utf-16-le")
    ce_ents = [e for e in entities if e.get("type") == "custom_emoji" and e.get("custom_emoji_id")]
    if not ce_ents:
        return text
    ce_ents.sort(key=lambda x: x["offset"], reverse=True)
    for ent in ce_ents:
        start_b = ent["offset"] * 2
        end_b = (ent["offset"] + ent["length"]) * 2
        emoji_char = utf16_bytes[start_b:end_b].decode("utf-16-le", errors="ignore")
        tag = f'<tg-emoji emoji-id="{ent["custom_emoji_id"]}">{emoji_char}</tg-emoji>'.encode("utf-16-le")
        utf16_bytes = utf16_bytes[:start_b] + tag + utf16_bytes[end_b:]
    return utf16_bytes.decode("utf-16-le", errors="ignore")

def extract_forwarded_channel(msg):
    f_origin = msg.get("forward_origin")
    if f_origin and f_origin.get("type") == "channel":
        chat = f_origin.get("chat", {})
        return chat.get("id"), chat.get("title", "Channel"), chat.get("username", "")
    f_chat = msg.get("forward_from_chat")
    if f_chat and f_chat.get("type") == "channel":
        return f_chat.get("id"), f_chat.get("title", "Channel"), f_chat.get("username", "")
    return None, None, None

# ==============================================================================
# DIRECT DM BACKUP & RESTORE
# ==============================================================================
async def push_backup_to_dm():
    global SYNC_PENDING
    if not os.path.exists(DB_FILE):
        with open(DB_FILE, "w", encoding="utf-8") as f:
            json.dump(DB, f, indent=2, ensure_ascii=False)
    try:
        old_mid = DB.get("last_backup_mid")
        cs = await get_session()
        fd = FormData()
        fd.add_field("chat_id", str(BACKUP_CHAT_ID))
        fd.add_field(
            "caption",
            f"🗄 <b>BOT DATABASE BACKUP (PINNED)</b>\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"👥 <b>Master Users:</b> <code>{len(DB['master_users'])}</code>\n"
            f"🤖 <b>Client Bots:</b> <code>{len(DB['clones'])}</code>\n"
            f"⏰ <b>Time:</b> <code>{datetime.now(IST).strftime('%d-%m-%Y %I:%M %p')}</code>"
        )
        fd.add_field("parse_mode", "HTML")
        with open(DB_FILE, "rb") as fp:
            fd.add_field("document", fp, filename="factory_bots_db.json", content_type="application/json")
            async with cs.post(f"https://api.telegram.org/bot{MASTER_BOT_TOKEN}/sendDocument", data=fd, timeout=30) as r:
                res = await r.json()
        if res.get("ok"):
            new_mid = res["result"]["message_id"]
            DB["last_backup_mid"] = new_mid
            with open(DB_FILE, "w", encoding="utf-8") as f:
                json.dump(DB, f, indent=2, ensure_ascii=False)
            await tg_api(MASTER_BOT_TOKEN, "pinChatMessage", {
                "chat_id": BACKUP_CHAT_ID,
                "message_id": new_mid,
                "disable_notification": True
            })
            if old_mid and old_mid != new_mid:
                await delete_msg(MASTER_BOT_TOKEN, BACKUP_CHAT_ID, old_mid)
            SYNC_PENDING = False
            return True, "Backup DM me save aur pin ho gaya!"
        return False, res.get("description", "Upload failed")
    except Exception as e:
        return False, str(e)

async def restore_db_from_dm():
    global DB
    try:
        chat_res = await tg_api(MASTER_BOT_TOKEN, "getChat", {"chat_id": BACKUP_CHAT_ID})
        pin = chat_res.get("result", {}).get("pinned_message", {})
        doc = pin.get("document")
        if not doc:
            return False, "Bot ke DM me koi Pinned Backup file nahi mili!"
        file_res = await tg_api(MASTER_BOT_TOKEN, "getFile", {"file_id": doc["file_id"]})
        fpath = file_res.get("result", {}).get("file_path")
        if not fpath:
            return False, "File path fetch error"
        dl_url = f"https://api.telegram.org/file/bot{MASTER_BOT_TOKEN}/{fpath}"
        cs = await get_session()
        async with cs.get(dl_url, timeout=30) as r:
            raw = await r.text()
            data = json.loads(raw)
            data.setdefault("master_users", {})
            data["master_cfg"] = merge_cfg(data.get("master_cfg", {}))
            data.setdefault("master_stock", [])
            data.setdefault("keys", [])
            data.setdefault("builders", {})
            data.setdefault("clones", {})
            data.setdefault("support_user", DEFAULT_SUPPORT_USER)
            data["last_backup_mid"] = pin.get("message_id")
            for c in data["clones"].values():
                c["config"] = merge_cfg(c.get("config", {}))
            DB = data
            with open(DB_FILE, "w", encoding="utf-8") as f:
                json.dump(DB, f, indent=2, ensure_ascii=False)
            for cid_k, cdata in DB["clones"].items():
                if cdata.get("active", True):
                    start_clone_task(cid_k)
            return True, f"Restored! Users: {len(DB['master_users'])}, Clones: {len(DB['clones'])}"
    except Exception as e:
        return False, str(e)

async def cloud_backup_worker():
    global SYNC_PENDING
    while True:
        await asyncio.sleep(15)
        if not SYNC_PENDING:
            continue
        await push_backup_to_dm()

# ==============================================================================
# AUTO SELF-PING KEEP-ALIVE WORKER
# ==============================================================================
async def keep_alive_pinger():
    await asyncio.sleep(15)
    port = os.environ.get("PORT", "8080")
    local_url = f"http://127.0.0.1:{port}/ping"
    while True:
        try:
            cs = await get_session()
            async with cs.get(local_url, timeout=15) as r:
                await r.text()
            if PING_URL:
                target = PING_URL.rstrip("/") + "/ping"
                async with cs.get(target, timeout=20) as r2:
                    print(f"[PING] {target} -> {r2.status}")
        except Exception as e:
            print("[PING ERR]:", e)
        await asyncio.sleep(240)

# ==============================================================================
# PARALLEL CHANNEL CHECK & PREMIUM KEYBOARD BUILDERS
# ==============================================================================
async def _check_one_channel(token, uid, ch):
    res = await tg_api(token, "getChatMember", {"chat_id": int(ch["id"]), "user_id": int(uid)})
    st = res.get("result", {}).get("status", "left")
    return None if st in ("member", "administrator", "creator") else ch

async def get_unjoined_from(token, uid, ch_list):
    if not ch_list:
        return []
    results = await asyncio.gather(*[_check_one_channel(token, uid, ch) for ch in ch_list])
    return [ch for ch in results if ch is not None]

def main_menu_kb():
    return {
        "keyboard": [
            [{"text": "💰 Balance", "style": "success"}, {"text": "🌔 Refer Earn", "style": "primary"}],
            [{"text": "🎁 Daily Bonus", "style": "primary"}, {"text": "🎟 Claim Gift Code", "style": "success"}],
            [{"text": "💸 Withdraw", "style": "danger"}, {"text": "🏦 Payout Method", "style": "primary"}]
        ],
        "resize_keyboard": True
    }

def build_channel_grid(cfg, ch_list):
    cols = int(cfg.get("btn_cols", 2))
    if cols not in (1, 2, 3):
        cols = 2
    j_txt = cfg.get("join_btn_text", "👥 Join")
    c_txt = cfg.get("cont_btn_text", "✅ Continue")
    btns, row = [], []
    for ch in ch_list:
        row.append({"text": j_txt, "url": ch["link"], "style": "primary", "icon_custom_emoji_id": "5424972470023104089"})
        if len(row) == cols:
            btns.append(row)
            row = []
    if row:
        btns.append(row)
    btns.append([{"text": c_txt, "callback_data": "verify_joined", "style": "success", "icon_custom_emoji_id": "5206607081334906820"}])
    return {"inline_keyboard": btns}

def bot_use_guide_text(bot_uname):
    return (
        f"{CE['crown']} <b>BOT KAISE CHALAYE • @{bot_uname}</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        f"1️⃣ <b>Channels Kaise Lagayein?</b>\n"
        f"   • Pehle apne bot <b>@{bot_uname}</b> ko channel me <b>Admin</b> banayein.\n"
        f"   • Niche <b>🟢 Main Channels</b> ya <b>🔴 Backup Channels</b> dabayein aur channel ka koi bhi <b>post forward</b> kar dein.\n\n"
        f"2️⃣ <b>Photo, Premium Emoji Text &amp; Buttons:</b>\n"
        f"   • <b>🖼 Photo: ON/OFF</b> se banner photo chalu/band karein aur <b>🎨 Photo Badle</b> se naya poster lagayein.\n"
        f"   • <b>📝 Main Text Badle</b> me aap Telegram ke <b>Premium / Animated Emojis</b> bhi daal sakte hain—bot unhe apne aap save kar lega!\n\n"
        f"3️⃣ <b>Paisa, Bonus aur Gift Code:</b>\n"
        f"   • <b>💰 Bonus &amp; Refer Set</b> se Signup, Daily, Refer aur Min Withdraw set karein.\n"
        f"   • <b>🎟 Gift Code Dale</b> me codes dalein—users roz 1 code le sakenge.\n\n"
        f"4️⃣ <b>User View Kaise Dekhein?</b>\n"
        f"   • <b>👁 Preview Dekhe</b> ya <b>👤 User Mode Dekhe</b> dabayein (wapas settings ke liye <b>/admin</b> bhejein)."
    )

def admin_bottom_kb(cfg, is_master=False):
    act_cnt = len(cfg.get("active_channels", []))
    dwn_cnt = len(cfg.get("down_channels", []))
    cols = int(cfg.get("btn_cols", 2))
    img_st = "ON 🟢" if cfg.get("banner_on", True) else "OFF 🔴"
    note_st = "ON 🟢" if cfg.get("note_on", True) else "OFF 🔴"
    lock_st = "ON 🔴" if cfg.get("maint_mode", False) else "OFF 🟢"

    rows = [
        [
            {"text": f"🖼 Photo: {img_st}", "style": "success" if cfg.get("banner_on", True) else "danger"},
            {"text": f"💬 Niche Text: {note_st}", "style": "success" if cfg.get("note_on", True) else "danger"}
        ],
        [
            {"text": "🎨 Photo Badle", "style": "primary"},
            {"text": "👁 Preview Dekhe", "style": "success"}
        ],
        [
            {"text": "📝 Main Text Badle", "style": "primary"},
            {"text": "💬 Niche Wala Text", "style": "primary"}
        ],
        [
            {"text": "🔘 Join Button Name", "style": "primary"},
            {"text": "✅ Continue Name", "style": "success"}
        ],
        [
            {"text": f"🟢 Main Channels ({act_cnt})", "style": "success"},
            {"text": f"🔴 Backup Channels ({dwn_cnt})", "style": "danger"}
        ],
        [
            {"text": f"📐 1 Line Me: {cols} Button", "style": "primary"},
            {"text": f"🔒 Bot Lock: {lock_st}", "style": "danger" if cfg.get("maint_mode") else "success"}
        ],
        [
            {"text": "💰 Bonus & Refer Set", "style": "primary"},
            {"text": "🔗 How To Earn Link", "style": "primary"}
        ],
        [
            {"text": "📊 Total Users & Report", "style": "success"},
            {"text": "👤 User Ban / Balance", "style": "primary"}
        ],
        [
            {"text": "🎟 Gift Code Dale", "style": "success"},
            {"text": "📢 Sabko Msg Bheje", "style": "danger"}
        ],
        [
            {"text": "📖 Bot Kaise Chalaye", "style": "primary"},
            {"text": "👨‍💻 Admin Se Baat Kare", "style": "success"}
        ],
        [
            {"text": "👤 User Mode Dekhe", "style": "primary"}
        ]
    ]
    if is_master:
        rows.insert(0, [
            {"text": "🔑 Naya Client Code", "style": "success"},
            {"text": f"🤖 Sabhi Client Bots ({len(DB['clones'])})", "style": "primary"}
        ])
        rows.insert(1, [
            {"text": "☁️ Backup Save Kare", "style": "success"},
            {"text": "♻️ Backup Wapas Laye", "style": "primary"}
        ])
        rows.insert(2, [
            {"text": "👨‍💻 Support ID Badle", "style": "primary"}
        ])
    return {"keyboard": rows, "resize_keyboard": True}

def admin_summary_text(cfg, users_dict, stock_list, title_tag):
    act_cnt = len(cfg.get("active_channels", []))
    dwn_cnt = len(cfg.get("down_channels", []))
    cols = int(cfg.get("btn_cols", 2))
    img_st = "ON 🟢" if cfg.get("banner_on", True) else "OFF 🔴"
    note_st = "ON 🟢" if cfg.get("note_on", True) else "OFF 🔴"
    lock_st = "ON 🔴" if cfg.get("maint_mode", False) else "OFF 🟢"
    return (
        f"{CE['crown']} <b>{title_tag} • VIP SETTINGS</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"🖼 <b>Photo:</b> <code>{img_st}</code>  |  💬 <b>Niche Text:</b> <code>{note_st}</code>\n"
        f"📐 <b>1 Line Me:</b> <code>{cols} Button</code>  |  🔒 <b>Bot Lock:</b> <code>{lock_st}</code>\n"
        f"🟢 <b>Main Channels:</b> <code>{act_cnt}</code>  |  🔴 <b>Backup Channels:</b> <code>{dwn_cnt}</code>\n"
        f"👥 <b>Total Users:</b> <code>{len(users_dict)}</code>  |  🎟 <b>Gift Codes:</b> <code>{len(stock_list)}</code>\n"
        f"{CE['gift']} <b>Signup:</b> <code>{cfg['currency']}{cfg.get('signup_bonus', 10.0)}</code> | "
        f"{CE['star']} <b>Daily:</b> <code>{cfg['currency']}{cfg['daily_bonus']}</code> | "
        f"{CE['money']} <b>Refer:</b> <code>{cfg['currency']}{cfg['refer_bonus']}</code> | "
        f"💸 <b>Min WD:</b> <code>{cfg['currency']}{cfg['min_withdraw']}</code>\n\n"
        f"👇 <i>Niche keyboard se koi bhi option chunein:</i>"
    )

def channel_mgr_ui(cfg, mode):
    is_act = (mode == "active")
    key = "active_channels" if is_act else "down_channels"
    ch_list = cfg.get(key, [])
    title = f"{CE['fire']} MAIN CHANNELS (Pehle Ye Dikhenge)" if is_act else f"{CE['warn']} BACKUP CHANNELS (Baad Me Ye Dikhenge)"
    lines, rows = [], []
    for i, ch in enumerate(ch_list):
        lines.append(f"<b>{i+1}. {ch.get('name', 'Channel')}</b>\n   🆔 <code>{ch['id']}</code> | 🔗 {ch['link']}")
        mv = {"text": "⬇️ Backup Me Bheje", "callback_data": f"adm_mv_{mode}_{i}", "style": "primary"} if is_act else {"text": "⬆️ Main Me Bheje", "callback_data": f"adm_mv_{mode}_{i}", "style": "success"}
        dl = {"text": "🗑 Hataye", "callback_data": f"adm_del_{mode}_{i}", "style": "danger"}
        rows.append([mv, dl])
    rows.append([{"text": f"➕ NAYA {'MAIN' if is_act else 'BACKUP'} CHANNEL ADD KARE", "callback_data": f"adm_add_{mode}", "style": "success"}])
    body = "\n\n".join(lines) if lines else "<i>Abhi koi channel add nahi hai.</i>"
    return f"<b>{title}</b>\n━━━━━━━━━━━━━━━━━━━━━━━━━\n\n{body}", {"inline_keyboard": rows}

def user_mgr_bottom_kb():
    return {
        "keyboard": [
            [{"text": "🚫 User Block Kare", "style": "danger"}, {"text": "✅ User Unblock Kare", "style": "success"}],
            [{"text": "➕ Balance Jode", "style": "success"}, {"text": "➖ Balance Kate", "style": "danger"}],
            [{"text": "🔄 Sabka Balance Zero Kare", "style": "danger"}],
            [{"text": "⬅️ Wapas Settings Me Jaye", "style": "primary"}]
        ],
        "resize_keyboard": True
    }

def build_stats_report(cfg, users_dict, stock_list, title_tag):
    cur = cfg["currency"]
    total_u = len(users_dict)
    total_bal = sum(float(u.get("bal", 0)) for u in users_dict.values())
    banned_cnt = sum(1 for u in users_dict.values() if u.get("banned"))
    sorted_u = sorted(users_dict.items(), key=lambda x: int(x[1].get("refs", 0)), reverse=True)[:5]
    top_lines = []
    for idx, (uid_k, u_obj) in enumerate(sorted_u, 1):
        if int(u_obj.get("refs", 0)) > 0:
            top_lines.append(f"<b>{idx}.</b> {u_obj.get('name', 'User')} (<code>{uid_k}</code>) — <b>{u_obj['refs']} Refer</b>")
    top_str = "\n".join(top_lines) if top_lines else "<i>Abhi kisi ne refer nahi kiya hai.</i>"
    return (
        f"{CE['star']} <b>{title_tag} • BOT REPORT</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"👥 <b>Total Users:</b> <code>{total_u}</code> (🚫 Blocked: <code>{banned_cnt}</code>)\n"
        f"{CE['money']} <b>Users Ka Total Balance:</b> <code>{cur}{total_bal:.2f}</code>\n"
        f"{CE['gift']} <b>Bache Hue Gift Codes:</b> <code>{len(stock_list)}</code>\n\n"
        f"{CE['crown']} <b>TOP 5 REFER KARNE WALE USERS:</b>\n{top_str}"
    )

async def send_gate_card(token, cid, u, cfg, target_channels, part_tag=""):
    cap = f"{cfg['banner_text']}{part_tag}"
    kb = build_channel_grid(cfg, target_channels)
    if cfg.get("banner_on", True):
        r_p = await send_photo(token, cid, cfg["banner_img"], cap, kb)
    else:
        r_p = await send_msg(token, cid, cap, kb)

    if r_p.get("ok"):
        u["gate_photo_id"] = r_p["result"]["message_id"]

    if cfg.get("note_on", True) and cfg.get("note_text"):
        r_n = await send_msg(token, cid, cfg["note_text"])
        if r_n.get("ok"):
            u["gate_note_id"] = r_n["result"]["message_id"]

# ==============================================================================
# PART 1: CLIENT CLONE BOT ENGINE
# ==============================================================================
def get_c_user(clone_id, uid, name="User"):
    c = DB["clones"][clone_id]
    suid = str(uid)
    if suid not in c["users"]:
        c["users"][suid] = {
            "name": name, "bal": 0.0, "refs": 0, "ref_by": "", "ref_paid": False,
            "signup_paid": False, "last_bonus": "", "last_code": "",
            "payout_upi": "", "banned": False,
            "step": None, "pending_ch": None,
            "gate_photo_id": None, "gate_note_id": None
        }
        save_db()
    return c["users"][suid]

async def clone_open_menu(clone_id, cid, uid):
    c = DB["clones"][clone_id]
    token, cfg = c["token"], c["config"]
    u = get_c_user(clone_id, uid)
    cur = cfg["currency"]

    sb_amt = float(cfg.get("signup_bonus", 10.0))
    if not u.get("signup_paid") and sb_amt > 0:
        u["signup_paid"] = True
        u["bal"] += sb_amt
        save_db()
        await send_msg(token, cid, f"{CE['gift']} <b>Welcome Gift!</b> Aapko <b>{cur}{sb_amt:.2f}</b> Signup Bonus mila hai!")

    ref_b = float(cfg["refer_bonus"])
    ref_by = u.get("ref_by")
    if ref_by and not u.get("ref_paid") and ref_by in c["users"]:
        u["ref_paid"] = True
        c["users"][ref_by]["bal"] += ref_b
        c["users"][ref_by]["refs"] += 1
        save_db()
        asyncio.create_task(send_msg(token, int(ref_by), f"{CE['star']} <b>New Referral Joined!</b>\n+<b>{cur}{ref_b}</b> added to your balance!"))

    txt = f"{CE['rocket']} <b>Welcome To Refer Earn Bot!</b>\n\n<b>How to Earn ➔</b> <a href='{cfg['how_link']}'>[ CLICK HERE ]</a>"
    await send_msg(token, cid, txt, main_menu_kb())

async def clone_gate_or_menu(clone_id, cid, uid, name):
    c = DB["clones"][clone_id]
    token, cfg = c["token"], c["config"]
    u = get_c_user(clone_id, uid, name)

    asyncio.create_task(delete_msg(token, cid, u.get("gate_photo_id")))
    asyncio.create_task(delete_msg(token, cid, u.get("gate_note_id")))
    u["gate_photo_id"] = None
    u["gate_note_id"] = None

    unjoined_act = await get_unjoined_from(token, uid, cfg.get("active_channels", []))
    if unjoined_act:
        target, tag = unjoined_act, ""
    else:
        unjoined_dwn = await get_unjoined_from(token, uid, cfg.get("down_channels", []))
        if unjoined_dwn:
            target, tag = unjoined_dwn, f"\n\n{CE['fire']} <b>FINAL STEP • BACKUP CHANNELS:</b>"
        else:
            save_db()
            await clone_open_menu(clone_id, cid, uid)
            return

    await send_gate_card(token, cid, u, cfg, target, tag)
    save_db()

async def process_clone_update(clone_id, upd):
    if clone_id not in DB["clones"]:
        return
    c = DB["clones"][clone_id]
    token = c["token"]
    cfg = c["config"]
    admins = {int(c["admin_id"]), MASTER_ADMIN_ID}

    if "message" in upd:
        msg = upd["message"]
        cid = msg["chat"]["id"]
        uid = msg["from"]["id"]
        name = msg["from"].get("first_name", "User")
        u = get_c_user(clone_id, uid, name)
        step = u.get("step")

        if u.get("banned") and uid not in admins:
            await send_msg(token, cid, "🚫 <b>Aapko is bot se block kar diya gaya hai!</b>")
            return

        if cfg.get("maint_mode") and uid not in admins:
            await send_msg(token, cid, "🔒 <b>Bot abhi update/maintenance me hai!</b>\nThodi der baad dobara try karein.")
            return

        if uid in admins and step in ("adm_add_active", "adm_add_down"):
            f_id, f_title, f_uname = extract_forwarded_channel(msg)
            if f_id:
                mode = "active" if step == "adm_add_active" else "down"
                if f_uname:
                    key = "active_channels" if mode == "active" else "down_channels"
                    cfg.setdefault(key, []).append({"name": f_title, "id": int(f_id), "link": f"https://t.me/{f_uname}"})
                    u["step"] = None
                    save_db()
                    t, k = channel_mgr_ui(cfg, mode)
                    await send_msg(token, cid, f"{CE['check']} <b>Channel Apne Aap Add Ho Gaya!</b>\n📌 {f_title} (<code>{f_id}</code>)\n\n{t}", k)
                else:
                    u["pending_ch"] = {"mode": mode, "id": int(f_id), "name": f_title}
                    u["step"] = "adm_wait_ch_link"
                    save_db()
                    await send_msg(token, cid, f"{CE['check']} <b>Channel Mil Gaya:</b> {f_title}\n🆔 <b>ID:</b> <code>{f_id}</code>\n\n🔗 <b>Ab is channel ka Join Link bhejein:</b>")
                return

        if "photo" in msg and uid in admins and step == "adm_photo":
            cfg["banner_img"] = msg["photo"][-1]["file_id"]
            cfg["banner_on"] = True
            u["step"] = None
            save_db()
            await send_msg(token, cid, f"{CE['check']} <b>Nayi Photo Lag Gayi!</b>\n\n{admin_summary_text(cfg, c['users'], c['stock'], '@' + c.get('username', 'Bot'))}", admin_bottom_kb(cfg))
            return

        if "text" not in msg:
            return
        text = msg["text"].strip()
        rich_html = extract_html_with_custom_emojis(msg)

        if text == "/ping":
            t0 = time.time()
            m = await send_msg(token, cid, "🏓 <b>Pinging...</b>")
            ms = int((time.time() - t0) * 1000)
            if m.get("ok"):
                await tg_api(token, "editMessageText", {
                    "chat_id": cid, "message_id": m["result"]["message_id"],
                    "text": f"🏓 <b>PONG!</b>\n⚡ <b>Speed:</b> <code>{ms}ms</code>\n⏱ <b>Uptime:</b> <code>{format_uptime()}</code>",
                    "parse_mode": "HTML"
                })
            return

        if uid in admins:
            if text in ("/admin", "⬅️ Wapas Settings Me Jaye"):
                u["step"] = None
                save_db()
                await send_msg(token, cid, admin_summary_text(cfg, c["users"], c["stock"], f"@{c.get('username')}"), admin_bottom_kb(cfg))
                return

            if text in ("👤 User Mode Dekhe", "/user"):
                u["step"] = None
                save_db()
                await clone_gate_or_menu(clone_id, cid, uid, name)
                return

            if text.startswith("🖼 Photo:"):
                cfg["banner_on"] = not cfg.get("banner_on", True)
                save_db()
                await send_msg(token, cid, f"🖼 <b>Banner Photo ab {'ON 🟢' if cfg['banner_on'] else 'OFF 🔴'} hai!</b>", admin_bottom_kb(cfg))
                return

            if text.startswith("💬 Niche Text:"):
                cfg["note_on"] = not cfg.get("note_on", True)
                save_db()
                await send_msg(token, cid, f"💬 <b>Niche Wala Message ab {'ON 🟢' if cfg['note_on'] else 'OFF 🔴'} hai!</b>", admin_bottom_kb(cfg))
                return

            if text.startswith("🔒 Bot Lock:"):
                cfg["maint_mode"] = not cfg.get("maint_mode", False)
                save_db()
                await send_msg(token, cid, f"🔒 <b>Bot Lock ab {'ON 🔴 (Users ke liye band)' if cfg['maint_mode'] else 'OFF 🟢 (Users ke liye chalu)'} hai!</b>", admin_bottom_kb(cfg))
                return

            if text == "🎨 Photo Badle":
                u["step"] = "adm_photo"
                save_db()
                await send_msg(token, cid, "🎨 <b>NAYI BANNER PHOTO BHEJEIN:</b>\n<i>(Apni gallery se koi bhi photo bhejein)</i>")
                return

            if text == "👁 Preview Dekhe":
                sample_ch = cfg.get("active_channels") or cfg.get("down_channels") or [{"name": "Sample", "link": "https://t.me/telegram"}]
                await send_gate_card(token, cid, u, cfg, sample_ch, "\n\n👁 <i>(ADMIN PREVIEW)</i>")
                return

            if text == "📝 Main Text Badle":
                u["step"] = "adm_btext"
                save_db()
                await send_msg(token, cid, "📝 <b>NAYA MAIN MESSAGE LIKH KAR BHEJEIN:</b>\n<i>(Aap isme Telegram ke Premium/Animated Emojis bhi use kar sakte hain!)</i>")
                return

            if text == "💬 Niche Wala Text":
                u["step"] = "adm_ntext"
                save_db()
                await send_msg(token, cid, "💬 <b>NAYA NICHE WALA MESSAGE LIKH KAR BHEJEIN:</b>\n<i>(Premium/Animated Emojis bhi support hain)</i>")
                return

            if text == "🔘 Join Button Name":
                u["step"] = "adm_jbtn"
                save_db()
                await send_msg(token, cid, f"🔘 <b>JOIN BUTTON KA NAYA NAAM BHEJEIN:</b>\nAbhi hai: <code>{cfg.get('join_btn_text', '👥 Join')}</code>")
                return

            if text == "✅ Continue Name":
                u["step"] = "adm_cbtn"
                save_db()
                await send_msg(token, cid, f"✅ <b>CONTINUE BUTTON KA NAYA NAAM BHEJEIN:</b>\nAbhi hai: <code>{cfg.get('cont_btn_text', '✅ Continue')}</code>")
                return

            if text.startswith("🟢 Main Channels"):
                t, k = channel_mgr_ui(cfg, "active")
                await send_msg(token, cid, t, k)
                return

            if text.startswith("🔴 Backup Channels"):
                t, k = channel_mgr_ui(cfg, "down")
                await send_msg(token, cid, t, k)
                return

            if text.startswith("📐 1 Line Me:"):
                kb = {"keyboard": [[{"text": "1️⃣ 1 Button / Line"}, {"text": "2️⃣ 2 Buttons / Line"}, {"text": "3️⃣ 3 Buttons / Line"}], [{"text": "⬅️ Wapas Settings Me Jaye"}]], "resize_keyboard": True}
                await send_msg(token, cid, "📐 <b>1 LINE ME KITNE JOIN BUTTON RAKHNE HAIN?</b>", kb)
                return

            if text in ("1️⃣ 1 Button / Line", "2️⃣ 2 Buttons / Line", "3️⃣ 3 Buttons / Line"):
                cfg["btn_cols"] = int(text[0])
                save_db()
                await send_msg(token, cid, f"{CE['check']} <b>Set Ho Gaya: 1 Line Me {cfg['btn_cols']} Button!</b>", admin_bottom_kb(cfg))
                return

            if text == "💰 Bonus & Refer Set":
                u["step"] = "adm_rates"
                save_db()
                await send_msg(token, cid, "💰 <b>IS FORMAT ME 4 NUMBER BHEJEIN:</b>\n\n<code>SignupBonus | DailyBonus | ReferBonus | MinWithdraw</code>\nExample: <code>10 | 15 | 20 | 100</code>")
                return

            if text == "🔗 How To Earn Link":
                u["step"] = "adm_hlink"
                save_db()
                await send_msg(token, cid, f"🔗 <b>NAYA HOW TO EARN LINK BHEJEIN:</b>\nAbhi hai: <code>{cfg['how_link']}</code>")
                return

            if text == "📊 Total Users & Report":
                await send_msg(token, cid, build_stats_report(cfg, c["users"], c["stock"], f"@{c.get('username')}"), admin_bottom_kb(cfg))
                return

            if text == "👤 User Ban / Balance":
                await send_msg(token, cid, "👤 <b>USER BLOCK / BALANCE CONTROL</b>\nNiche se option chunein:", user_mgr_bottom_kb())
                return

            if text == "🚫 User Block Kare":
                u["step"] = "adm_uban"
                save_db()
                await send_msg(token, cid, "🆔 <b>JIS USER KO BLOCK KARNA HAI USKI ID BHEJEIN:</b>")
                return

            if text == "✅ User Unblock Kare":
                u["step"] = "adm_uunban"
                save_db()
                await send_msg(token, cid, "🆔 <b>JIS USER KO UNBLOCK KARNA HAI USKI ID BHEJEIN:</b>")
                return

            if text == "➕ Balance Jode":
                u["step"] = "adm_uaddbal"
                save_db()
                await send_msg(token, cid, "💰 <b>IS FORMAT ME BHEJEIN:</b>\n<code>UserID | Amount</code>")
                return

            if text == "➖ Balance Kate":
                u["step"] = "adm_ucutbal"
                save_db()
                await send_msg(token, cid, "💰 <b>IS FORMAT ME BHEJEIN:</b>\n<code>UserID | Amount</code>")
                return

            if text == "🔄 Sabka Balance Zero Kare":
                for uo in c["users"].values():
                    uo["bal"] = 0.0
                    uo["last_bonus"] = ""
                    uo["last_code"] = ""
                save_db()
                await send_msg(token, cid, "🔄 <b>Sabhi Users Ka Balance Zero Kar Diya Gaya Hai!</b>", admin_bottom_kb(cfg))
                return

            if text == "🎟 Gift Code Dale":
                u["step"] = "adm_stock"
                save_db()
                await send_msg(token, cid, "🎟 <b>GIFT CODES BHEJEIN (Space ya New Line me):</b>")
                return

            if text == "📢 Sabko Msg Bheje":
                u["step"] = "adm_bcast"
                save_db()
                await send_msg(token, cid, "📢 <b>JO MESSAGE SABHI USERS KO BHEJNA HAI WO LIKHEIN:</b>\n<i>(Premium Emojis bhi support hain)</i>")
                return

            if text == "📖 Bot Kaise Chalaye":
                await send_msg(token, cid, bot_use_guide_text(c.get("username", "Bot")), admin_bottom_kb(cfg))
                return

            if text == "👨‍💻 Admin Se Baat Kare":
                sup = DB.get("support_user", DEFAULT_SUPPORT_USER).lstrip("@")
                await send_msg(token, cid, f"👨‍💻 <b>ADMIN SUPPORT</b>\n\nKisi bhi help ke liye direct message karein: @{sup}", {"inline_keyboard": [[{"text": f"💬 MESSAGE @{sup}", "url": f"https://t.me/{sup}", "style": "success"}]]})
                return

            if step == "adm_uban":
                u["step"] = None
                if text in c["users"]:
                    c["users"][text]["banned"] = True
                    save_db()
                    await send_msg(token, cid, f"🚫 <b>User <code>{text}</code> Block Ho Gaya!</b>", admin_bottom_kb(cfg))
                else:
                    await send_msg(token, cid, "⚠️ Ye User ID bot me nahi mili!", admin_bottom_kb(cfg))
                return
            if step == "adm_uunban":
                u["step"] = None
                if text in c["users"]:
                    c["users"][text]["banned"] = False
                    save_db()
                    await send_msg(token, cid, f"{CE['check']} <b>User <code>{text}</code> Unblock Ho Gaya!</b>", admin_bottom_kb(cfg))
                else:
                    await send_msg(token, cid, "⚠️ Ye User ID bot me nahi mili!", admin_bottom_kb(cfg))
                return
            if step in ("adm_uaddbal", "adm_ucutbal"):
                is_add = (step == "adm_uaddbal")
                u["step"] = None
                parts = [x.strip() for x in text.split("|")]
                if len(parts) == 2 and parts[0] in c["users"]:
                    try:
                        amt = float(parts[1])
                        if is_add:
                            c["users"][parts[0]]["bal"] += amt
                        else:
                            c["users"][parts[0]]["bal"] = max(0.0, c["users"][parts[0]]["bal"] - amt)
                        save_db()
                        await send_msg(token, cid, f"{CE['check']} <b>Naya Balance:</b> <code>{cfg['currency']}{c['users'][parts[0]]['bal']:.2f}</code>", admin_bottom_kb(cfg))
                    except ValueError:
                        await send_msg(token, cid, "⚠️ Galat amount!", admin_bottom_kb(cfg))
                else:
                    await send_msg(token, cid, "⚠️ Sahi Format: <code>UserID | Amount</code>", admin_bottom_kb(cfg))
                return
            if step == "adm_jbtn":
                cfg["join_btn_text"] = text
                u["step"] = None
                save_db()
                await send_msg(token, cid, f"{CE['check']} <b>Join Button Name Badal Gaya:</b> <code>{text}</code>", admin_bottom_kb(cfg))
                return
            if step == "adm_cbtn":
                cfg["cont_btn_text"] = text
                u["step"] = None
                save_db()
                await send_msg(token, cid, f"{CE['check']} <b>Continue Button Name Badal Gaya:</b> <code>{text}</code>", admin_bottom_kb(cfg))
                return
            if step == "adm_wait_ch_link":
                pch = u.get("pending_ch")
                if pch and text.startswith("http"):
                    mode = pch["mode"]
                    key = "active_channels" if mode == "active" else "down_channels"
                    cfg.setdefault(key, []).append({"name": pch["name"], "id": pch["id"], "link": text})
                    u["pending_ch"] = None
                    u["step"] = None
                    save_db()
                    t, k = channel_mgr_ui(cfg, mode)
                    await send_msg(token, cid, f"{CE['check']} <b>Channel Add Ho Gaya!</b>\n\n{t}", k)
                else:
                    await send_msg(token, cid, "⚠️ <b>Sahi Join Link bhejein:</b>")
                return
            if step == "adm_btext":
                cfg["banner_text"] = rich_html
                u["step"] = None
                save_db()
                await send_msg(token, cid, f"{CE['check']} <b>Main Text (with Premium Emojis) Badal Gaya!</b>", admin_bottom_kb(cfg))
                return
            if step == "adm_ntext":
                cfg["note_text"] = rich_html
                u["step"] = None
                save_db()
                await send_msg(token, cid, f"{CE['check']} <b>Niche Wala Text Badal Gaya!</b>", admin_bottom_kb(cfg))
                return
            if step == "adm_hlink":
                cfg["how_link"] = text
                u["step"] = None
                save_db()
                await send_msg(token, cid, f"{CE['check']} <b>Link Badal Gaya!</b>", admin_bottom_kb(cfg))
                return
            if step == "adm_rates":
                u["step"] = None
                parts = [x.strip() for x in text.split("|")]
                if len(parts) == 4:
                    try:
                        cfg["signup_bonus"] = float(parts[0])
                        cfg["daily_bonus"] = float(parts[1])
                        cfg["refer_bonus"] = float(parts[2])
                        cfg["min_withdraw"] = float(parts[3])
                        save_db()
                    except ValueError:
                        pass
                await send_msg(token, cid, f"{CE['check']} <b>Bonus aur Refer Rates Set Ho Gaye!</b>", admin_bottom_kb(cfg))
                return
            if step in ("adm_add_active", "adm_add_down"):
                u["step"] = None
                mode = "active" if step == "adm_add_active" else "down"
                key = "active_channels" if mode == "active" else "down_channels"
                parts = [x.strip() for x in text.split("|")]
                if len(parts) >= 3:
                    try:
                        cfg.setdefault(key, []).append({"name": parts[0], "id": int(parts[1]), "link": parts[2]})
                        save_db()
                        t, k = channel_mgr_ui(cfg, mode)
                        await send_msg(token, cid, f"{CE['check']} <b>Channel Add Ho Gaya!</b>\n\n{t}", k)
                    except Exception as e:
                        await send_msg(token, cid, f"❌ <b>Error:</b> <code>{e}</code>")
                else:
                    await send_msg(token, cid, "⚠️ Channel ka koi <b>post forward</b> karein ya is format me bhejein:\n<code>Channel Name | -1001234567890 | https://t.me/+xxxx</code>")
                return
            if step == "adm_stock":
                u["step"] = None
                codes = [x.strip() for x in text.split() if x.strip()]
                c["stock"].extend(codes)
                save_db()
                await send_msg(token, cid, f"{CE['check']} <b>{len(codes)} Gift Codes Add Ho Gaye!</b>", admin_bottom_kb(cfg))
                return
            if step == "adm_bcast":
                u["step"] = None
                sent = 0
                for t_uid in list(c["users"].keys()):
                    r = await send_msg(token, int(t_uid), rich_html)
                    if r.get("ok"):
                        sent += 1
                    await asyncio.sleep(0.05)
                await send_msg(token, cid, f"📢 <b>Message {sent} Users Ko Bhej Diya Gaya!</b>", admin_bottom_kb(cfg))
                return

        if text.startswith("/start"):
            u["step"] = None
            parts = text.split(" ", 1)
            if len(parts) > 1 and parts[1].isdigit() and parts[1] != str(uid) and not u.get("ref_by"):
                if parts[1] in c["users"]:
                    u["ref_by"] = parts[1]
                    save_db()
            if uid == int(c["admin_id"]):
                await send_msg(token, cid, admin_summary_text(cfg, c["users"], c["stock"], f"@{c.get('username')}"), admin_bottom_kb(cfg))
                return
            await clone_gate_or_menu(clone_id, cid, uid, name)
            return

        act_unjoined, dwn_unjoined = await asyncio.gather(
            get_unjoined_from(token, uid, cfg.get("active_channels", [])),
            get_unjoined_from(token, uid, cfg.get("down_channels", []))
        )
        if act_unjoined or dwn_unjoined:
            await clone_gate_or_menu(clone_id, cid, uid, name)
            return

        cur = cfg["currency"]
        if step == "save_payout":
            u["payout_upi"] = text
            u["step"] = None
            save_db()
            await send_msg(token, cid, f"{CE['check']} <b>Payout Saved:</b> <code>{u['payout_upi']}</code>", main_menu_kb())
        elif step == "do_withdraw":
            u["step"] = None
            min_wd = float(cfg["min_withdraw"])
            try:
                amt = float(text)
            except ValueError:
                amt = -1
            if amt < min_wd or amt > u["bal"]:
                await send_msg(token, cid, f"{CE['warn']} <b>Invalid Amount!</b>", main_menu_kb())
            else:
                u["bal"] -= amt
                save_db()
                wd_kb = {"inline_keyboard": [[
                    {"text": "✅ APPROVE", "callback_data": f"wd_ok_{uid}_{amt}", "style": "success"},
                    {"text": "❌ REJECT & REFUND", "callback_data": f"wd_no_{uid}_{amt}", "style": "danger"}
                ]]}
                for adm in admins:
                    asyncio.create_task(send_msg(
                        token, adm,
                        f"{CE['money']} <b>WITHDRAWAL REQUEST (@{c.get('username')})</b>\n"
                        f"👤 {name} (<code>{uid}</code>)\n"
                        f"💰 <b>{cur}{amt:.2f}</b>\n"
                        f"🏦 <code>{u['payout_upi']}</code>",
                        wd_kb
                    ))
                await send_msg(token, cid, f"{CE['check']} <b>Withdrawal Request Submitted!</b>\nAmount: <code>{cur}{amt:.2f}</code>", main_menu_kb())
        elif text == "💰 Balance":
            upi = u.get("payout_upi") or "Not Set"
            await send_msg(token, cid, f"{CE['money']} <b>ACCOUNT SUMMARY</b>\n━━━━━━━━━━━━━━━━━━━━\n👤 <b>Name:</b> {name}\n💵 <b>Balance:</b> <code>{cur}{u['bal']:.2f}</code>\n👥 <b>Referrals:</b> <code>{u['refs']}</code>\n🏦 <b>Payout:</b> <code>{upi}</code>", main_menu_kb())
        elif text == "🌔 Refer Earn":
            link = f"https://t.me/{c.get('username', 'Bot')}?start={uid}"
            await send_msg(token, cid, f"{CE['star']} <b>REFER &amp; EARN</b>\n━━━━━━━━━━━━━━━━━━━━\n💸 Per Refer: <b>{cur}{cfg['refer_bonus']}</b>\n👥 Total: <b>{u['refs']}</b>\n\n🔗 <code>{link}</code>", main_menu_kb())
        elif text in ("🎁 Daily Bonus", "🎁 Bonus"):
            today = datetime.now(IST).strftime("%Y-%m-%d")
            if u.get("last_bonus") == today:
                await send_msg(token, cid, "⏳ <b>Daily Bonus Already Claimed!</b>", main_menu_kb())
            else:
                db_amt = float(cfg["daily_bonus"])
                u["last_bonus"] = today
                u["bal"] += db_amt
                save_db()
                await send_msg(token, cid, f"{CE['gift']} <b>BONUS CLAIMED!</b>\n✅ Added: <b>{cur}{db_amt}</b>\n💰 Balance: <code>{cur}{u['bal']:.2f}</code>", main_menu_kb())
        elif text == "🎟 Claim Gift Code":
            today = datetime.now(IST).strftime("%Y-%m-%d")
            if u.get("last_code") == today:
                await send_msg(token, cid, "⏳ <b>Aaj ka Gift Code already claim ho chuka hai!</b> Kal dobara try karein.", main_menu_kb())
            elif not c["stock"]:
                await send_msg(token, cid, "⚠️ <b>Abhi Gift Code Stock khatam hai!</b> Thodi der baad check karein.", main_menu_kb())
            else:
                code = c["stock"].pop(0)
                u["last_code"] = today
                save_db()
                await send_msg(token, cid, f"{CE['gift']} <b>YOUR DAILY GIFT CODE:</b>\n\n<code>{code}</code>\n\n<i>(Tap code to copy)</i>", main_menu_kb())
        elif text == "🏦 Payout Method":
            u["step"] = "save_payout"
            save_db()
            await send_msg(token, cid, f"🏦 <b>SEND UPI ID OR GAME UID:</b>\nCurrent: <code>{u.get('payout_upi') or 'None'}</code>")
        elif text == "💸 Withdraw":
            if not u.get("payout_upi"):
                await send_msg(token, cid, "⚠️ <b>Pehle 🏦 Payout Method set karein!</b>", main_menu_kb())
            elif u["bal"] < float(cfg["min_withdraw"]):
                await send_msg(token, cid, f"⚠️ <b>Minimum Withdrawal {cur}{cfg['min_withdraw']} hai!</b>", main_menu_kb())
            else:
                u["step"] = "do_withdraw"
                save_db()
                await send_msg(token, cid, f"💸 <b>ENTER AMOUNT</b> (Min {cur}{cfg['min_withdraw']}):")
        else:
            await clone_open_menu(clone_id, cid, uid)

    elif "callback_query" in upd:
        cb = upd["callback_query"]
        cid = cb["message"]["chat"]["id"]
        mid = cb["message"]["message_id"]
        uid = cb["from"]["id"]
        name = cb["from"].get("first_name", "User")
        data = cb["data"]
        asyncio.create_task(tg_api(token, "answerCallbackQuery", {"callback_query_id": cb["id"]}))

        if data == "verify_joined":
            await clone_gate_or_menu(clone_id, cid, uid, name)
            return
        if uid not in admins:
            return
        u = get_c_user(clone_id, uid, name)

        if data.startswith("wd_ok_") or data.startswith("wd_no_"):
            parts = data.split("_")
            t_uid, amt = parts[2], float(parts[3])
            cur = cfg["currency"]
            if data.startswith("wd_ok_"):
                await tg_api(token, "editMessageText", {"chat_id": cid, "message_id": mid, "text": f"{CE['check']} <b>WITHDRAWAL APPROVED</b>\n👤 User: <code>{t_uid}</code> | Amount: <b>{cur}{amt:.2f}</b>", "parse_mode": "HTML"})
                asyncio.create_task(send_msg(token, int(t_uid), f"{CE['check']} <b>Your Withdrawal of {cur}{amt:.2f} has been Approved & Sent!</b>"))
            else:
                if t_uid in c["users"]:
                    c["users"][t_uid]["bal"] += amt
                    save_db()
                await tg_api(token, "editMessageText", {"chat_id": cid, "message_id": mid, "text": f"❌ <b>WITHDRAWAL REJECTED & REFUNDED</b>\n👤 User: <code>{t_uid}</code> | Amount: <b>{cur}{amt:.2f}</b>", "parse_mode": "HTML"})
                asyncio.create_task(send_msg(token, int(t_uid), f"❌ <b>Your Withdrawal of {cur}{amt:.2f} was Rejected.</b>\n💰 Amount refunded to your balance!"))
            return

        if data == "adm_add_active":
            u["step"] = "adm_add_active"
            save_db()
            await tg_api(token, "editMessageText", {"chat_id": cid, "message_id": mid, "text": "🟢 <b>NAYA MAIN CHANNEL ADD KARE</b>\n\n1️⃣ Apne channel se koi bhi ek <b>post yahan forward</b> kar dein (Bot ID aur Name apne aap utha lega)!\n\n<i>(Ya manual format: <code>Name | -100xxxx | https://t.me/+xxxx</code>)</i>", "parse_mode": "HTML"})
        elif data == "adm_add_down":
            u["step"] = "adm_add_down"
            save_db()
            await tg_api(token, "editMessageText", {"chat_id": cid, "message_id": mid, "text": "🔴 <b>NAYA BACKUP CHANNEL ADD KARE</b>\n\n1️⃣ Apne channel se koi bhi ek <b>post yahan forward</b> kar dein (Bot ID aur Name apne aap utha lega)!\n\n<i>(Ya manual format: <code>Name | -100xxxx | https://t.me/+xxxx</code>)</i>", "parse_mode": "HTML"})
        elif data.startswith("adm_mv_"):
            _, _, mode, idx_s = data.split("_")
            idx = int(idx_s)
            sk = "active_channels" if mode == "active" else "down_channels"
            dk = "down_channels" if mode == "active" else "active_channels"
            if idx < len(cfg.get(sk, [])):
                cfg.setdefault(dk, []).append(cfg[sk].pop(idx))
                save_db()
            t, k = channel_mgr_ui(cfg, mode)
            await tg_api(token, "editMessageText", {"chat_id": cid, "message_id": mid, "text": t, "parse_mode": "HTML", "reply_markup": k})
        elif data.startswith("adm_del_"):
            _, _, mode, idx_s = data.split("_")
            idx = int(idx_s)
            k_name = "active_channels" if mode == "active" else "down_channels"
            if idx < len(cfg.get(k_name, [])):
                cfg[k_name].pop(idx)
                save_db()
            t, k = channel_mgr_ui(cfg, mode)
            await tg_api(token, "editMessageText", {"chat_id": cid, "message_id": mid, "text": t, "parse_mode": "HTML", "reply_markup": k})

async def run_clone_worker(clone_id):
    offset = 0
    while clone_id in DB["clones"] and DB["clones"][clone_id].get("active", True):
        token = DB["clones"][clone_id]["token"]
        try:
            res = await tg_api(token, "getUpdates", {"offset": offset, "timeout": 25})
            if not res.get("ok"):
                await asyncio.sleep(5)
                continue
            for upd in res.get("result", []):
                offset = upd["update_id"] + 1
                asyncio.create_task(process_clone_update(clone_id, upd))
        except asyncio.CancelledError:
            break
        except Exception as e:
            print(f"CloneErr({clone_id}):", e)
            await asyncio.sleep(3)

def start_clone_task(clone_id):
    if clone_id in RUNNING_TASKS and not RUNNING_TASKS[clone_id].done():
        return
    RUNNING_TASKS[clone_id] = asyncio.create_task(run_clone_worker(clone_id))

def stop_clone_task(clone_id):
    task = RUNNING_TASKS.pop(clone_id, None)
    if task and not task.done():
        task.cancel()

# ==============================================================================
# PART 2: MASTER BOT
# ==============================================================================
def get_m_user(uid, name="User"):
    suid = str(uid)
    if suid not in DB["master_users"]:
        DB["master_users"][suid] = {
            "name": name, "bal": 0.0, "refs": 0, "ref_by": "", "ref_paid": False,
            "signup_paid": False, "last_bonus": "", "last_code": "",
            "payout_upi": "", "banned": False,
            "step": None, "pending_ch": None,
            "gate_photo_id": None, "gate_note_id": None
        }
        save_db()
    return DB["master_users"][suid]

def get_builder(uid, name="User"):
    suid = str(uid)
    if suid not in DB["builders"]:
        DB["builders"][suid] = {
            "name": name, "unlocked": False,
            "pending_token": "", "pending_username": "", "pending_admin_id": "",
            "step": None
        }
        save_db()
    return DB["builders"][suid]

def builder_setup_ui(uid):
    b = get_builder(uid)
    tok = b.get("pending_token")
    adm = b.get("pending_admin_id")
    uname = b.get("pending_username")

    tok_status = f"✅ <code>@{uname}</code>" if tok else "❌ <i>Not Set</i>"
    adm_status = f"✅ <code>{adm}</code>" if adm else "❌ <i>Not Set</i>"

    txt = (
        f"{CE['crown']} <b>SECRET CODE VERIFIED • APNA BOT BANAYEIN</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"Apna bot live karne ke liye niche diye gaye <b>2 options</b> set karein:\n\n"
        f"1️⃣ <b>Bot Token:</b> {tok_status}\n"
        f"2️⃣ <b>Admin ID:</b> {adm_status}"
    )
    rows = [
        [
            {"text": "🤖 ADD BOT TOKEN", "callback_data": "bld_set_token", "style": "primary"},
            {"text": "🆔 SET ADMIN ID", "callback_data": "bld_set_admin", "style": "primary"}
        ]
    ]
    if tok and adm:
        rows.append([{"text": "🚀 BOT START KARE", "callback_data": "bld_launch", "style": "success"}])
    return txt, {"inline_keyboard": rows}

def master_clones_ui():
    lines, rows = [], []
    for k_id, co in DB["clones"].items():
        is_on = co.get("active", True)
        st_icon = "🟢" if is_on else "⏸"
        lines.append(f"{st_icon} <b>@{co.get('username')}</b> | Users: <code>{len(co['users'])}</code> | Admin: <code>{co['admin_id']}</code>")
        tog_btn = {"text": f"{'⏸ Band Kare' if is_on else '▶️ Chalu Kare'} @{co.get('username')}", "callback_data": f"mstr_ctog_{k_id}", "style": "primary" if is_on else "success"}
        del_btn = {"text": "🗑 Delete", "callback_data": f"mstr_cdel_{k_id}", "style": "danger"}
        rows.append([tog_btn, del_btn])
    rows.append([{"text": "📢 SABHI CLIENT BOTS ME MSG BHEJE", "callback_data": "mstr_gbcast", "style": "danger"}])
    body = "\n\n".join(lines) if lines else "<i>Abhi koi client bot active nahi hai.</i>"
    return f"<b>{CE['crown']} SABHI CLIENT BOTS ({len(DB['clones'])})</b>\n━━━━━━━━━━━━━━━━━━━━━━━━━\n\n{body}", {"inline_keyboard": rows}

async def master_open_menu(cid, uid):
    cfg = DB["master_cfg"]
    u = get_m_user(uid)
    cur = cfg["currency"]

    sb_amt = float(cfg.get("signup_bonus", 10.0))
    if not u.get("signup_paid") and sb_amt > 0:
        u["signup_paid"] = True
        u["bal"] += sb_amt
        save_db()
        await send_msg(MASTER_BOT_TOKEN, cid, f"{CE['gift']} <b>Welcome Gift!</b> Aapko <b>{cur}{sb_amt:.2f}</b> Signup Bonus mila hai!")

    ref_b = float(cfg["refer_bonus"])
    ref_by = u.get("ref_by")
    if ref_by and not u.get("ref_paid") and ref_by in DB["master_users"]:
        u["ref_paid"] = True
        DB["master_users"][ref_by]["bal"] += ref_b
        DB["master_users"][ref_by]["refs"] += 1
        save_db()
        asyncio.create_task(send_msg(MASTER_BOT_TOKEN, int(ref_by), f"{CE['star']} <b>New Referral Joined!</b>\n+<b>{cur}{ref_b}</b> added!"))

    txt = f"{CE['rocket']} <b>Welcome To Refer Earn Bot!</b>\n\n<b>How to Earn ➔</b> <a href='{cfg['how_link']}'>[ CLICK HERE ]</a>"
    await send_msg(MASTER_BOT_TOKEN, cid, txt, main_menu_kb())

async def master_gate_or_menu(cid, uid, name):
    cfg = DB["master_cfg"]
    u = get_m_user(uid, name)

    asyncio.create_task(delete_msg(MASTER_BOT_TOKEN, cid, u.get("gate_photo_id")))
    asyncio.create_task(delete_msg(MASTER_BOT_TOKEN, cid, u.get("gate_note_id")))
    u["gate_photo_id"] = None
    u["gate_note_id"] = None

    unjoined_act = await get_unjoined_from(MASTER_BOT_TOKEN, uid, cfg.get("active_channels", []))
    if unjoined_act:
        target, tag = unjoined_act, ""
    else:
        unjoined_dwn = await get_unjoined_from(MASTER_BOT_TOKEN, uid, cfg.get("down_channels", []))
        if unjoined_dwn:
            target, tag = unjoined_dwn, f"\n\n{CE['fire']} <b>FINAL STEP • BACKUP CHANNELS:</b>"
        else:
            save_db()
            await master_open_menu(cid, uid)
            return

    await send_gate_card(MASTER_BOT_TOKEN, cid, u, cfg, target, tag)
    save_db()

def generate_secret_key():
    rand_part = "".join(random.choices(string.ascii_uppercase + string.digits, k=6))
    code = f"KING-{rand_part}"
    DB["keys"].append(code)
    save_db()
    return code

async def process_master_update(upd, master_uname):
    if "message" in upd:
        msg = upd["message"]
        cid = msg["chat"]["id"]
        uid = msg["from"]["id"]
        name = msg["from"].get("first_name", "User")
        u = get_m_user(uid, name)
        b = get_builder(uid, name)
        cfg = DB["master_cfg"]
        step = u.get("step")

        if u.get("banned") and uid != MASTER_ADMIN_ID:
            await send_msg(MASTER_BOT_TOKEN, cid, "🚫 <b>Aapko is bot se block kar diya gaya hai!</b>")
            return

        if cfg.get("maint_mode") and uid != MASTER_ADMIN_ID:
            await send_msg(MASTER_BOT_TOKEN, cid, "🔒 <b>Bot abhi update/maintenance me hai!</b>\nThodi der baad dobara try karein.")
            return

        if uid == MASTER_ADMIN_ID and step in ("adm_add_active", "adm_add_down"):
            f_id, f_title, f_uname = extract_forwarded_channel(msg)
            if f_id:
                mode = "active" if step == "adm_add_active" else "down"
                if f_uname:
                    key = "active_channels" if mode == "active" else "down_channels"
                    cfg.setdefault(key, []).append({"name": f_title, "id": int(f_id), "link": f"https://t.me/{f_uname}"})
                    u["step"] = None
                    save_db()
                    t, k = channel_mgr_ui(cfg, mode)
                    await send_msg(MASTER_BOT_TOKEN, cid, f"{CE['check']} <b>Channel Apne Aap Add Ho Gaya!</b>\n📌 {f_title} (<code>{f_id}</code>)\n\n{t}", k)
                else:
                    u["pending_ch"] = {"mode": mode, "id": int(f_id), "name": f_title}
                    u["step"] = "adm_wait_ch_link"
                    save_db()
                    await send_msg(MASTER_BOT_TOKEN, cid, f"{CE['check']} <b>Channel Mil Gaya:</b> {f_title}\n🆔 <b>ID:</b> <code>{f_id}</code>\n\n🔗 <b>Ab is channel ka Join Link bhejein:</b>")
                return

        if "photo" in msg and uid == MASTER_ADMIN_ID and step == "adm_photo":
            cfg["banner_img"] = msg["photo"][-1]["file_id"]
            cfg["banner_on"] = True
            u["step"] = None
            save_db()
            await send_msg(MASTER_BOT_TOKEN, cid, f"{CE['check']} <b>Nayi Photo Lag Gayi!</b>\n\n{admin_summary_text(cfg, DB['master_users'], DB['master_stock'], 'MASTER BOT')}", admin_bottom_kb(cfg, is_master=True))
            return

        if "text" not in msg:
            return
        text = msg["text"].strip()
        rich_html = extract_html_with_custom_emojis(msg)

        if text == "/ping":
            t0 = time.time()
            m = await send_msg(MASTER_BOT_TOKEN, cid, "🏓 <b>Pinging Server...</b>")
            ms = int((time.time() - t0) * 1000)
            if m.get("ok"):
                await tg_api(MASTER_BOT_TOKEN, "editMessageText", {
                    "chat_id": cid, "message_id": m["result"]["message_id"],
                    "text": f"🏓 <b>PONG! • FACTORY ONLINE</b>\n⚡ <b>Ping:</b> <code>{ms}ms</code>\n⏱ <b>Uptime:</b> <code>{format_uptime()}</code>\n🤖 <b>Active Clones:</b> <code>{len(RUNNING_TASKS)}</code>",
                    "parse_mode": "HTML"
                })
            return

        if text in DB["keys"]:
            DB["keys"].remove(text)
            b["unlocked"] = True
            b["step"] = None
            save_db()
            t, k = builder_setup_ui(uid)
            await send_msg(MASTER_BOT_TOKEN, cid, t, k)
            return

        if b.get("unlocked"):
            if b.get("step") == "bld_token":
                b["step"] = None
                check = await tg_api(text, "getMe", {})
                if not check.get("ok"):
                    save_db()
                    await send_msg(MASTER_BOT_TOKEN, cid, "❌ <b>Invalid Bot Token!</b> @BotFather se sahi token bhejein:")
                    return
                b["pending_token"] = text
                b["pending_username"] = check["result"].get("username", "Bot")
                save_db()
                t, k = builder_setup_ui(uid)
                await send_msg(MASTER_BOT_TOKEN, cid, f"{CE['check']} <b>Bot Verified: @{b['pending_username']}</b>\n\n{t}", k)
                return

            if b.get("step") == "bld_admin":
                b["step"] = None
                if not text.isdigit():
                    save_db()
                    await send_msg(MASTER_BOT_TOKEN, cid, "⚠️ <b>Sirf numeric Telegram ID bhejein</b> (e.g. <code>8853022207</code>):")
                    return
                b["pending_admin_id"] = text
                save_db()
                t, k = builder_setup_ui(uid)
                await send_msg(MASTER_BOT_TOKEN, cid, f"{CE['check']} <b>Admin ID Set: <code>{text}</code></b>\n\n{t}", k)
                return

        if uid == MASTER_ADMIN_ID:
            if text in ("/admin", "⬅️ Wapas Settings Me Jaye"):
                u["step"] = None
                save_db()
                await send_msg(MASTER_BOT_TOKEN, cid, admin_summary_text(cfg, DB["master_users"], DB["master_stock"], "MASTER BOT"), admin_bottom_kb(cfg, is_master=True))
                return

            if text in ("👤 User Mode Dekhe", "/user"):
                u["step"] = None
                save_db()
                await master_gate_or_menu(cid, uid, name)
                return

            if text in ("/backup", "☁️ Backup Save Kare"):
                ok, info = await push_backup_to_dm()
                await send_msg(MASTER_BOT_TOKEN, cid, f"{'✅' if ok else '❌'} <b>{info}</b>", admin_bottom_kb(cfg, is_master=True))
                return

            if text in ("/restore", "♻️ Backup Wapas Laye"):
                rep_doc = msg.get("reply_to_message", {}).get("document")
                if rep_doc:
                    f_res = await tg_api(MASTER_BOT_TOKEN, "getFile", {"file_id": rep_doc["file_id"]})
                    fpath = f_res.get("result", {}).get("file_path")
                    if fpath:
                        cs = await get_session()
                        async with cs.get(f"https://api.telegram.org/file/bot{MASTER_BOT_TOKEN}/{fpath}") as r:
                            DB.update(json.loads(await r.text()))
                        save_db()
                        for cid_k, cdata in DB["clones"].items():
                            if cdata.get("active", True):
                                start_clone_task(cid_k)
                        await send_msg(MASTER_BOT_TOKEN, cid, f"{CE['check']} <b>File Se Backup Restored!</b>\n👥 Users: <code>{len(DB['master_users'])}</code> | 🤖 Clones: <code>{len(DB['clones'])}</code>", admin_bottom_kb(cfg, is_master=True))
                else:
                    ok, info = await restore_db_from_dm()
                    await send_msg(MASTER_BOT_TOKEN, cid, f"{'✅' if ok else '❌'} <b>{info}</b>", admin_bottom_kb(cfg, is_master=True))
                return

            if text in ("/genkey", "🔑 Naya Client Code"):
                new_k = generate_secret_key()
                await send_msg(
                    MASTER_BOT_TOKEN, cid,
                    f"{CE['crown']} <b>NAYA CLIENT CODE BAN GAYA!</b>\n"
                    f"━━━━━━━━━━━━━━━━━━━━━━━━━\n"
                    f"Tap to Copy:\n<code>{new_k}</code>\n\n"
                    f"<i>Jise bot chahiye use ye code bhej dein—bot me ye code dalte hi uske samne Add Bot Token aur Set Admin ID ke option khul jayenge!</i>",
                    admin_bottom_kb(cfg, is_master=True)
                )
                return

            if text.startswith("🤖 Sabhi Client Bots"):
                t, k = master_clones_ui()
                await send_msg(MASTER_BOT_TOKEN, cid, t, k)
                return

            if text == "👨‍💻 Support ID Badle":
                u["step"] = "mstr_setsup"
                save_db()
                await send_msg(MASTER_BOT_TOKEN, cid, f"👨‍💻 <b>NAYA SUPPORT USERNAME BHEJEIN:</b>\nAbhi hai: <code>@{DB.get('support_user', DEFAULT_SUPPORT_USER)}</code>")
                return

            if text.startswith("🖼 Photo:"):
                cfg["banner_on"] = not cfg.get("banner_on", True)
                save_db()
                await send_msg(MASTER_BOT_TOKEN, cid, f"🖼 <b>Banner Photo ab {'ON 🟢' if cfg['banner_on'] else 'OFF 🔴'} hai!</b>", admin_bottom_kb(cfg, is_master=True))
                return

            if text.startswith("💬 Niche Text:"):
                cfg["note_on"] = not cfg.get("note_on", True)
                save_db()
                await send_msg(MASTER_BOT_TOKEN, cid, f"💬 <b>Niche Wala Message ab {'ON 🟢' if cfg['note_on'] else 'OFF 🔴'} hai!</b>", admin_bottom_kb(cfg, is_master=True))
                return

            if text.startswith("🔒 Bot Lock:"):
                cfg["maint_mode"] = not cfg.get("maint_mode", False)
                save_db()
                await send_msg(MASTER_BOT_TOKEN, cid, f"🔒 <b>Bot Lock ab {'ON 🔴' if cfg['maint_mode'] else 'OFF 🟢'} hai!</b>", admin_bottom_kb(cfg, is_master=True))
                return

            if text == "🎨 Photo Badle":
                u["step"] = "adm_photo"
                save_db()
                await send_msg(MASTER_BOT_TOKEN, cid, "🎨 <b>NAYI BANNER PHOTO BHEJEIN:</b>")
                return

            if text == "👁 Preview Dekhe":
                sample_ch = cfg.get("active_channels") or cfg.get("down_channels") or [{"name": "Sample", "link": "https://t.me/telegram"}]
                await send_gate_card(MASTER_BOT_TOKEN, cid, u, cfg, sample_ch, "\n\n👁 <i>(ADMIN PREVIEW)</i>")
                return

            if text == "📝 Main Text Badle":
                u["step"] = "adm_btext"
                save_db()
                await send_msg(MASTER_BOT_TOKEN, cid, "📝 <b>NAYA MAIN MESSAGE LIKH KAR BHEJEIN:</b>\n<i>(Premium/Animated Emojis bhi support hain)</i>")
                return

            if text == "💬 Niche Wala Text":
                u["step"] = "adm_ntext"
                save_db()
                await send_msg(MASTER_BOT_TOKEN, cid, "💬 <b>NAYA NICHE WALA MESSAGE LIKH KAR BHEJEIN:</b>")
                return

            if text == "🔘 Join Button Name":
                u["step"] = "adm_jbtn"
                save_db()
                await send_msg(MASTER_BOT_TOKEN, cid, f"🔘 <b>JOIN BUTTON KA NAYA NAAM BHEJEIN:</b>\nAbhi hai: <code>{cfg.get('join_btn_text', '👥 Join')}</code>")
                return

            if text == "✅ Continue Name":
                u["step"] = "adm_cbtn"
                save_db()
                await send_msg(MASTER_BOT_TOKEN, cid, f"✅ <b>CONTINUE BUTTON KA NAYA NAAM BHEJEIN:</b>\nAbhi hai: <code>{cfg.get('cont_btn_text', '✅ Continue')}</code>")
                return

            if text.startswith("🟢 Main Channels"):
                t, k = channel_mgr_ui(cfg, "active")
                await send_msg(MASTER_BOT_TOKEN, cid, t, k)
                return

            if text.startswith("🔴 Backup Channels"):
                t, k = channel_mgr_ui(cfg, "down")
                await send_msg(MASTER_BOT_TOKEN, cid, t, k)
                return

            if text.startswith("📐 1 Line Me:"):
                kb = {"keyboard": [[{"text": "1️⃣ 1 Button / Line"}, {"text": "2️⃣ 2 Buttons / Line"}, {"text": "3️⃣ 3 Buttons / Line"}], [{"text": "⬅️ Wapas Settings Me Jaye"}]], "resize_keyboard": True}
                await send_msg(MASTER_BOT_TOKEN, cid, "📐 <b>1 LINE ME KITNE JOIN BUTTON RAKHNE HAIN?</b>", kb)
                return

            if text in ("1️⃣ 1 Button / Line", "2️⃣ 2 Buttons / Line", "3️⃣ 3 Buttons / Line"):
                cfg["btn_cols"] = int(text[0])
                save_db()
                await send_msg(MASTER_BOT_TOKEN, cid, f"{CE['check']} <b>Set Ho Gaya: 1 Line Me {cfg['btn_cols']} Button!</b>", admin_bottom_kb(cfg, is_master=True))
                return

            if text == "💰 Bonus & Refer Set":
                u["step"] = "adm_rates"
                save_db()
                await send_msg(MASTER_BOT_TOKEN, cid, "💰 <b>IS FORMAT ME 4 NUMBER BHEJEIN:</b>\n<code>SignupBonus | DailyBonus | ReferBonus | MinWithdraw</code>\nExample: <code>10 | 15 | 20 | 100</code>")
                return

            if text == "🔗 How To Earn Link":
                u["step"] = "adm_hlink"
                save_db()
                await send_msg(MASTER_BOT_TOKEN, cid, f"🔗 <b>NAYA HOW TO EARN LINK BHEJEIN:</b>\nAbhi hai: <code>{cfg['how_link']}</code>")
                return

            if text == "📊 Total Users & Report":
                await send_msg(MASTER_BOT_TOKEN, cid, build_stats_report(cfg, DB["master_users"], DB["master_stock"], "MASTER BOT"), admin_bottom_kb(cfg, is_master=True))
                return

            if text == "👤 User Ban / Balance":
                await send_msg(MASTER_BOT_TOKEN, cid, "👤 <b>USER BLOCK / BALANCE CONTROL</b>\nNiche se option chunein:", user_mgr_bottom_kb())
                return

            if text == "🚫 User Block Kare":
                u["step"] = "adm_uban"
                save_db()
                await send_msg(MASTER_BOT_TOKEN, cid, "🆔 <b>JIS USER KO BLOCK KARNA HAI USKI ID BHEJEIN:</b>")
                return

            if text == "✅ User Unblock Kare":
                u["step"] = "adm_uunban"
                save_db()
                await send_msg(MASTER_BOT_TOKEN, cid, "🆔 <b>JIS USER KO UNBLOCK KARNA HAI USKI ID BHEJEIN:</b>")
                return

            if text == "➕ Balance Jode":
                u["step"] = "adm_uaddbal"
                save_db()
                await send_msg(MASTER_BOT_TOKEN, cid, "💰 <b>FORMAT:</b> <code>UserID | Amount</code>")
                return

            if text == "➖ Balance Kate":
                u["step"] = "adm_ucutbal"
                save_db()
                await send_msg(MASTER_BOT_TOKEN, cid, "💰 <b>FORMAT:</b> <code>UserID | Amount</code>")
                return

            if text == "🔄 Sabka Balance Zero Kare":
                for uo in DB["master_users"].values():
                    uo["bal"] = 0.0
                    uo["last_bonus"] = ""
                    uo["last_code"] = ""
                save_db()
                await send_msg(MASTER_BOT_TOKEN, cid, "🔄 <b>Sabhi Users Ka Balance Zero Kar Diya Gaya Hai!</b>", admin_bottom_kb(cfg, is_master=True))
                return

            if text == "🎟 Gift Code Dale":
                u["step"] = "adm_stock"
                save_db()
                await send_msg(MASTER_BOT_TOKEN, cid, "🎟 <b>GIFT CODES BHEJEIN:</b>")
                return

            if text == "📢 Sabko Msg Bheje":
                u["step"] = "adm_bcast"
                save_db()
                await send_msg(MASTER_BOT_TOKEN, cid, "📢 <b>JO MESSAGE SABHI USERS KO BHEJNA HAI WO LIKHEIN:</b>")
                return

            if text == "📖 Bot Kaise Chalaye":
                await send_msg(MASTER_BOT_TOKEN, cid, bot_use_guide_text(master_uname), admin_bottom_kb(cfg, is_master=True))
                return

            if text == "👨‍💻 Admin Se Baat Kare":
                sup = DB.get("support_user", DEFAULT_SUPPORT_USER).lstrip("@")
                await send_msg(MASTER_BOT_TOKEN, cid, f"👨‍💻 <b>ADMIN SUPPORT:</b> @{sup}", {"inline_keyboard": [[{"text": f"💬 MESSAGE @{sup}", "url": f"https://t.me/{sup}", "style": "success"}]]})
                return

            if step == "mstr_setsup":
                DB["support_user"] = text.lstrip("@").strip()
                u["step"] = None
                save_db()
                await send_msg(MASTER_BOT_TOKEN, cid, f"{CE['check']} <b>Support Username Badal Gaya:</b> <code>@{DB['support_user']}</code>", admin_bottom_kb(cfg, is_master=True))
                return
            if step == "adm_uban":
                u["step"] = None
                if text in DB["master_users"]:
                    DB["master_users"][text]["banned"] = True
                    save_db()
                    await send_msg(MASTER_BOT_TOKEN, cid, f"🚫 <b>User <code>{text}</code> Block Ho Gaya!</b>", admin_bottom_kb(cfg, is_master=True))
                else:
                    await send_msg(MASTER_BOT_TOKEN, cid, "⚠️ Ye User ID bot me nahi mili!", admin_bottom_kb(cfg, is_master=True))
                return
            if step == "adm_uunban":
                u["step"] = None
                if text in DB["master_users"]:
                    DB["master_users"][text]["banned"] = False
                    save_db()
                    await send_msg(MASTER_BOT_TOKEN, cid, f"{CE['check']} <b>User <code>{text}</code> Unblock Ho Gaya!</b>", admin_bottom_kb(cfg, is_master=True))
                else:
                    await send_msg(MASTER_BOT_TOKEN, cid, "⚠️ Ye User ID bot me nahi mili!", admin_bottom_kb(cfg, is_master=True))
                return
            if step in ("adm_uaddbal", "adm_ucutbal"):
                is_add = (step == "adm_uaddbal")
                u["step"] = None
                parts = [x.strip() for x in text.split("|")]
                if len(parts) == 2 and parts[0] in DB["master_users"]:
                    try:
                        amt = float(parts[1])
                        if is_add:
                            DB["master_users"][parts[0]]["bal"] += amt
                        else:
                            DB["master_users"][parts[0]]["bal"] = max(0.0, DB["master_users"][parts[0]]["bal"] - amt)
                        save_db()
                        await send_msg(MASTER_BOT_TOKEN, cid, f"{CE['check']} <b>Naya Balance:</b> <code>{cfg['currency']}{DB['master_users'][parts[0]]['bal']:.2f}</code>", admin_bottom_kb(cfg, is_master=True))
                    except ValueError:
                        await send_msg(MASTER_BOT_TOKEN, cid, "⚠️ Galat amount!", admin_bottom_kb(cfg, is_master=True))
                else:
                    await send_msg(MASTER_BOT_TOKEN, cid, "⚠️ Format: <code>UserID | Amount</code>", admin_bottom_kb(cfg, is_master=True))
                return
            if step == "adm_jbtn":
                cfg["join_btn_text"] = text
                u["step"] = None
                save_db()
                await send_msg(MASTER_BOT_TOKEN, cid, f"{CE['check']} <b>Join Button Name Badal Gaya:</b> <code>{text}</code>", admin_bottom_kb(cfg, is_master=True))
                return
            if step == "adm_cbtn":
                cfg["cont_btn_text"] = text
                u["step"] = None
                save_db()
                await send_msg(MASTER_BOT_TOKEN, cid, f"{CE['check']} <b>Continue Button Name Badal Gaya:</b> <code>{text}</code>", admin_bottom_kb(cfg, is_master=True))
                return
            if step == "adm_wait_ch_link":
                pch = u.get("pending_ch")
                if pch and text.startswith("http"):
                    mode = pch["mode"]
                    key = "active_channels" if mode == "active" else "down_channels"
                    cfg.setdefault(key, []).append({"name": pch["name"], "id": pch["id"], "link": text})
                    u["pending_ch"] = None
                    u["step"] = None
                    save_db()
                    t, k = channel_mgr_ui(cfg, mode)
                    await send_msg(MASTER_BOT_TOKEN, cid, f"{CE['check']} <b>Channel Add Ho Gaya!</b>\n\n{t}", k)
                else:
                    await send_msg(MASTER_BOT_TOKEN, cid, "⚠️ <b>Sahi Join Link bhejein:</b>")
                return
            if step == "adm_btext":
                cfg["banner_text"] = rich_html
                u["step"] = None
                save_db()
                await send_msg(MASTER_BOT_TOKEN, cid, f"{CE['check']} <b>Main Text (with Premium Emojis) Badal Gaya!</b>", admin_bottom_kb(cfg, is_master=True))
                return
            if step == "adm_ntext":
                cfg["note_text"] = rich_html
                u["step"] = None
                save_db()
                await send_msg(MASTER_BOT_TOKEN, cid, f"{CE['check']} <b>Niche Wala Text Badal Gaya!</b>", admin_bottom_kb(cfg, is_master=True))
                return
            if step == "adm_hlink":
                cfg["how_link"] = text
                u["step"] = None
                save_db()
                await send_msg(MASTER_BOT_TOKEN, cid, f"{CE['check']} <b>Link Badal Gaya!</b>", admin_bottom_kb(cfg, is_master=True))
                return
            if step == "adm_rates":
                u["step"] = None
                parts = [x.strip() for x in text.split("|")]
                if len(parts) == 4:
                    try:
                        cfg["signup_bonus"] = float(parts[0])
                        cfg["daily_bonus"] = float(parts[1])
                        cfg["refer_bonus"] = float(parts[2])
                        cfg["min_withdraw"] = float(parts[3])
                        save_db()
                    except ValueError:
                        pass
                await send_msg(MASTER_BOT_TOKEN, cid, f"{CE['check']} <b>Bonus aur Refer Rates Set Ho Gaye!</b>", admin_bottom_kb(cfg, is_master=True))
                return
            if step in ("adm_add_active", "adm_add_down"):
                u["step"] = None
                mode = "active" if step == "adm_add_active" else "down"
                key = "active_channels" if mode == "active" else "down_channels"
                parts = [x.strip() for x in text.split("|")]
                if len(parts) >= 3:
                    try:
                        cfg.setdefault(key, []).append({"name": parts[0], "id": int(parts[1]), "link": parts[2]})
                        save_db()
                        t, k = channel_mgr_ui(cfg, mode)
                        await send_msg(MASTER_BOT_TOKEN, cid, f"{CE['check']} <b>Channel Add Ho Gaya!</b>\n\n{t}", k)
                    except Exception as e:
                        await send_msg(MASTER_BOT_TOKEN, cid, f"❌ <b>Error:</b> <code>{e}</code>")
                else:
                    await send_msg(MASTER_BOT_TOKEN, cid, "⚠️ Channel ka koi <b>post forward</b> karein ya is format me bhejein:\n<code>Channel Name | -1001234567890 | https://t.me/+xxxx</code>")
                return
            if step == "adm_stock":
                u["step"] = None
                codes = [x.strip() for x in text.split() if x.strip()]
                DB["master_stock"].extend(codes)
                save_db()
                await send_msg(MASTER_BOT_TOKEN, cid, f"{CE['check']} <b>{len(codes)} Gift Codes Add Ho Gaye!</b>", admin_bottom_kb(cfg, is_master=True))
                return
            if step == "adm_bcast":
                u["step"] = None
                sent = 0
                for t_uid in list(DB["master_users"].keys()):
                    r = await send_msg(MASTER_BOT_TOKEN, int(t_uid), rich_html)
                    if r.get("ok"):
                        sent += 1
                    await asyncio.sleep(0.05)
                await send_msg(MASTER_BOT_TOKEN, cid, f"📢 <b>Message {sent} Users Ko Bhej Diya Gaya!</b>", admin_bottom_kb(cfg, is_master=True))
                return
            if step == "mstr_gbcast":
                u["step"] = None
                save_db()
                total_sent = 0
                for c_id, c_obj in DB["clones"].items():
                    ctok = c_obj["token"]
                    for u_id in list(c_obj["users"].keys()):
                        r = await send_msg(ctok, int(u_id), rich_html)
                        if r.get("ok"):
                            total_sent += 1
                        await asyncio.sleep(0.04)
                await send_msg(MASTER_BOT_TOKEN, cid, f"📢 <b>Sabhi {len(DB['clones'])} Client Bots ke {total_sent} Users ko message bhej diya gaya!</b>", admin_bottom_kb(cfg, is_master=True))
                return

        if text.startswith("/start"):
            u["step"] = None
            parts = text.split(" ", 1)
            if len(parts) > 1 and parts[1].isdigit() and parts[1] != str(uid) and not u.get("ref_by"):
                if parts[1] in DB["master_users"]:
                    u["ref_by"] = parts[1]
                    save_db()
            await master_gate_or_menu(cid, uid, name)
            return

        act_unjoined, dwn_unjoined = await asyncio.gather(
            get_unjoined_from(MASTER_BOT_TOKEN, uid, cfg.get("active_channels", [])),
            get_unjoined_from(MASTER_BOT_TOKEN, uid, cfg.get("down_channels", []))
        )
        if act_unjoined or dwn_unjoined:
            await master_gate_or_menu(cid, uid, name)
            return

        cur = cfg["currency"]
        if step == "save_payout":
            u["payout_upi"] = text
            u["step"] = None
            save_db()
            await send_msg(MASTER_BOT_TOKEN, cid, f"{CE['check']} <b>Payout Saved:</b> <code>{u['payout_upi']}</code>", main_menu_kb())
        elif step == "do_withdraw":
            u["step"] = None
            min_wd = float(cfg["min_withdraw"])
            try:
                amt = float(text)
            except ValueError:
                amt = -1
            if amt < min_wd or amt > u["bal"]:
                await send_msg(MASTER_BOT_TOKEN, cid, f"{CE['warn']} <b>Invalid Amount!</b>", main_menu_kb())
            else:
                u["bal"] -= amt
                save_db()
                wd_kb = {"inline_keyboard": [[
                    {"text": "✅ APPROVE", "callback_data": f"wd_ok_{uid}_{amt}", "style": "success"},
                    {"text": "❌ REJECT & REFUND", "callback_data": f"wd_no_{uid}_{amt}", "style": "danger"}
                ]]}
                asyncio.create_task(send_msg(
                    MASTER_BOT_TOKEN, MASTER_ADMIN_ID,
                    f"{CE['money']} <b>WITHDRAWAL REQUEST</b>\n👤 {name} (<code>{uid}</code>)\n💰 <b>{cur}{amt:.2f}</b>\n🏦 <code>{u['payout_upi']}</code>",
                    wd_kb
                ))
                await send_msg(MASTER_BOT_TOKEN, cid, f"{CE['check']} <b>Withdrawal Request Submitted!</b>\nAmount: <code>{cur}{amt:.2f}</code>", main_menu_kb())
        elif text == "💰 Balance":
            upi = u.get("payout_upi") or "Not Set"
            await send_msg(MASTER_BOT_TOKEN, cid, f"{CE['money']} <b>ACCOUNT SUMMARY</b>\n━━━━━━━━━━━━━━━━━━━━\n👤 <b>Name:</b> {name}\n💵 <b>Balance:</b> <code>{cur}{u['bal']:.2f}</code>\n👥 <b>Referrals:</b> <code>{u['refs']}</code>\n🏦 <b>Payout:</b> <code>{upi}</code>", main_menu_kb())
        elif text == "🌔 Refer Earn":
            link = f"https://t.me/{master_uname}?start={uid}"
            await send_msg(MASTER_BOT_TOKEN, cid, f"{CE['star']} <b>REFER &amp; EARN</b>\n━━━━━━━━━━━━━━━━━━━━\n💸 Per Refer: <b>{cur}{cfg['refer_bonus']}</b>\n👥 Total: <b>{u['refs']}</b>\n\n🔗 <code>{link}</code>", main_menu_kb())
        elif text in ("🎁 Daily Bonus", "🎁 Bonus"):
            today = datetime.now(IST).strftime("%Y-%m-%d")
            if u.get("last_bonus") == today:
                await send_msg(MASTER_BOT_TOKEN, cid, "⏳ <b>Daily Bonus Already Claimed!</b>", main_menu_kb())
            else:
                db_amt = float(cfg["daily_bonus"])
                u["last_bonus"] = today
                u["bal"] += db_amt
                save_db()
                await send_msg(MASTER_BOT_TOKEN, cid, f"{CE['gift']} <b>BONUS CLAIMED!</b>\n✅ Added: <b>{cur}{db_amt}</b>\n💰 Balance: <code>{cur}{u['bal']:.2f}</code>", main_menu_kb())
        elif text == "🎟 Claim Gift Code":
            today = datetime.now(IST).strftime("%Y-%m-%d")
            if u.get("last_code") == today:
                await send_msg(MASTER_BOT_TOKEN, cid, "⏳ <b>Aaj ka Gift Code already claim ho chuka hai!</b> Kal dobara try karein.", main_menu_kb())
            elif not DB["master_stock"]:
                await send_msg(MASTER_BOT_TOKEN, cid, "⚠️ <b>Abhi Gift Code Stock khatam hai!</b> Thodi der baad check karein.", main_menu_kb())
            else:
                code = DB["master_stock"].pop(0)
                u["last_code"] = today
                save_db()
                await send_msg(MASTER_BOT_TOKEN, cid, f"{CE['gift']} <b>YOUR DAILY GIFT CODE:</b>\n\n<code>{code}</code>\n\n<i>(Tap code to copy)</i>", main_menu_kb())
        elif text == "🏦 Payout Method":
            u["step"] = "save_payout"
            save_db()
            await send_msg(MASTER_BOT_TOKEN, cid, f"🏦 <b>SEND UPI ID OR GAME UID:</b>\nCurrent: <code>{u.get('payout_upi') or 'None'}</code>")
        elif text == "💸 Withdraw":
            if not u.get("payout_upi"):
                await send_msg(MASTER_BOT_TOKEN, cid, "⚠️ <b>Pehle 🏦 Payout Method set karein!</b>", main_menu_kb())
            elif u["bal"] < float(cfg["min_withdraw"]):
                await send_msg(MASTER_BOT_TOKEN, cid, f"⚠️ <b>Minimum Withdrawal {cur}{cfg['min_withdraw']} hai!</b>", main_menu_kb())
            else:
                u["step"] = "do_withdraw"
                save_db()
                await send_msg(MASTER_BOT_TOKEN, cid, f"💸 <b>ENTER AMOUNT</b> (Min {cur}{cfg['min_withdraw']}):")
        else:
            await master_open_menu(cid, uid)

    elif "callback_query" in upd:
        cb = upd["callback_query"]
        cid = cb["message"]["chat"]["id"]
        mid = cb["message"]["message_id"]
        uid = cb["from"]["id"]
        name = cb["from"].get("first_name", "User")
        data = cb["data"]
        u = get_m_user(uid, name)
        b = get_builder(uid, name)
        cfg = DB["master_cfg"]
        asyncio.create_task(tg_api(MASTER_BOT_TOKEN, "answerCallbackQuery", {"callback_query_id": cb["id"]}))

        if data == "verify_joined":
            await master_gate_or_menu(cid, uid, name)
            return

        if b.get("unlocked"):
            if data == "bld_set_token":
                b["step"] = "bld_token"
                save_db()
                await tg_api(MASTER_BOT_TOKEN, "editMessageText", {"chat_id": cid, "message_id": mid, "text": "🤖 <b>STEP 1: SEND YOUR BOT TOKEN</b>\n\n@BotFather se apna token copy karke bhejein:", "parse_mode": "HTML"})
                return
            if data == "bld_set_admin":
                b["step"] = "bld_admin"
                save_db()
                await tg_api(MASTER_BOT_TOKEN, "editMessageText", {"chat_id": cid, "message_id": mid, "text": f"🆔 <b>STEP 2: SEND ADMIN NUMERIC ID</b>\n\nAapki ID: <code>{uid}</code>\n(Yehi ID ya jise Admin banana hai uski ID bhejein):", "parse_mode": "HTML"})
                return
            if data == "bld_launch":
                tok = b.get("pending_token")
                adm = b.get("pending_admin_id")
                uname = b.get("pending_username")
                if not tok or not adm:
                    return
                clone_id = tok.split(":")[0]
                if clone_id not in DB["clones"]:
                    DB["clones"][clone_id] = {
                        "token": tok, "username": uname, "admin_id": int(adm),
                        "owner_uid": uid, "active": True,
                        "config": merge_cfg({}), "users": {}, "stock": []
                    }
                else:
                    DB["clones"][clone_id]["token"] = tok
                    DB["clones"][clone_id]["admin_id"] = int(adm)
                    DB["clones"][clone_id]["active"] = True
                b["unlocked"] = False
                b["pending_token"] = ""
                b["pending_admin_id"] = ""
                save_db()
                start_clone_task(clone_id)

                asyncio.create_task(send_msg(MASTER_BOT_TOKEN, MASTER_ADMIN_ID, f"🆕 <b>NEW CLIENT BOT ACTIVATED!</b>\n🤖 @{uname}\n👤 Owner: {name} (<code>{uid}</code>)\n🆔 Admin: <code>{adm}</code>"))

                done_txt = (
                    f"{CE['crown']} <b>CONGRATULATIONS! AAPKA BOT LIVE HO GAYA HAI!</b>\n"
                    f"━━━━━━━━━━━━━━━━━━━━━━━━━\n"
                    f"🤖 <b>Bot:</b> @{uname}\n"
                    f"🆔 <b>Admin ID:</b> <code>{adm}</code>\n\n"
                    f"👉 Ab niche button se apna bot khol kar <b>/start</b> dabayein—niche keyboard me aapke saare simple settings buttons khul jayenge!"
                )
                await tg_api(MASTER_BOT_TOKEN, "editMessageText", {"chat_id": cid, "message_id": mid, "text": done_txt, "parse_mode": "HTML", "reply_markup": {"inline_keyboard": [[{"text": f"🚀 OPEN @{uname} SETTINGS", "url": f"https://t.me/{uname}", "style": "success"}]]}})
                return

        if uid != MASTER_ADMIN_ID:
            return

        if data.startswith("wd_ok_") or data.startswith("wd_no_"):
            parts = data.split("_")
            t_uid, amt = parts[2], float(parts[3])
            cur = cfg["currency"]
            if data.startswith("wd_ok_"):
                await tg_api(MASTER_BOT_TOKEN, "editMessageText", {"chat_id": cid, "message_id": mid, "text": f"{CE['check']} <b>WITHDRAWAL APPROVED</b>\n👤 User: <code>{t_uid}</code> | Amount: <b>{cur}{amt:.2f}</b>", "parse_mode": "HTML"})
                asyncio.create_task(send_msg(MASTER_BOT_TOKEN, int(t_uid), f"{CE['check']} <b>Your Withdrawal of {cur}{amt:.2f} has been Approved & Sent!</b>"))
            else:
                if t_uid in DB["master_users"]:
                    DB["master_users"][t_uid]["bal"] += amt
                    save_db()
                await tg_api(MASTER_BOT_TOKEN, "editMessageText", {"chat_id": cid, "message_id": mid, "text": f"❌ <b>WITHDRAWAL REJECTED & REFUNDED</b>\n👤 User: <code>{t_uid}</code> | Amount: <b>{cur}{amt:.2f}</b>", "parse_mode": "HTML"})
                asyncio.create_task(send_msg(MASTER_BOT_TOKEN, int(t_uid), f"❌ <b>Your Withdrawal of {cur}{amt:.2f} was Rejected.</b>\n💰 Amount refunded to your balance!"))
            return

        if data.startswith("mstr_ctog_"):
            kid = data.split("_")[-1]
            if kid in DB["clones"]:
                cur_st = DB["clones"][kid].get("active", True)
                DB["clones"][kid]["active"] = not cur_st
                save_db()
                if DB["clones"][kid]["active"]:
                    start_clone_task(kid)
                else:
                    stop_clone_task(kid)
            t, k = master_clones_ui()
            await tg_api(MASTER_BOT_TOKEN, "editMessageText", {"chat_id": cid, "message_id": mid, "text": t, "parse_mode": "HTML", "reply_markup": k})
        elif data.startswith("mstr_cdel_"):
            kid = data.split("_")[-1]
            if kid in DB["clones"]:
                stop_clone_task(kid)
                DB["clones"].pop(kid, None)
                save_db()
            t, k = master_clones_ui()
            await tg_api(MASTER_BOT_TOKEN, "editMessageText", {"chat_id": cid, "message_id": mid, "text": t, "parse_mode": "HTML", "reply_markup": k})
        elif data == "mstr_gbcast":
            u["step"] = "mstr_gbcast"
            save_db()
            await tg_api(MASTER_BOT_TOKEN, "editMessageText", {"chat_id": cid, "message_id": mid, "text": "📢 <b>JO MESSAGE SABHI CLIENT BOTS KE USERS KO BHEJNA HAI WO LIKHEIN:</b>", "parse_mode": "HTML"})
        elif data == "adm_add_active":
            u["step"] = "adm_add_active"
            save_db()
            await tg_api(MASTER_BOT_TOKEN, "editMessageText", {"chat_id": cid, "message_id": mid, "text": "🟢 <b>NAYA MAIN CHANNEL ADD KARE</b>\n\n1️⃣ Apne channel se koi bhi ek <b>post yahan forward</b> kar dein (Bot ID aur Name apne aap utha lega)!\n\n<i>(Ya manual format: <code>Name | -100xxxx | https://t.me/+xxxx</code>)</i>", "parse_mode": "HTML"})
        elif data == "adm_add_down":
            u["step"] = "adm_add_down"
            save_db()
            await tg_api(MASTER_BOT_TOKEN, "editMessageText", {"chat_id": cid, "message_id": mid, "text": "🔴 <b>NAYA BACKUP CHANNEL ADD KARE</b>\n\n1️⃣ Apne channel se koi bhi ek <b>post yahan forward</b> kar dein (Bot ID aur Name apne aap utha lega)!\n\n<i>(Ya manual format: <code>Name | -100xxxx | https://t.me/+xxxx</code>)</i>", "parse_mode": "HTML"})
        elif data.startswith("adm_mv_"):
            _, _, mode, idx_s = data.split("_")
            idx = int(idx_s)
            sk = "active_channels" if mode == "active" else "down_channels"
            dk = "down_channels" if mode == "active" else "active_channels"
            if idx < len(cfg.get(sk, [])):
                cfg.setdefault(dk, []).append(cfg[sk].pop(idx))
                save_db()
            t, k = channel_mgr_ui(cfg, mode)
            await tg_api(MASTER_BOT_TOKEN, "editMessageText", {"chat_id": cid, "message_id": mid, "text": t, "parse_mode": "HTML", "reply_markup": k})
        elif data.startswith("adm_del_"):
            _, _, mode, idx_s = data.split("_")
            idx = int(idx_s)
            k_name = "active_channels" if mode == "active" else "down_channels"
            if idx < len(cfg.get(k_name, [])):
                cfg[k_name].pop(idx)
                save_db()
            t, k = channel_mgr_ui(cfg, mode)
            await tg_api(MASTER_BOT_TOKEN, "editMessageText", {"chat_id": cid, "message_id": mid, "text": t, "parse_mode": "HTML", "reply_markup": k})

async def poll_master():
    for cid_key, cdata in DB["clones"].items():
        if cdata.get("active", True):
            start_clone_task(cid_key)

    me = await tg_api(MASTER_BOT_TOKEN, "getMe", {})
    master_uname = me.get("result", {}).get("username", "Bot") if me.get("ok") else "Bot"

    offset = 0
    while True:
        try:
            res = await tg_api(MASTER_BOT_TOKEN, "getUpdates", {"offset": offset, "timeout": 30})
            for upd in res.get("result", []):
                offset = upd["update_id"] + 1
                asyncio.create_task(process_master_update(upd, master_uname))
        except Exception as e:
            print("MasterErr:", e)
            await asyncio.sleep(3)

async def main():
    await restore_db_from_dm()
    app = web.Application()
    app.router.add_get("/", lambda r: web.Response(text=f"Bot Factory Active ({len(DB['clones'])} clones)"))
    app.router.add_get("/ping", lambda r: web.json_response({"status": "alive", "clones": len(RUNNING_TASKS), "uptime": format_uptime()}))
    runner = web.AppRunner(app)
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", int(os.environ.get("PORT", 8080))).start()
    asyncio.create_task(keep_alive_pinger())
    asyncio.create_task(cloud_backup_worker())
    await poll_master()

if __name__ == "__main__":
    asyncio.run(main())
