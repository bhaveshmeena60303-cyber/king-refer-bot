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

DEFAULT_PREMIUM_BUTTONS = [
    {"key": "shreewin", "text": "Shreewin gift code🎁", "url": "https://www.shreewin14.com/#/register?invitationCode=63468115398", "style": "primary"},
    {"key": "jaiclub",  "text": "Jaiclub gift code 🎁", "url": "https://www.jaiclub35.com/#/register?invitationCode=52543525939", "style": "primary"},
    {"key": "veer",     "text": "Veer game code🎁",     "url": "https://www.veergame15.com/#/register?invitationCode=78935638658", "style": "danger"},
    {"key": "91club",   "text": "91 club gift code🎁",  "url": "https://www.91apph.com/#/register?invitationCode=643174577527",  "style": "danger"},
    {"key": "dmfirst",  "text": "Dm first gift code🎁", "url": "https://dmfirst5.com/#/register?invitationCode=85731966895",    "style": "success"},
    {"key": "6egame",   "text": "6E Game 🎁",           "url": "https://6eclub4.com/register?inviteCode=K54FNCN&from=web",     "style": "success"},
]

DEFAULT_PREMIUM_CAPTION = (
    '🤖<a href="https://www.91apph.com/#/register?invitationCode=643174577527"><b>Bot Start Karo!!🚀🎁</b></a>\n\n'
    '🎁<a href="https://dmfirst5.com/#/register?invitationCode=85731966895"><b>DM FIRST — ₹50 Ke 5 Codes</b></a>\n\n'
    '🎁<a href="https://www.veergame15.com/#/register?invitationCode=78935638658"><b>VEER GAME — ₹97 Ke 5 Codes</b></a>\n\n'
    '🎁<a href="https://www.shreewin14.com/#/register?invitationCode=63468115398"><b>SHREE WIN — ₹200 Ke 5 Codes</b></a>\n\n'
    '🎁<a href="https://www.91apph.com/#/register?invitationCode=643174577527"><b>91 Club — ₹300 Ke 5 Codes</b></a>\n\n'
    '🎁<a href="https://t.me/+25wehwsKm4RlNTU1"><b>Get Free Codes, Reward Codes &amp; Latest Promo Codes — Start the Bot Now!🚀🔥</b></a>'
)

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
    "down_channels": [],
    # --- ALAG PREMIUM POST SYSTEM ---
    "premium_on": False,
    "premium_img": "",
    "premium_caption": DEFAULT_PREMIUM_CAPTION,
    "premium_master_url": "https://t.me/+25wehwsKm4RlNTU1",
    "pm_claim_txt": "🎁 Claim code",
    "premium_buttons": DEFAULT_PREMIUM_BUTTONS
}

def merge_cfg(old_cfg):
    cfg = json.loads(json.dumps(DEFAULT_BOT_CFG))
    if isinstance(old_cfg, dict):
        cfg.update(old_cfg)
        if not isinstance(cfg.get("premium_buttons"), list) or not cfg["premium_buttons"]:
            cfg["premium_buttons"] = json.loads(json.dumps(DEFAULT_PREMIUM_BUTTONS))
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

def extract_html_with_custom_emojis(msg):
    text = msg.get("text") or msg.get("caption") or ""
    entities = msg.get("entities") or msg.get("caption_entities") or []
    if not text or not entities:
        return text
    utf16_bytes = text.encode("utf-16-le")
    supported = [e for e in entities if e.get("type") in ("custom_emoji", "text_link", "bold")]
    if not supported:
        return text
    supported.sort(key=lambda x: x["offset"], reverse=True)
    for ent in supported:
        start_b = ent["offset"] * 2
        end_b = (ent["offset"] + ent["length"]) * 2
        chunk = utf16_bytes[start_b:end_b].decode("utf-16-le", errors="ignore")
        etype = ent.get("type")
        if etype == "custom_emoji" and ent.get("custom_emoji_id"):
            tag = f'<tg-emoji emoji-id="{ent["custom_emoji_id"]}">{chunk}</tg-emoji>'
        elif etype == "text_link" and ent.get("url"):
            tag = f'<a href="{ent["url"]}">{chunk}</a>'
        elif etype == "bold":
            tag = f"<b>{chunk}</b>"
        else:
            continue
        utf16_bytes = utf16_bytes[:start_b] + tag.encode("utf-16-le") + utf16_bytes[end_b:]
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
# BUILDER (NEW CLIENT CODE -> CHOOSE OLD OR PREMIUM BOT)
# ==============================================================================
def get_builder(uid, name="User"):
    suid = str(uid)
    if suid not in DB["builders"]:
        DB["builders"][suid] = {
            "name": name, "unlocked": False,
            "pending_token": "", "pending_username": "",
            "pending_admin_id": "", "bot_type": "old", "step": None
        }
        save_db()
    return DB["builders"][suid]

def builder_setup_ui(uid):
    b = get_builder(uid)
    tok = b.get("pending_token")
    adm = b.get("pending_admin_id")
    uname = b.get("pending_username")
    btype = b.get("bot_type", "old")

    tok_st = f"✅ <code>@{uname}</code>" if tok else "❌ <i>Not Set</i>"
    adm_st = f"✅ <code>{adm}</code>" if adm else "❌ <i>Not Set</i>"
    type_st = "👑 Premium Bot (6 Color Buttons)" if btype == "premium" else "🤖 Purana Bot (Refer & Earn)"

    txt = (
        f"{CE['crown']} <b>CODE VERIFIED • APNA BOT BANAYEIN</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"1️⃣ <b>Bot Token:</b> {tok_st}\n"
        f"2️⃣ <b>Admin ID:</b> {adm_st}\n"
        f"3️⃣ <b>Bot Type:</b> <b>{type_st}</b>"
    )
    rows = [
        [
            {"text": "🤖 ADD BOT TOKEN", "callback_data": "bld_set_token", "style": "primary"},
            {"text": "🆔 SET ADMIN ID", "callback_data": "bld_set_admin", "style": "primary"}
        ],
        [
            {"text": "🤖 Purana Bot", "callback_data": "bld_type_old", "style": "success" if btype == "old" else "primary"},
            {"text": "👑 Premium Bot", "callback_data": "bld_type_premium", "style": "success" if btype == "premium" else "primary"}
        ]
    ]
    if tok and adm:
        rows.append([{"text": "🚀 BOT START KARE", "callback_data": "bld_launch", "style": "success"}])
    return txt, {"inline_keyboard": rows}

# ==============================================================================
# ALAG PREMIUM POST SYSTEM (DYNAMIC IMAGE, CAPTION, MASTER URL & 6 BUTTONS)
# ==============================================================================
def get_pm_buttons(cfg):
    btns = cfg.get("premium_buttons")
    if not btns or not isinstance(btns, list):
        return json.loads(json.dumps(DEFAULT_PREMIUM_BUTTONS))
    return btns

def premium_reply_kb(cfg):
    btns = get_pm_buttons(cfg)
    rows, row = [], []
    for b in btns:
        row.append({"text": b["text"], "style": b.get("style", "primary")})
        if len(row) == 2:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    return {"keyboard": rows, "resize_keyboard": True}

def find_pm_btn_by_text(cfg, txt):
    for b in get_pm_buttons(cfg):
        if b["text"].strip() == txt.strip():
            return b
    return None

def claim_inline_kb(url, btn_text="🎁 Claim code"):
    return {"inline_keyboard": [[{"text": btn_text, "url": url, "style": "success"}]]}

async def send_premium_post(token, cid, cfg, gkey=None):
    btns = get_pm_buttons(cfg)
    # Alag master link use hoga (blank ho to 1st button ka link)
    url = cfg.get("premium_master_url") or btns[0].get("url", "https://t.me/")
    cap = cfg.get("premium_caption") or DEFAULT_PREMIUM_CAPTION
    photo = cfg.get("premium_img") or cfg.get("banner_img")
    kb = claim_inline_kb(url, cfg.get("pm_claim_txt", "🎁 Claim code"))
    if photo:
        await send_photo(token, cid, photo, cap, kb)
    else:
        await send_msg(token, cid, cap, kb)

def premium_setup_ui(cfg):
    p_st = "ON 🟢" if cfg.get("premium_on", False) else "OFF 🔴"
    img_st = "SET ✅" if cfg.get("premium_img") else "Not Set"
    m_url = cfg.get("premium_master_url", "Not Set")
    btns = get_pm_buttons(cfg)
    style_icon = {"primary": "🟦", "danger": "🟥", "success": "🟩"}
    b_str = "\n".join([
        f"• {style_icon.get(b.get('style','primary'),'🟦')} <b>{b['key']}</b> — <code>{b['text']}</code>"
        for b in btns
    ])
    txt = (
        f"{CE['crown']} <b>ALAG PREMIUM POST SYSTEM</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"🔘 <b>Mode:</b> <code>{p_st}</code> | 🖼 <b>Photo:</b> <code>{img_st}</code>\n"
        f"🔗 <b>Claim Link:</b> <code>{m_url}</code>\n"
        f"🎯 <b>Claim Btn:</b> <code>{cfg.get('pm_claim_txt', '🎁 Claim code')}</code>\n\n"
        f"🎨 <b>6 Colorful Buttons:</b>\n{b_str}"
    )
    kb = {
        "inline_keyboard": [
            [{"text": "🖼 SET PHOTO", "callback_data": "pm_photo", "style": "primary"}, {"text": "📝 SET CAPTION", "callback_data": "pm_cap", "style": "primary"}],
            [{"text": "🔗 CHANGE CLAIM LINK", "callback_data": "pm_master_url", "style": "success"}, {"text": "🎯 CLAIM BTN NAME", "callback_data": "pm_claim_txt", "style": "primary"}],
            [{"text": "🎨 EDIT 6 BUTTONS", "callback_data": "pm_edit_btn", "style": "danger"}, {"text": "👁 PREVIEW POST", "callback_data": "pm_prev", "style": "success"}]
        ]
    }
    return txt, kb

# ==============================================================================
# PARALLEL CHANNEL CHECK & KEYBOARD BUILDERS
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

def admin_bottom_kb(cfg, is_master=False):
    act_cnt = len(cfg.get("active_channels", []))
    dwn_cnt = len(cfg.get("down_channels", []))
    cols = int(cfg.get("btn_cols", 2))
    img_st = "ON 🟢" if cfg.get("banner_on", True) else "OFF 🔴"
    note_st = "ON 🟢" if cfg.get("note_on", True) else "OFF 🔴"
    lock_st = "ON 🔴" if cfg.get("maint_mode", False) else "OFF 🟢"
    prem_st = "ON 🟢" if cfg.get("premium_on", False) else "OFF 🔴"

    rows = [
        [{"text": f"👑 Premium Bot: {prem_st}", "style": "success" if cfg.get("premium_on", False) else "primary"}, {"text": "👑 Premium Setup", "style": "success"}],
        [{"text": f"🖼 Photo: {img_st}", "style": "success" if cfg.get("banner_on", True) else "danger"}, {"text": f"💬 Niche Text: {note_st}", "style": "success" if cfg.get("note_on", True) else "danger"}],
        [{"text": "🎨 Photo Badle", "style": "primary"}, {"text": "👁 Preview Dekhe", "style": "success"}],
        [{"text": "📝 Main Text Badle", "style": "primary"}, {"text": "💬 Niche Wala Text", "style": "primary"}],
        [{"text": "🔘 Join Button Name", "style": "primary"}, {"text": "✅ Continue Name", "style": "success"}],
        [{"text": f"🟢 Main Channels ({act_cnt})", "style": "success"}, {"text": f"🔴 Backup Channels ({dwn_cnt})", "style": "danger"}],
        [{"text": f"📐 1 Line Me: {cols} Button", "style": "primary"}, {"text": f"🔒 Bot Lock: {lock_st}", "style": "danger" if cfg.get("maint_mode") else "success"}],
        [{"text": "💰 Bonus & Refer Set", "style": "primary"}, {"text": "🔗 How To Earn Link", "style": "primary"}],
        [{"text": "📊 Total Users & Report", "style": "success"}, {"text": "👤 User Ban / Balance", "style": "primary"}],
        [{"text": "🎟 Gift Code Dale", "style": "success"}, {"text": "📢 Sabko Msg Bheje", "style": "danger"}],
        [{"text": "👨‍💻 Admin Se Baat Kare", "style": "success"}, {"text": "👤 User Mode Dekhe", "style": "primary"}]
    ]
    if is_master:
        rows.insert(0, [{"text": "🔑 Naya Client Code", "style": "success"}, {"text": f"🤖 Sabhi Client Bots ({len(DB['clones'])})", "style": "primary"}])
        rows.insert(1, [{"text": "☁️ Backup Save Kare", "style": "success"}, {"text": "♻️ Backup Wapas Laye", "style": "primary"}])
        rows.insert(2, [{"text": "👨‍💻 Support ID Badle", "style": "primary"}])
    return {"keyboard": rows, "resize_keyboard": True}

def admin_summary_text(cfg, users_dict, stock_list, title_tag):
    act_cnt = len(cfg.get("active_channels", []))
    dwn_cnt = len(cfg.get("down_channels", []))
    cols = int(cfg.get("btn_cols", 2))
    img_st = "ON 🟢" if cfg.get("banner_on", True) else "OFF 🔴"
    note_st = "ON 🟢" if cfg.get("note_on", True) else "OFF 🔴"
    lock_st = "ON 🔴" if cfg.get("maint_mode", False) else "OFF 🟢"
    prem_st = "ON 🟢" if cfg.get("premium_on", False) else "OFF 🔴"
    return (
        f"{CE['crown']} <b>{title_tag} • VIP SETTINGS</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"👑 <b>Premium Bot:</b> <code>{prem_st}</code>\n"
        f"🖼 <b>Photo:</b> <code>{img_st}</code>  |  💬 <b>Niche Text:</b> <code>{note_st}</code>\n"
        f"📐 <b>1 Line Me:</b> <code>{cols} Button</code>  |  🔒 <b>Bot Lock:</b> <code>{lock_st}</code>\n"
        f"🟢 <b>Main Channels:</b> <code>{act_cnt}</code>  |  🔴 <b>Backup Channels:</b> <code>{dwn_cnt}</code>\n"
        f"👥 <b>Total Users:</b> <code>{len(users_dict)}</code>  |  🎟 <b>Gift Codes:</b> <code>{len(stock_list)}</code>\n"
        f"👇 <i>Niche keyboard se koi bhi option chunein:</i>"
    )

def channel_mgr_ui(cfg, mode):
    is_act = (mode == "active")
    key = "active_channels" if is_act else "down_channels"
    ch_list = cfg.get(key, [])
    title = f"{CE['fire']} MAIN CHANNELS" if is_act else f"{CE['warn']} BACKUP CHANNELS"
    lines, rows = [], []
    for i, ch in enumerate(ch_list):
        lines.append(f"<b>{i+1}. {ch.get('name', 'Channel')}</b>\n   🆔 <code>{ch['id']}</code> | 🔗 {ch['link']}")
        mv = {"text": "⬇️ Backup Me Bheje", "callback_data": f"adm_mv_{mode}_{i}", "style": "primary"} if is_act else {"text": "⬆️ Main Me Bheje", "callback_data": f"adm_mv_{mode}_{i}", "style": "success"}
        dl = {"text": "🗑 Hataye", "callback_data": f"adm_del_{mode}_{i}", "style": "danger"}
        rows.append([mv, dl])
    rows.append([{"text": f"➕ NAYA {'MAIN' if is_act else 'BACKUP'} CHANNEL ADD KARE", "callback_data": f"adm_add_{mode}", "style": "success"}])
    body = "\n\n".join(lines) if lines else "<i>Abhi koi channel add nahi hai.</i>"
    return f"<b>{title}</b>\n━━━━━━━━━━━━━━━━━━━━━━━━━\n\n{body}", {"inline_keyboard": rows}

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
# SHARED UPDATE HANDLER (WORKS FOR BOTH MASTER & CLIENT CLONES)
# ==============================================================================
async def handle_common_update(token, cfg, users, stock, uname, adm_set, is_master, upd, clone_id=None):
    def get_u(uid, name="User"):
        suid = str(uid)
        if suid not in users:
            users[suid] = {
                "name": name, "bal": 0.0, "refs": 0, "ref_by": "", "ref_paid": False,
                "signup_paid": False, "last_bonus": "", "last_code": "",
                "payout_upi": "", "banned": False, "step": None, "pending_ch": None,
                "gate_photo_id": None, "gate_note_id": None
            }
            save_db()
        return users[suid]

    async def open_menu(cid, uid):
        u = get_u(uid)
        if cfg.get("premium_on", False):
            await send_msg(token, cid, "🎉 <b>Welcome! Neeche diye gaye button par click karke apna Gift Code Claim karein 👇</b>", premium_reply_kb(cfg))
            await send_premium_post(token, cid, cfg, get_pm_buttons(cfg)[0]["key"])
            return
        cur = cfg["currency"]
        sb_amt = float(cfg.get("signup_bonus", 10.0))
        if not u.get("signup_paid") and sb_amt > 0:
            u["signup_paid"] = True; u["bal"] += sb_amt; save_db()
            await send_msg(token, cid, f"{CE['gift']} <b>Welcome Gift!</b> +<b>{cur}{sb_amt:.2f}</b> Signup Bonus!")
        ref_b = float(cfg["refer_bonus"])
        ref_by = u.get("ref_by")
        if ref_by and not u.get("ref_paid") and ref_by in users:
            u["ref_paid"] = True; users[ref_by]["bal"] += ref_b; users[ref_by]["refs"] += 1; save_db()
            asyncio.create_task(send_msg(token, int(ref_by), f"{CE['star']} <b>New Referral!</b> +<b>{cur}{ref_b}</b>"))
        await send_msg(token, cid, f"{CE['rocket']} <b>Welcome To Refer Earn Bot!</b>\n\n<b>How to Earn ➔</b> <a href='{cfg['how_link']}'>[ CLICK HERE ]</a>", main_menu_kb())

    async def gate_or_menu(cid, uid, name):
        u = get_u(uid, name)
        asyncio.create_task(delete_msg(token, cid, u.get("gate_photo_id")))
        asyncio.create_task(delete_msg(token, cid, u.get("gate_note_id")))
        u["gate_photo_id"] = None; u["gate_note_id"] = None
        un_act = await get_unjoined_from(token, uid, cfg.get("active_channels", []))
        if un_act:
            await send_gate_card(token, cid, u, cfg, un_act, "")
        else:
            un_dwn = await get_unjoined_from(token, uid, cfg.get("down_channels", []))
            if un_dwn:
                await send_gate_card(token, cid, u, cfg, un_dwn, f"\n\n{CE['fire']} <b>FINAL STEP • BACKUP CHANNELS:</b>")
            else:
                save_db(); await open_menu(cid, uid); return
        save_db()

    if "message" in upd:
        msg = upd["message"]; cid = msg["chat"]["id"]; uid = msg["from"]["id"]
        name = msg["from"].get("first_name", "User")
        u = get_u(uid, name); step = u.get("step")

        if u.get("banned") and uid not in adm_set:
            await send_msg(token, cid, "🚫 <b>Aapko block kar diya gaya hai!</b>"); return
        if cfg.get("maint_mode") and uid not in adm_set:
            await send_msg(token, cid, "🔒 <b>Bot abhi maintenance me hai!</b>"); return

        if uid in adm_set and "photo" in msg:
            if step == "adm_photo":
                cfg["banner_img"] = msg["photo"][-1]["file_id"]; cfg["banner_on"] = True; u["step"] = None; save_db()
                await send_msg(token, cid, f"{CE['check']} <b>Nayi Banner Photo Lag Gayi!</b>", admin_bottom_kb(cfg, is_master)); return
            if step == "pm_photo":
                cfg["premium_img"] = msg["photo"][-1]["file_id"]; u["step"] = None; save_db()
                pt, pk = premium_setup_ui(cfg)
                await send_msg(token, cid, f"{CE['check']} <b>Premium Photo Set Ho Gayi!</b>\n\n{pt}", pk); return

        # --- DIRECT FORWARD PE CHANNEL AUTO-ADD (BINA BUTTON DABAYE) ---
        if uid in adm_set:
            f_id, f_title, f_uname = extract_forwarded_channel(msg)
            if f_id:
                mode = "down" if step == "adm_add_down" else "active"
                key = "down_channels" if mode == "down" else "active_channels"
                ch_list = cfg.setdefault(key, [])

                if any(int(c.get("id", 0)) == int(f_id) for c in ch_list):
                    u["step"] = None
                    save_db()
                    t, k = channel_mgr_ui(cfg, mode)
                    await send_msg(token, cid, f"⚠️ <b>Ye channel pehle se add hai:</b> {f_title}\n\n{t}", k)
                    return

                if f_uname:
                    ch_list.append({"name": f_title, "id": int(f_id), "link": f"https://t.me/{f_uname}"})
                    u["step"] = None
                    save_db()
                    t, k = channel_mgr_ui(cfg, mode)
                    await send_msg(token, cid, f"{CE['check']} <b>Channel Direct Add Ho Gaya!</b>\n📌 {f_title} (<code>{f_id}</code>)\n\n{t}", k)
                else:
                    u["pending_ch"] = {"mode": mode, "id": int(f_id), "name": f_title}
                    u["step"] = "adm_wait_ch_link"
                    save_db()
                    await send_msg(token, cid, f"{CE['check']} <b>{f_title}</b> (<code>{f_id}</code>)\n\n🔗 <b>Ye private channel hai — ab iska Join Link bhejein:</b>")
                return

        if "text" not in msg: return
        text = msg["text"].strip()
        rich_html = extract_html_with_custom_emojis(msg)

        if is_master:
            b = get_builder(uid, name)
            if text in DB["keys"]:
                DB["keys"].remove(text)
                b["unlocked"] = True; b["step"] = None; save_db()
                t, k = builder_setup_ui(uid)
                await send_msg(token, cid, t, k); return

            if b.get("unlocked"):
                if b.get("step") == "bld_token":
                    b["step"] = None
                    chk = await tg_api(text, "getMe", {})
                    if not chk.get("ok"):
                        save_db()
                        await send_msg(token, cid, "❌ <b>Invalid Bot Token!</b> @BotFather se sahi token bhejein:"); return
                    b["pending_token"] = text
                    b["pending_username"] = chk["result"].get("username", "Bot")
                    save_db()
                    t, k = builder_setup_ui(uid)
                    await send_msg(token, cid, f"{CE['check']} <b>Verified: @{b['pending_username']}</b>\n\n{t}", k); return
                if b.get("step") == "bld_admin":
                    b["step"] = None
                    if not text.isdigit():
                        save_db()
                        await send_msg(token, cid, "⚠️ <b>Sirf numeric Telegram ID bhejein:</b>"); return
                    b["pending_admin_id"] = text; save_db()
                    t, k = builder_setup_ui(uid)
                    await send_msg(token, cid, f"{CE['check']} <b>Admin ID Set: <code>{text}</code></b>\n\n{t}", k); return

        if uid in adm_set:
            if text in ("/admin", "⬅️ Wapas Settings Me Jaye"):
                u["step"] = None; save_db()
                await send_msg(token, cid, admin_summary_text(cfg, users, stock, f"@{uname}"), admin_bottom_kb(cfg, is_master)); return
            if text in ("👤 User Mode Dekhe", "/user"):
                u["step"] = None; save_db(); await gate_or_menu(cid, uid, name); return
            if text.startswith("👑 Premium Bot:"):
                cfg["premium_on"] = not cfg.get("premium_on", False); save_db()
                await send_msg(token, cid, f"👑 <b>Premium Bot ab {'ON 🟢' if cfg['premium_on'] else 'OFF 🔴'} hai!</b>", admin_bottom_kb(cfg, is_master)); return
            if text == "👑 Premium Setup":
                pt, pk = premium_setup_ui(cfg); await send_msg(token, cid, pt, pk); return
            if text.startswith("🖼 Photo:"):
                cfg["banner_on"] = not cfg.get("banner_on", True); save_db()
                await send_msg(token, cid, f"🖼 <b>Photo {'ON 🟢' if cfg['banner_on'] else 'OFF 🔴'}</b>", admin_bottom_kb(cfg, is_master)); return
            if text.startswith("💬 Niche Text:"):
                cfg["note_on"] = not cfg.get("note_on", True); save_db()
                await send_msg(token, cid, f"💬 <b>Niche Text {'ON 🟢' if cfg['note_on'] else 'OFF 🔴'}</b>", admin_bottom_kb(cfg, is_master)); return
            if text.startswith("🔒 Bot Lock:"):
                cfg["maint_mode"] = not cfg.get("maint_mode", False); save_db()
                await send_msg(token, cid, f"🔒 <b>Bot Lock {'ON 🔴' if cfg['maint_mode'] else 'OFF 🟢'}</b>", admin_bottom_kb(cfg, is_master)); return
            if text == "🎨 Photo Badle":
                u["step"] = "adm_photo"; save_db(); await send_msg(token, cid, "🎨 <b>NAYI BANNER PHOTO BHEJEIN:</b>"); return
            if text == "👁 Preview Dekhe":
                if cfg.get("premium_on", False):
                    await send_msg(token, cid, "👁 <b>(PREVIEW MODE — 6 Colorful Buttons Ready!)</b>", premium_reply_kb(cfg))
                    await send_premium_post(token, cid, cfg, get_pm_buttons(cfg)[0]["key"])
                else:
                    sample_ch = cfg.get("active_channels") or cfg.get("down_channels") or [{"name": "Sample", "link": "https://t.me/telegram"}]
                    await send_gate_card(token, cid, u, cfg, sample_ch, "\n\n👁 <i>(ADMIN PREVIEW)</i>")
                return
            if text == "📝 Main Text Badle":
                u["step"] = "adm_btext"; save_db(); await send_msg(token, cid, "📝 <b>NAYA MAIN MESSAGE BHEJEIN:</b>"); return
            if text == "💬 Niche Wala Text":
                u["step"] = "adm_ntext"; save_db(); await send_msg(token, cid, "💬 <b>NAYA NICHE WALA TEXT BHEJEIN:</b>"); return
            if text == "🔘 Join Button Name":
                u["step"] = "adm_jbtn"; save_db(); await send_msg(token, cid, "🔘 <b>JOIN BUTTON NAME BHEJEIN:</b>"); return
            if text == "✅ Continue Name":
                u["step"] = "adm_cbtn"; save_db(); await send_msg(token, cid, "✅ <b>CONTINUE BUTTON NAME BHEJEIN:</b>"); return
            if text.startswith("🟢 Main Channels"):
                t, k = channel_mgr_ui(cfg, "active"); await send_msg(token, cid, t, k); return
            if text.startswith("🔴 Backup Channels"):
                t, k = channel_mgr_ui(cfg, "down"); await send_msg(token, cid, t, k); return
            if text == "🎟 Gift Code Dale":
                u["step"] = "adm_stock"; save_db(); await send_msg(token, cid, "🎟 <b>GIFT CODES BHEJEIN:</b>"); return
            if text == "📢 Sabko Msg Bheje":
                u["step"] = "adm_bcast"; save_db(); await send_msg(token, cid, "📢 <b>BROADCAST MESSAGE BHEJEIN:</b>"); return
            if text == "📊 Total Users & Report":
                await send_msg(token, cid, f"👥 <b>Total Users:</b> <code>{len(users)}</code> | 🎟 <b>Codes:</b> <code>{len(stock)}</code>", admin_bottom_kb(cfg, is_master)); return
            if text == "👨‍💻 Admin Se Baat Kare":
                sup = DB.get("support_user", DEFAULT_SUPPORT_USER).lstrip("@")
                await send_msg(token, cid, f"👨‍💻 <b>SUPPORT:</b> @{sup}", {"inline_keyboard": [[{"text": f"💬 MESSAGE @{sup}", "url": f"https://t.me/{sup}", "style": "success"}]]}); return

            if is_master:
                if text in ("/backup", "☁️ Backup Save Kare"):
                    ok, info = await push_backup_to_dm()
                    await send_msg(token, cid, f"{'✅' if ok else '❌'} <b>{info}</b>", admin_bottom_kb(cfg, True)); return
                if text in ("/restore", "♻️ Backup Wapas Laye"):
                    ok, info = await restore_db_from_dm()
                    await send_msg(token, cid, f"{'✅' if ok else '❌'} <b>{info}</b>", admin_bottom_kb(cfg, True)); return
                if text in ("/genkey", "🔑 Naya Client Code"):
                    nk = "KING-" + "".join(random.choices(string.ascii_uppercase + string.digits, k=6))
                    DB["keys"].append(nk); save_db()
                    await send_msg(token, cid, f"{CE['crown']} <b>CLIENT CODE:</b>\n<code>{nk}</code>", admin_bottom_kb(cfg, True)); return
                if text.startswith("🤖 Sabhi Client Bots"):
                    lines = [f"{'🟢' if co.get('active', True) else '⏸'} <b>@{co.get('username')}</b> | Users: <code>{len(co['users'])}</code>" for co in DB["clones"].values()]
                    await send_msg(token, cid, "<b>🤖 CLIENT BOTS:</b>\n\n" + ("\n".join(lines) or "None"), admin_bottom_kb(cfg, True)); return
                if text == "👨‍💻 Support ID Badle":
                    u["step"] = "mstr_setsup"; save_db(); await send_msg(token, cid, "👨‍💻 <b>NAYA SUPPORT USERNAME BHEJEIN:</b>"); return

            if step == "pm_cap":
                cfg["premium_caption"] = rich_html; u["step"] = None; save_db()
                pt, pk = premium_setup_ui(cfg)
                await send_msg(token, cid, f"{CE['check']} <b>Premium Caption Updated!</b>\n\n{pt}", pk); return
            if step == "pm_master_url":
                cfg["premium_master_url"] = text.strip(); u["step"] = None; save_db()
                pt, pk = premium_setup_ui(cfg)
                await send_msg(token, cid, f"{CE['check']} <b>Master Claim Link Updated!</b>\n\n{pt}", pk); return
            if step == "pm_claim_txt":
                cfg["pm_claim_txt"] = text; u["step"] = None; save_db()
                pt, pk = premium_setup_ui(cfg)
                await send_msg(token, cid, f"{CE['check']} <b>Claim Button Name Updated!</b>\n\n{pt}", pk); return
            if step == "pm_edit_btn":
                u["step"] = None
                parts = [x.strip() for x in text.split("|")]
                if len(parts) >= 3:
                    k, new_name, new_url = parts[0].lower(), parts[1], parts[2]
                    new_style = parts[3].lower() if len(parts) >= 4 and parts[3].lower() in ("primary", "danger", "success") else None
                    btns = get_pm_buttons(cfg)
                    found = False
                    for b in btns:
                        if b["key"] == k:
                            b["text"] = new_name; b["url"] = new_url
                            if new_style: b["style"] = new_style
                            found = True; break
                    if found:
                        cfg["premium_buttons"] = btns; save_db()
                        pt, pk = premium_setup_ui(cfg)
                        await send_msg(token, cid, f"{CE['check']} <b>{k.upper()} Button Updated!</b>\n\n{pt}", pk); return
                await send_msg(token, cid, "⚠️ Format:\n<code>91club | 91 Club VIP 🎁 | https://... | danger</code>", admin_bottom_kb(cfg, is_master)); return
            if step == "mstr_setsup":
                DB["support_user"] = text.lstrip("@").strip(); u["step"] = None; save_db()
                await send_msg(token, cid, f"{CE['check']} <b>Support ID Updated:</b> @{DB['support_user']}", admin_bottom_kb(cfg, True)); return
            if step == "adm_btext":
                cfg["banner_text"] = rich_html; u["step"] = None; save_db()
                await send_msg(token, cid, f"{CE['check']} <b>Main Text Updated!</b>", admin_bottom_kb(cfg, is_master)); return
            if step == "adm_ntext":
                cfg["note_text"] = rich_html; u["step"] = None; save_db()
                await send_msg(token, cid, f"{CE['check']} <b>Niche Text Updated!</b>", admin_bottom_kb(cfg, is_master)); return
            if step == "adm_jbtn":
                cfg["join_btn_text"] = text; u["step"] = None; save_db()
                await send_msg(token, cid, f"{CE['check']} <b>Join Button Updated!</b>", admin_bottom_kb(cfg, is_master)); return
            if step == "adm_cbtn":
                cfg["cont_btn_text"] = text; u["step"] = None; save_db()
                await send_msg(token, cid, f"{CE['check']} <b>Continue Button Updated!</b>", admin_bottom_kb(cfg, is_master)); return
            if step == "adm_wait_ch_link":
                pch = u.get("pending_ch")
                if pch and text.startswith("http"):
                    mode = pch["mode"]; key = "active_channels" if mode == "active" else "down_channels"
                    cfg.setdefault(key, []).append({"name": pch["name"], "id": pch["id"], "link": text})
                    u["pending_ch"] = None; u["step"] = None; save_db()
                    t, k = channel_mgr_ui(cfg, mode)
                    await send_msg(token, cid, f"{CE['check']} <b>Channel Added!</b>\n\n{t}", k)
                else:
                    await send_msg(token, cid, "⚠️ <b>Sahi Link bhejein!</b>")
                return
            if step == "adm_stock":
                u["step"] = None; codes = [x.strip() for x in text.split() if x.strip()]
                stock.extend(codes); save_db()
                await send_msg(token, cid, f"{CE['check']} <b>{len(codes)} Codes Added!</b>", admin_bottom_kb(cfg, is_master)); return
            if step == "adm_bcast":
                u["step"] = None; sent = 0
                for t_uid in list(users.keys()):
                    r = await send_msg(token, int(t_uid), rich_html)
                    if r.get("ok"): sent += 1
                    await asyncio.sleep(0.05)
                await send_msg(token, cid, f"📢 <b>Sent to {sent} users!</b>", admin_bottom_kb(cfg, is_master)); return

        if text.startswith("/start"):
            u["step"] = None
            parts = text.split(" ", 1)
            if len(parts) > 1 and parts[1].isdigit() and parts[1] != str(uid) and not u.get("ref_by"):
                if parts[1] in users: u["ref_by"] = parts[1]; save_db()
            if uid in adm_set and not is_master:
                await send_msg(token, cid, admin_summary_text(cfg, users, stock, f"@{uname}"), admin_bottom_kb(cfg, False)); return
            await gate_or_menu(cid, uid, name); return

        pm_btn = find_pm_btn_by_text(cfg, text)
        if pm_btn:
            await send_premium_post(token, cid, cfg, pm_btn["key"]); return

        await gate_or_menu(cid, uid, name)

    elif "callback_query" in upd:
        cb = upd["callback_query"]; cid = cb["message"]["chat"]["id"]; mid = cb["message"]["message_id"]
        uid = cb["from"]["id"]; name = cb["from"].get("first_name", "User"); data = cb["data"]
        asyncio.create_task(tg_api(token, "answerCallbackQuery", {"callback_query_id": cb["id"]}))
        if data == "verify_joined":
            await gate_or_menu(cid, uid, name); return

        if is_master:
            b = get_builder(uid, name)
            if b.get("unlocked"):
                if data == "bld_set_token":
                    b["step"] = "bld_token"; save_db()
                    await tg_api(token, "editMessageText", {"chat_id": cid, "message_id": mid, "text": "🤖 <b>@BotFather se apna Bot Token bhejein:</b>", "parse_mode": "HTML"}); return
                if data == "bld_set_admin":
                    b["step"] = "bld_admin"; save_db()
                    await tg_api(token, "editMessageText", {"chat_id": cid, "message_id": mid, "text": f"🆔 <b>Apna Admin Numeric ID bhejein:</b> (Aapki ID: <code>{uid}</code>)", "parse_mode": "HTML"}); return
                if data in ("bld_type_old", "bld_type_premium"):
                    b["bot_type"] = "premium" if data == "bld_type_premium" else "old"; save_db()
                    t, k = builder_setup_ui(uid)
                    await tg_api(token, "editMessageText", {"chat_id": cid, "message_id": mid, "text": t, "parse_mode": "HTML", "reply_markup": k}); return
                if data == "bld_launch":
                    tok, adm, uname_c = b.get("pending_token"), b.get("pending_admin_id"), b.get("pending_username")
                    if not tok or not adm: return
                    is_prem = (b.get("bot_type") == "premium")
                    clone_id_new = tok.split(":")[0]
                    new_cfg = merge_cfg({"premium_on": is_prem})
                    DB["clones"][clone_id_new] = {
                        "token": tok, "username": uname_c, "admin_id": int(adm),
                        "owner_uid": uid, "active": True,
                        "config": new_cfg, "users": {}, "stock": []
                    }
                    b["unlocked"] = False; b["pending_token"] = ""; b["pending_admin_id"] = ""; b["bot_type"] = "old"
                    save_db(); start_clone_task(clone_id_new)
                    mode_lbl = "👑 Premium Bot (6 Color Buttons)" if is_prem else "🤖 Purana Bot (Refer & Earn)"
                    await tg_api(token, "editMessageText", {
                        "chat_id": cid, "message_id": mid,
                        "text": f"{CE['crown']} <b>BOT LIVE HO GAYA!</b>\n🤖 @{uname_c}\n🆔 Admin: <code>{adm}</code>\n🎯 Type: <b>{mode_lbl}</b>",
                        "parse_mode": "HTML",
                        "reply_markup": {"inline_keyboard": [[{"text": f"🚀 OPEN @{uname_c}", "url": f"https://t.me/{uname_c}", "style": "success"}]]}
                    }); return

        if uid not in adm_set: return
        u = get_u(uid, name)

        if data == "pm_photo":
            u["step"] = "pm_photo"; save_db()
            await send_msg(token, cid, "🖼 <b>Premium Bot ke liye nayi Banner Photo bhejein:</b>")
        elif data == "pm_cap":
            u["step"] = "pm_cap"; save_db()
            await send_msg(token, cid, "📝 <b>Premium Bot ka naya Caption text bhejein:</b>\n<i>(Telegram hyperlink text_link, bold, custom emoji ya HTML &lt;a href=&quot;...&quot;&gt; sab support hai!)</i>")
        elif data == "pm_master_url":
            u["step"] = "pm_master_url"; save_db()
            await send_msg(token, cid, "🔗 <b>Naya Claim Link bhejein (Channel link ya Game link):</b>\nExample: <code>https://t.me/+xxxx</code>")
        elif data == "pm_claim_txt":
            u["step"] = "pm_claim_txt"; save_db()
            await send_msg(token, cid, "🎯 <b>Claim Button ka naya naam bhejein:</b>\nExample: <code>🎁 Claim code</code>")
        elif data == "pm_edit_btn":
            u["step"] = "pm_edit_btn"; save_db()
            keys_str = ", ".join(b["key"] for b in get_pm_buttons(cfg))
            await send_msg(token, cid,
                "🎨 <b>BUTTON CHANGE FORMAT:</b>\n"
                "<code>key | Naya Naam | https://newlink | color</code>\n\n"
                "<b>Color:</b> <code>primary</code> (Blue 🟦), <code>danger</code> (Red 🟥), <code>success</code> (Green 🟩)\n"
                f"<b>Keys:</b> <code>{keys_str}</code>\n\n"
                "<b>Example:</b>\n<code>91club | 91 Club VIP 🎁 | https://91club.com | danger</code>"
            )
        elif data == "pm_prev":
            await send_msg(token, cid, "👁 <b>(PREVIEW MODE — 6 Colorful Buttons Ready!)</b>", premium_reply_kb(cfg))
            await send_premium_post(token, cid, cfg, get_pm_buttons(cfg)[0]["key"])
        elif data == "adm_add_active":
            u["step"] = "adm_add_active"; save_db()
            await send_msg(token, cid, "🟢 <b>Main channel ka koi post yahan forward karein!</b>")
        elif data == "adm_add_down":
            u["step"] = "adm_add_down"; save_db()
            await send_msg(token, cid, "🔴 <b>Backup channel ka koi post yahan forward karein!</b>")
        elif data.startswith("adm_mv_"):
            _, _, mode, idx_s = data.split("_"); idx = int(idx_s)
            sk = "active_channels" if mode == "active" else "down_channels"
            dk = "down_channels" if mode == "active" else "active_channels"
            if idx < len(cfg.get(sk, [])): cfg.setdefault(dk, []).append(cfg[sk].pop(idx)); save_db()
            t, k = channel_mgr_ui(cfg, mode)
            await tg_api(token, "editMessageText", {"chat_id": cid, "message_id": mid, "text": t, "parse_mode": "HTML", "reply_markup": k})
        elif data.startswith("adm_del_"):
            _, _, mode, idx_s = data.split("_"); idx = int(idx_s)
            k_name = "active_channels" if mode == "active" else "down_channels"
            if idx < len(cfg.get(k_name, [])): cfg[k_name].pop(idx); save_db()
            t, k = channel_mgr_ui(cfg, mode)
            await tg_api(token, "editMessageText", {"chat_id": cid, "message_id": mid, "text": t, "parse_mode": "HTML", "reply_markup": k})

async def run_clone_worker(clone_id):
    offset = 0
    while clone_id in DB["clones"] and DB["clones"][clone_id].get("active", True):
        c = DB["clones"][clone_id]
        try:
            res = await tg_api(c["token"], "getUpdates", {"offset": offset, "timeout": 25})
            if not res.get("ok"): await asyncio.sleep(5); continue
            for upd in res.get("result", []):
                offset = upd["update_id"] + 1
                asyncio.create_task(handle_common_update(c["token"], c["config"], c["users"], c["stock"], c.get("username", "Bot"), {int(c["admin_id"]), MASTER_ADMIN_ID}, False, upd, clone_id))
        except asyncio.CancelledError: break
        except Exception: await asyncio.sleep(3)

def start_clone_task(clone_id):
    if clone_id in RUNNING_TASKS and not RUNNING_TASKS[clone_id].done(): return
    RUNNING_TASKS[clone_id] = asyncio.create_task(run_clone_worker(clone_id))

async def poll_master():
    for cid_key, cdata in DB["clones"].items():
        if cdata.get("active", True): start_clone_task(cid_key)
    me = await tg_api(MASTER_BOT_TOKEN, "getMe", {})
    master_uname = me.get("result", {}).get("username", "Bot") if me.get("ok") else "Bot"
    offset = 0
    while True:
        try:
            res = await tg_api(MASTER_BOT_TOKEN, "getUpdates", {"offset": offset, "timeout": 30})
            for upd in res.get("result", []):
                offset = upd["update_id"] + 1
                asyncio.create_task(handle_common_update(MASTER_BOT_TOKEN, DB["master_cfg"], DB["master_users"], DB["master_stock"], master_uname, {MASTER_ADMIN_ID}, True, upd))
        except Exception: await asyncio.sleep(3)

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


