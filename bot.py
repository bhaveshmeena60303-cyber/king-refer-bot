import os, json, time, random, string, asyncio
from datetime import datetime, timezone, timedelta
from aiohttp import web, ClientSession, FormData

MASTER_BOT_TOKEN = os.environ.get("BOT_TOKEN", "YOUR_MASTER_BOT_TOKEN").strip()
MASTER_ADMIN_ID = int(os.environ.get("ADMIN_ID", "8853022207"))
PING_URL = os.environ.get("PING_URL", os.environ.get("RENDER_EXTERNAL_URL", "")).strip()
DEFAULT_SUPPORT_USER = os.environ.get("SUPPORT_USER", "Amit_tricks").lstrip("@").strip()

# Backup ab seedhe aapke aur bot ke DM chat (MASTER_ADMIN_ID) me hoga — koi alag channel nahi chahiye!
BACKUP_CHAT_ID = MASTER_ADMIN_ID

IST = timezone(timedelta(hours=5, minutes=30))
DB_FILE = "factory_bots_db.json"
START_TIME = time.time()

DEFAULT_BOT_CFG = {
    "banner_img": "https://images.unsplash.com/photo-1614680376593-902f74cf0d41?q=80&w=1200&auto=format&fit=crop",
    "banner_text": (
        "🎁 <b>Yono777 Jurassic Voucher Coming</b> 😱😱😱\n\n"
        "🎁 <b>Code Time - Now</b>\n\n"
        "📢 <b>Fasttt Join All Channel For Jurassic Voucher Code</b> 👇👇👇\n\n"
        "⚠️ <b>All Channel Joined Krke Continue Dabao Apko Main Menu Mil Jaega</b>"
    ),
    "note_text": "💎 <b>Join The Above Channel To Earn More Money</b>",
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
# DIRECT DM BACKUP & RESTORE (Seedhe Bot ke DM me Pin aur Restore)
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
# PARALLEL CHANNEL CHECK & PREMIUM GRID BUILDER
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
            [{"text": "💰 Balance"}, {"text": "🌔 Refer Earn"}],
            [{"text": "🎁 Daily Bonus"}, {"text": "🎟 Claim Gift Code"}],
            [{"text": "💸 Withdraw"}, {"text": "🏦 Payout Method"}]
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
        row.append({"text": j_txt, "url": ch["link"], "style": "primary"})
        if len(row) == cols:
            btns.append(row)
            row = []
    if row:
        btns.append(row)
    btns.append([{"text": c_txt, "callback_data": "verify_joined", "style": "success"}])
    return {"inline_keyboard": btns}

def bot_use_guide_text(bot_uname):
    return (
        f"📖 <b>BOT USE GUIDE • @{bot_uname}</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        f"1️⃣ <b>Channel Force-Join Kaise Lagayein?</b>\n"
        f"   • Pehle apne bot <b>@{bot_uname}</b> ko apne channel me <b>Admin</b> banayein.\n"
        f"   • Phir <b>🟢 ACTIVE</b> (jo pehle dikhega) ya <b>🔴 DOWN</b> (jo baad me dikhega) par click karein aur channel ka koi bhi ek <b>post forward</b> kar dein.\n\n"
        f"2️⃣ <b>Banner Photo, Text &amp; Buttons:</b>\n"
        f"   • <b>🖼 BANNER IMG</b> se photo ON/OFF karein aur <b>🎨 CHANGE PHOTO</b> se naya poster lagayein.\n"
        f"   • <b>📝 BANNER TEXT</b>, <b>🔘 JOIN BTN</b> aur <b>✅ CONTINUE BTN</b> se apni marzi ka text likhein.\n"
        f"   • <b>📐 GRID: 1/2/3</b> se decide karein ki ek line me kitne Join button dikhenge.\n\n"
        f"3️⃣ <b>Bonus, Refer &amp; Gift Codes:</b>\n"
        f"   • <b>💰 RATES</b> se Signup Bonus, Daily Bonus, Per Refer aur Min Withdraw set karein.\n"
        f"   • <b>🎟 ADD STOCK</b> me gift codes dalein—users <i>Claim Gift Code</i> button se roz 1 code le sakenge.\n\n"
        f"4️⃣ <b>User View Kaise Check Karein?</b>\n"
        f"   • <b>👁 PREVIEW GATE</b> dabayein ya chat me <b>/user</b> likhein (wapas panel ke liye <b>/admin</b> bhejein)."
    )

def admin_dashboard_ui(cfg, users_dict, stock_list, title_tag, is_master=False):
    act_cnt = len(cfg.get("active_channels", []))
    dwn_cnt = len(cfg.get("down_channels", []))
    cols = int(cfg.get("btn_cols", 2))
    img_st = "ON 🟢" if cfg.get("banner_on", True) else "OFF 🔴"
    note_st = "ON 🟢" if cfg.get("note_on", True) else "OFF 🔴"
    mnt_st = "ON 🔴" if cfg.get("maint_mode", False) else "OFF 🟢"
    sup_user = DB.get("support_user", DEFAULT_SUPPORT_USER).lstrip("@")

    txt = (
        f"👑 <b>{title_tag} • VIP CONTROL STUDIO</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"🖼 <b>Banner Img:</b> <code>{img_st}</code>  |  💬 <b>Bottom Note:</b> <code>{note_st}</code>\n"
        f"📐 <b>Button Grid:</b> <code>{cols} / Line</code>  |  🔧 <b>Maint Mode:</b> <code>{mnt_st}</code>\n"
        f"🟢 <b>Active Ch:</b> <code>{act_cnt}</code>  |  🔴 <b>Down Ch:</b> <code>{dwn_cnt}</code>\n"
        f"👥 <b>Total Users:</b> <code>{len(users_dict)}</code>  |  🎟 <b>Code Stock:</b> <code>{len(stock_list)}</code>\n"
        f"🎁 <b>Signup:</b> <code>{cfg['currency']}{cfg.get('signup_bonus', 10.0)}</code> | "
        f"☀️ <b>Daily:</b> <code>{cfg['currency']}{cfg['daily_bonus']}</code> | "
        f"👥 <b>Refer:</b> <code>{cfg['currency']}{cfg['refer_bonus']}</code> | "
        f"💸 <b>Min WD:</b> <code>{cfg['currency']}{cfg['min_withdraw']}</code>"
    )
    rows = [
        [
            {"text": f"🖼 BANNER IMG: {img_st}", "callback_data": "adm_tog_banner", "style": "success" if cfg.get("banner_on", True) else "danger"},
            {"text": f"💬 BOTTOM NOTE: {note_st}", "callback_data": "adm_tog_note", "style": "success" if cfg.get("note_on", True) else "danger"}
        ],
        [
            {"text": "🎨 CHANGE BANNER PHOTO", "callback_data": "adm_photo", "style": "primary"},
            {"text": "👁 PREVIEW GATE", "callback_data": "adm_preview", "style": "success"}
        ],
        [
            {"text": "📝 BANNER TEXT", "callback_data": "adm_btext", "style": "primary"},
            {"text": "💬 BOTTOM TEXT", "callback_data": "adm_ntext", "style": "primary"}
        ],
        [
            {"text": "🔘 JOIN BTN TEXT", "callback_data": "adm_jbtn", "style": "primary"},
            {"text": "✅ CONTINUE BTN", "callback_data": "adm_cbtn", "style": "success"}
        ],
        [
            {"text": f"🟢 ACTIVE CHANNELS ({act_cnt})", "callback_data": "adm_act_list", "style": "success"},
            {"text": f"🔴 DOWN CHANNELS ({dwn_cnt})", "callback_data": "adm_dwn_list", "style": "danger"}
        ],
        [
            {"text": f"📐 GRID: {cols} / LINE", "callback_data": "adm_cols_menu", "style": "primary"},
            {"text": f"🔧 MAINT: {mnt_st}", "callback_data": "adm_tog_maint", "style": "danger" if cfg.get("maint_mode") else "success"}
        ],
        [
            {"text": "💰 RATES & BONUS", "callback_data": "adm_rates", "style": "primary"},
            {"text": "🔗 HOW TO EARN LINK", "callback_data": "adm_hlink", "style": "primary"}
        ],
        [
            {"text": "📊 STATS & TOP REF", "callback_data": "adm_stats", "style": "success"},
            {"text": "👤 USER MANAGER", "callback_data": "adm_usrmgr", "style": "primary"}
        ],
        [
            {"text": "🎟 ADD GIFT STOCK", "callback_data": "adm_stock", "style": "success"},
            {"text": "📢 BROADCAST ALL", "callback_data": "adm_bcast", "style": "danger"}
        ],
        [
            {"text": "📖 BOT USE", "callback_data": "adm_bot_use", "style": "primary"},
            {"text": "👨‍💻 CONNECT ADMIN", "url": f"https://t.me/{sup_user}", "style": "success"}
        ]
    ]
    if is_master:
        rows.append([
            {"text": "🔑 GEN CLIENT CODE", "callback_data": "mstr_genkey", "style": "success"},
            {"text": f"🤖 CLIENT BOTS ({len(DB['clones'])})", "callback_data": "mstr_clones", "style": "primary"}
        ])
        rows.append([
            {"text": "☁️ BACKUP NOW (DM PIN)", "callback_data": "mstr_backup_now", "style": "success"},
            {"text": "♻️ RESTORE NOW", "callback_data": "mstr_restore_now", "style": "primary"}
        ])
        rows.append([
            {"text": f"👨‍💻 SET SUPPORT (@{sup_user})", "callback_data": "mstr_setsup", "style": "primary"}
        ])
    return txt, {"inline_keyboard": rows}

def channel_mgr_ui(cfg, mode):
    is_act = (mode == "active")
    key = "active_channels" if is_act else "down_channels"
    ch_list = cfg.get(key, [])
    title = "🟢 PART 1 • ACTIVE CHANNELS" if is_act else "🔴 PART 2 • DOWN / BACKUP CHANNELS"
    lines, rows = [], []
    for i, ch in enumerate(ch_list):
        lines.append(f"<b>{i+1}. {ch.get('name', 'Channel')}</b>\n   🆔 <code>{ch['id']}</code> | 🔗 {ch['link']}")
        mv = {"text": "⬇️ To Down", "callback_data": f"adm_mv_{mode}_{i}", "style": "primary"} if is_act else {"text": "⬆️ To Active", "callback_data": f"adm_mv_{mode}_{i}", "style": "success"}
        dl = {"text": "🗑 Delete", "callback_data": f"adm_del_{mode}_{i}", "style": "danger"}
        rows.append([mv, dl])
    rows.append([{"text": f"➕ ADD {'ACTIVE' if is_act else 'DOWN'} CHANNEL", "callback_data": f"adm_add_{mode}", "style": "success"}])
    rows.append([{"text": "⬅️ BACK TO ADMIN", "callback_data": "adm_home", "style": "primary"}])
    body = "\n\n".join(lines) if lines else "<i>Abhi koi channel add nahi hai.</i>"
    return f"<b>{title}</b>\n━━━━━━━━━━━━━━━━━━━━━━━━━\n\n{body}", {"inline_keyboard": rows}

def user_mgr_ui():
    kb = {"inline_keyboard": [
        [{"text": "🚫 BAN USER", "callback_data": "adm_uban", "style": "danger"},
         {"text": "✅ UNBAN USER", "callback_data": "adm_uunban", "style": "success"}],
        [{"text": "➕ ADD BALANCE", "callback_data": "adm_uaddbal", "style": "success"},
         {"text": "➖ CUT BALANCE", "callback_data": "adm_ucutbal", "style": "danger"}],
        [{"text": "🔄 RESET ALL BALANCES", "callback_data": "adm_resetall", "style": "danger"}],
        [{"text": "⬅️ BACK TO ADMIN", "callback_data": "adm_home", "style": "primary"}]
    ]}
    return "👤 <b>VIP USER MANAGER</b>\n━━━━━━━━━━━━━━━━━━━━━━━━━\n\nNiche se koi bhi action chunein:", kb

def build_stats_report(cfg, users_dict, stock_list, title_tag):
    cur = cfg["currency"]
    total_u = len(users_dict)
    total_bal = sum(float(u.get("bal", 0)) for u in users_dict.values())
    banned_cnt = sum(1 for u in users_dict.values() if u.get("banned"))
    sorted_u = sorted(users_dict.items(), key=lambda x: int(x[1].get("refs", 0)), reverse=True)[:5]
    top_lines = []
    for idx, (uid_k, u_obj) in enumerate(sorted_u, 1):
        if int(u_obj.get("refs", 0)) > 0:
            top_lines.append(f"<b>{idx}.</b> {u_obj.get('name', 'User')} (<code>{uid_k}</code>) — <b>{u_obj['refs']} Refs</b>")
    top_str = "\n".join(top_lines) if top_lines else "<i>Abhi koi referral record nahi hai.</i>"
    return (
        f"📊 <b>{title_tag} • LIVE ANALYTICS</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"👥 <b>Total Users:</b> <code>{total_u}</code> (🚫 Banned: <code>{banned_cnt}</code>)\n"
        f"💰 <b>Total Wallet Liability:</b> <code>{cur}{total_bal:.2f}</code>\n"
        f"🎟 <b>Remaining Gift Stock:</b> <code>{len(stock_list)}</code>\n\n"
        f"🏆 <b>TOP 5 REFERRERS:</b>\n{top_str}"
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
        await send_msg(token, cid, f"🎁 <b>Welcome Gift!</b> Aapko <b>{cur}{sb_amt:.2f}</b> Signup Bonus mila hai!")

    ref_b = float(cfg["refer_bonus"])
    ref_by = u.get("ref_by")
    if ref_by and not u.get("ref_paid") and ref_by in c["users"]:
        u["ref_paid"] = True
        c["users"][ref_by]["bal"] += ref_b
        c["users"][ref_by]["refs"] += 1
        save_db()
        asyncio.create_task(send_msg(token, int(ref_by), f"🎉 <b>New Referral Joined!</b>\n+<b>{cur}{ref_b}</b> added to your balance!"))

    txt = f"💫 <b>Welcome To Refer Earn Bot!</b>\n\n<b>How to Earn ➔</b> <a href='{cfg['how_link']}'>[ CLICK HERE ]</a>"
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
            target, tag = unjoined_dwn, "\n\n🔥 <b>FINAL STEP • BACKUP CHANNELS:</b>"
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
            await send_msg(token, cid, "🚫 <b>You are banned from using this bot!</b>")
            return

        if cfg.get("maint_mode") and uid not in admins:
            await send_msg(token, cid, "🔧 <b>Bot is currently under maintenance!</b>\nKuch der baad dobara try karein.")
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
                    await send_msg(token, cid, f"✅ <b>Public Channel Auto-Added!</b>\n📌 {f_title} (<code>{f_id}</code>)\n\n{t}", k)
                else:
                    u["pending_ch"] = {"mode": mode, "id": int(f_id), "name": f_title}
                    u["step"] = "adm_wait_ch_link"
                    save_db()
                    await send_msg(
                        token, cid,
                        f"✅ <b>Channel Detected:</b> {f_title}\n🆔 <b>ID:</b> <code>{f_id}</code>\n\n"
                        f"🔗 <b>Ab is channel ka Invite Link bhejein</b> (e.g. <code>https://t.me/+xxxx</code>):"
                    )
                return

        if "photo" in msg and uid in admins and step == "adm_photo":
            cfg["banner_img"] = msg["photo"][-1]["file_id"]
            cfg["banner_on"] = True
            u["step"] = None
            save_db()
            t, k = admin_dashboard_ui(cfg, c["users"], c["stock"], f"@{c.get('username')}")
            await send_msg(token, cid, f"✅ <b>Banner Photo Updated!</b>\n\n{t}", k)
            return

        if "text" not in msg:
            return
        text = msg["text"]

        if text == "/ping":
            t0 = time.time()
            m = await send_msg(token, cid, "🏓 <b>Pinging...</b>")
            ms = int((time.time() - t0) * 1000)
            if m.get("ok"):
                await tg_api(token, "editMessageText", {
                    "chat_id": cid,
                    "message_id": m["result"]["message_id"],
                    "text": f"🏓 <b>PONG!</b>\n⚡ <b>Speed:</b> <code>{ms}ms</code>\n⏱ <b>Uptime:</b> <code>{format_uptime()}</code>",
                    "parse_mode": "HTML"
                })
            return

        if uid in admins:
            if text == "/admin":
                u["step"] = None
                save_db()
                t, k = admin_dashboard_ui(cfg, c["users"], c["stock"], f"@{c.get('username')}")
                await send_msg(token, cid, t, k)
                return
            if step == "adm_uban":
                u["step"] = None
                tid = text.strip()
                if tid in c["users"]:
                    c["users"][tid]["banned"] = True
                    save_db()
                    await send_msg(token, cid, f"🚫 <b>User <code>{tid}</code> Banned!</b>")
                else:
                    await send_msg(token, cid, "⚠️ User ID not found!")
                return
            if step == "adm_uunban":
                u["step"] = None
                tid = text.strip()
                if tid in c["users"]:
                    c["users"][tid]["banned"] = False
                    save_db()
                    await send_msg(token, cid, f"✅ <b>User <code>{tid}</code> Unbanned!</b>")
                else:
                    await send_msg(token, cid, "⚠️ User ID not found!")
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
                        await send_msg(token, cid, f"✅ <b>Updated Balance for <code>{parts[0]}</code>:</b> <code>{cfg['currency']}{c['users'][parts[0]]['bal']:.2f}</code>")
                    except ValueError:
                        await send_msg(token, cid, "⚠️ Invalid amount!")
                else:
                    await send_msg(token, cid, "⚠️ Format: <code>UserID | Amount</code>")
                return
            if step == "adm_jbtn":
                cfg["join_btn_text"] = text.strip()
                u["step"] = None
                save_db()
                t, k = admin_dashboard_ui(cfg, c["users"], c["stock"], f"@{c.get('username')}")
                await send_msg(token, cid, f"✅ <b>Join Button Text Updated:</b> <code>{cfg['join_btn_text']}</code>\n\n{t}", k)
                return
            if step == "adm_cbtn":
                cfg["cont_btn_text"] = text.strip()
                u["step"] = None
                save_db()
                t, k = admin_dashboard_ui(cfg, c["users"], c["stock"], f"@{c.get('username')}")
                await send_msg(token, cid, f"✅ <b>Continue Button Text Updated:</b> <code>{cfg['cont_btn_text']}</code>\n\n{t}", k)
                return
            if step == "adm_wait_ch_link":
                pch = u.get("pending_ch")
                if pch and text.strip().startswith("http"):
                    mode = pch["mode"]
                    key = "active_channels" if mode == "active" else "down_channels"
                    cfg.setdefault(key, []).append({"name": pch["name"], "id": pch["id"], "link": text.strip()})
                    u["pending_ch"] = None
                    u["step"] = None
                    save_db()
                    t, k = channel_mgr_ui(cfg, mode)
                    await send_msg(token, cid, f"✅ <b>Channel Added!</b>\n\n{t}", k)
                else:
                    await send_msg(token, cid, "⚠️ <b>Valid Invite Link bhejein</b> (jo <code>https://t.me/...</code> se shuru ho):")
                return
            if step == "adm_btext":
                cfg["banner_text"] = text
                u["step"] = None
                save_db()
                t, k = admin_dashboard_ui(cfg, c["users"], c["stock"], f"@{c.get('username')}")
                await send_msg(token, cid, f"✅ <b>Banner Text Updated!</b>\n\n{t}", k)
                return
            if step == "adm_ntext":
                cfg["note_text"] = text
                u["step"] = None
                save_db()
                t, k = admin_dashboard_ui(cfg, c["users"], c["stock"], f"@{c.get('username')}")
                await send_msg(token, cid, f"✅ <b>Bottom Text Updated!</b>\n\n{t}", k)
                return
            if step == "adm_hlink":
                cfg["how_link"] = text.strip()
                u["step"] = None
                save_db()
                t, k = admin_dashboard_ui(cfg, c["users"], c["stock"], f"@{c.get('username')}")
                await send_msg(token, cid, f"✅ <b>Link Updated!</b>\n\n{t}", k)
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
                t, k = admin_dashboard_ui(cfg, c["users"], c["stock"], f"@{c.get('username')}")
                await send_msg(token, cid, f"✅ <b>Rates &amp; Bonus Updated!</b>\n\n{t}", k)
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
                    except Exception as e:
                        await send_msg(token, cid, f"❌ <b>Error:</b> <code>{e}</code>")
                        return
                else:
                    await send_msg(token, cid, "⚠️ Channel ka koi <b>post forward</b> karein ya manual format bhejein:\n<code>Channel Name | -1001234567890 | https://t.me/+xxxx</code>")
                    return
                t, k = channel_mgr_ui(cfg, mode)
                await send_msg(token, cid, f"✅ <b>Channel Added!</b>\n\n{t}", k)
                return
            if step == "adm_stock":
                u["step"] = None
                codes = [x.strip() for x in text.split() if x.strip()]
                c["stock"].extend(codes)
                save_db()
                t, k = admin_dashboard_ui(cfg, c["users"], c["stock"], f"@{c.get('username')}")
                await send_msg(token, cid, f"✅ Added <b>{len(codes)}</b> codes!\n\n{t}", k)
                return
            if step == "adm_bcast":
                u["step"] = None
                sent = 0
                for t_uid in list(c["users"].keys()):
                    r = await send_msg(token, int(t_uid), text)
                    if r.get("ok"):
                        sent += 1
                    await asyncio.sleep(0.05)
                t, k = admin_dashboard_ui(cfg, c["users"], c["stock"], f"@{c.get('username')}")
                await send_msg(token, cid, f"📢 <b>Broadcast Sent to {sent} Users!</b>\n\n{t}", k)
                return

        if text.startswith("/start"):
            u["step"] = None
            parts = text.split(" ", 1)
            if len(parts) > 1 and parts[1].isdigit() and parts[1] != str(uid) and not u.get("ref_by"):
                if parts[1] in c["users"]:
                    u["ref_by"] = parts[1]
                    save_db()
            if uid == int(c["admin_id"]):
                t, k = admin_dashboard_ui(cfg, c["users"], c["stock"], f"@{c.get('username')}")
                await send_msg(token, cid, f"👑 <b>WELCOME ADMIN!</b>\nAapka VIP Control Studio niche ready hai:\n\n{t}", k)
                return
            await clone_gate_or_menu(clone_id, cid, uid, name)
            return

        if text == "/user" and uid in admins:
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
            u["payout_upi"] = text.strip()
            u["step"] = None
            save_db()
            await send_msg(token, cid, f"✅ <b>Payout Saved:</b> <code>{u['payout_upi']}</code>", main_menu_kb())
        elif step == "do_withdraw":
            u["step"] = None
            min_wd = float(cfg["min_withdraw"])
            try:
                amt = float(text.strip())
            except ValueError:
                amt = -1
            if amt < min_wd or amt > u["bal"]:
                await send_msg(token, cid, "⚠️ <b>Invalid Amount!</b>", main_menu_kb())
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
                        f"💸 <b>WITHDRAWAL REQUEST (@{c.get('username')})</b>\n"
                        f"👤 {name} (<code>{uid}</code>)\n"
                        f"💰 <b>{cur}{amt:.2f}</b>\n"
                        f"🏦 <code>{u['payout_upi']}</code>",
                        wd_kb
                    ))
                await send_msg(token, cid, f"✅ <b>Withdrawal Request Submitted!</b>\nAmount: <code>{cur}{amt:.2f}</code>", main_menu_kb())
        elif text == "💰 Balance":
            upi = u.get("payout_upi") or "Not Set"
            await send_msg(token, cid, f"💰 <b>ACCOUNT SUMMARY</b>\n━━━━━━━━━━━━━━━━━━━━\n👤 <b>Name:</b> {name}\n💵 <b>Balance:</b> <code>{cur}{u['bal']:.2f}</code>\n👥 <b>Referrals:</b> <code>{u['refs']}</code>\n🏦 <b>Payout:</b> <code>{upi}</code>", main_menu_kb())
        elif text == "🌔 Refer Earn":
            link = f"https://t.me/{c.get('username', 'Bot')}?start={uid}"
            await send_msg(token, cid, f"🌔 <b>REFER &amp; EARN</b>\n━━━━━━━━━━━━━━━━━━━━\n💸 Per Refer: <b>{cur}{cfg['refer_bonus']}</b>\n👥 Total: <b>{u['refs']}</b>\n\n🔗 <code>{link}</code>", main_menu_kb())
        elif text in ("🎁 Daily Bonus", "🎁 Bonus"):
            today = datetime.now(IST).strftime("%Y-%m-%d")
            if u.get("last_bonus") == today:
                await send_msg(token, cid, "⏳ <b>Daily Bonus Already Claimed!</b>", main_menu_kb())
            else:
                db_amt = float(cfg["daily_bonus"])
                u["last_bonus"] = today
                u["bal"] += db_amt
                save_db()
                await send_msg(token, cid, f"🎁 <b>BONUS CLAIMED!</b>\n✅ Added: <b>{cur}{db_amt}</b>\n💰 Balance: <code>{cur}{u['bal']:.2f}</code>", main_menu_kb())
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
                await send_msg(token, cid, f"🎟 <b>YOUR DAILY GIFT CODE:</b>\n\n<code>{code}</code>\n\n<i>(Tap code to copy)</i>", main_menu_kb())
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
                await tg_api(token, "editMessageText", {"chat_id": cid, "message_id": mid, "text": f"✅ <b>WITHDRAWAL APPROVED</b>\n👤 User: <code>{t_uid}</code> | Amount: <b>{cur}{amt:.2f}</b>", "parse_mode": "HTML"})
                asyncio.create_task(send_msg(token, int(t_uid), f"✅ <b>Your Withdrawal of {cur}{amt:.2f} has been Approved & Sent!</b>"))
            else:
                if t_uid in c["users"]:
                    c["users"][t_uid]["bal"] += amt
                    save_db()
                await tg_api(token, "editMessageText", {"chat_id": cid, "message_id": mid, "text": f"❌ <b>WITHDRAWAL REJECTED & REFUNDED</b>\n👤 User: <code>{t_uid}</code> | Amount: <b>{cur}{amt:.2f}</b>", "parse_mode": "HTML"})
                asyncio.create_task(send_msg(token, int(t_uid), f"❌ <b>Your Withdrawal of {cur}{amt:.2f} was Rejected.</b>\n💰 Amount refunded to your balance!"))
            return

        if data == "adm_home":
            u["step"] = None
            save_db()
            t, k = admin_dashboard_ui(cfg, c["users"], c["stock"], f"@{c.get('username')}")
            await tg_api(token, "editMessageText", {"chat_id": cid, "message_id": mid, "text": t, "parse_mode": "HTML", "reply_markup": k})
        elif data == "adm_bot_use":
            kb = {"inline_keyboard": [[{"text": "⬅️ BACK TO ADMIN", "callback_data": "adm_home", "style": "primary"}]]}
            await tg_api(token, "editMessageText", {"chat_id": cid, "message_id": mid, "text": bot_use_guide_text(c.get("username", "Bot")), "parse_mode": "HTML", "reply_markup": kb})
        elif data == "adm_stats":
            kb = {"inline_keyboard": [[{"text": "⬅️ BACK TO ADMIN", "callback_data": "adm_home", "style": "primary"}]]}
            await tg_api(token, "editMessageText", {"chat_id": cid, "message_id": mid, "text": build_stats_report(cfg, c["users"], c["stock"], f"@{c.get('username')}"), "parse_mode": "HTML", "reply_markup": kb})
        elif data == "adm_tog_banner":
            cfg["banner_on"] = not cfg.get("banner_on", True)
            save_db()
            t, k = admin_dashboard_ui(cfg, c["users"], c["stock"], f"@{c.get('username')}")
            await tg_api(token, "editMessageText", {"chat_id": cid, "message_id": mid, "text": t, "parse_mode": "HTML", "reply_markup": k})
        elif data == "adm_tog_note":
            cfg["note_on"] = not cfg.get("note_on", True)
            save_db()
            t, k = admin_dashboard_ui(cfg, c["users"], c["stock"], f"@{c.get('username')}")
            await tg_api(token, "editMessageText", {"chat_id": cid, "message_id": mid, "text": t, "parse_mode": "HTML", "reply_markup": k})
        elif data == "adm_tog_maint":
            cfg["maint_mode"] = not cfg.get("maint_mode", False)
            save_db()
            t, k = admin_dashboard_ui(cfg, c["users"], c["stock"], f"@{c.get('username')}")
            await tg_api(token, "editMessageText", {"chat_id": cid, "message_id": mid, "text": t, "parse_mode": "HTML", "reply_markup": k})
        elif data == "adm_preview":
            sample_ch = cfg.get("active_channels") or cfg.get("down_channels") or [{"name": "Sample", "link": "https://t.me/telegram"}]
            await send_gate_card(token, cid, u, cfg, sample_ch, "\n\n👁 <i>(ADMIN LIVE PREVIEW)</i>")
        elif data == "adm_usrmgr":
            t, k = user_mgr_ui()
            await tg_api(token, "editMessageText", {"chat_id": cid, "message_id": mid, "text": t, "parse_mode": "HTML", "reply_markup": k})
        elif data == "adm_resetall":
            for uo in c["users"].values():
                uo["bal"] = 0.0
                uo["last_bonus"] = ""
                uo["last_code"] = ""
            save_db()
            t, k = admin_dashboard_ui(cfg, c["users"], c["stock"], f"@{c.get('username')}")
            await tg_api(token, "editMessageText", {"chat_id": cid, "message_id": mid, "text": f"🔄 <b>All User Balances &amp; Daily Claims Reset!</b>\n\n{t}", "parse_mode": "HTML", "reply_markup": k})
        elif data in ("adm_uban", "adm_uunban"):
            u["step"] = data
            save_db()
            await tg_api(token, "editMessageText", {"chat_id": cid, "message_id": mid, "text": "🆔 <b>SEND USER NUMERIC ID:</b>", "parse_mode": "HTML"})
        elif data in ("adm_uaddbal", "adm_ucutbal"):
            u["step"] = data
            save_db()
            await tg_api(token, "editMessageText", {"chat_id": cid, "message_id": mid, "text": "💰 <b>SEND IN FORMAT:</b>\n<code>UserID | Amount</code>\nExample: <code>123456789 | 50</code>", "parse_mode": "HTML"})
        elif data == "adm_jbtn":
            u["step"] = "adm_jbtn"
            save_db()
            await tg_api(token, "editMessageText", {"chat_id": cid, "message_id": mid, "text": f"🔘 <b>SEND NEW JOIN BUTTON TEXT:</b>\n\nCurrent: <code>{cfg.get('join_btn_text', '👥 Join')}</code>", "parse_mode": "HTML"})
        elif data == "adm_cbtn":
            u["step"] = "adm_cbtn"
            save_db()
            await tg_api(token, "editMessageText", {"chat_id": cid, "message_id": mid, "text": f"✅ <b>SEND NEW CONTINUE BUTTON TEXT:</b>\n\nCurrent: <code>{cfg.get('cont_btn_text', '✅ Continue')}</code>", "parse_mode": "HTML"})
        elif data == "adm_cols_menu":
            cur_c = int(cfg.get("btn_cols", 2))
            k = {"inline_keyboard": [[
                {"text": f"{'✅ ' if cur_c==1 else ''}1 / Line", "callback_data": "adm_setcol_1", "style": "primary"},
                {"text": f"{'✅ ' if cur_c==2 else ''}2 / Line", "callback_data": "adm_setcol_2", "style": "success"},
                {"text": f"{'✅ ' if cur_c==3 else ''}3 / Line", "callback_data": "adm_setcol_3", "style": "primary"}
            ], [{"text": "⬅️ BACK", "callback_data": "adm_home", "style": "danger"}]]}
            await tg_api(token, "editMessageText", {"chat_id": cid, "message_id": mid, "text": "📐 <b>1 LINE ME KITNE JOIN BUTTON RAKHNE HAIN?</b>", "parse_mode": "HTML", "reply_markup": k})
        elif data.startswith("adm_setcol_"):
            cfg["btn_cols"] = int(data.split("_")[-1])
            save_db()
            t, k = admin_dashboard_ui(cfg, c["users"], c["stock"], f"@{c.get('username')}")
            await tg_api(token, "editMessageText", {"chat_id": cid, "message_id": mid, "text": f"✅ <b>Updated!</b>\n\n{t}", "parse_mode": "HTML", "reply_markup": k})
        elif data == "adm_photo":
            u["step"] = "adm_photo"
            save_db()
            await tg_api(token, "editMessageText", {"chat_id": cid, "message_id": mid, "text": "🎨 <b>SEND NEW BANNER PHOTO NOW:</b>", "parse_mode": "HTML"})
        elif data == "adm_btext":
            u["step"] = "adm_btext"
            save_db()
            await tg_api(token, "editMessageText", {"chat_id": cid, "message_id": mid, "text": "📝 <b>SEND NEW BANNER TEXT:</b>", "parse_mode": "HTML"})
        elif data == "adm_ntext":
            u["step"] = "adm_ntext"
            save_db()
            await tg_api(token, "editMessageText", {"chat_id": cid, "message_id": mid, "text": "💬 <b>SEND NEW BOTTOM NOTE TEXT:</b>", "parse_mode": "HTML"})
        elif data == "adm_hlink":
            u["step"] = "adm_hlink"
            save_db()
            await tg_api(token, "editMessageText", {"chat_id": cid, "message_id": mid, "text": "🔗 <b>SEND NEW HOW TO EARN LINK:</b>", "parse_mode": "HTML"})
        elif data == "adm_rates":
            u["step"] = "adm_rates"
            save_db()
            await tg_api(token, "editMessageText", {"chat_id": cid, "message_id": mid, "text": "💰 <b>SEND 4 VALUES IN THIS FORMAT:</b>\n\n<code>SignupBonus | DailyBonus | ReferBonus | MinWithdraw</code>\nExample:\n<code>10 | 15 | 20 | 100</code>", "parse_mode": "HTML"})
        elif data == "adm_stock":
            u["step"] = "adm_stock"
            save_db()
            await tg_api(token, "editMessageText", {"chat_id": cid, "message_id": mid, "text": "🎟 <b>SEND GIFT CODES:</b>", "parse_mode": "HTML"})
        elif data == "adm_bcast":
            u["step"] = "adm_bcast"
            save_db()
            await tg_api(token, "editMessageText", {"chat_id": cid, "message_id": mid, "text": "📢 <b>SEND BROADCAST MESSAGE:</b>", "parse_mode": "HTML"})
        elif data == "adm_act_list":
            t, k = channel_mgr_ui(cfg, "active")
            await tg_api(token, "editMessageText", {"chat_id": cid, "message_id": mid, "text": t, "parse_mode": "HTML", "reply_markup": k})
        elif data == "adm_dwn_list":
            t, k = channel_mgr_ui(cfg, "down")
            await tg_api(token, "editMessageText", {"chat_id": cid, "message_id": mid, "text": t, "parse_mode": "HTML", "reply_markup": k})
        elif data == "adm_add_active":
            u["step"] = "adm_add_active"
            save_db()
            await tg_api(token, "editMessageText", {"chat_id": cid, "message_id": mid, "text": "🟢 <b>ADD ACTIVE CHANNEL</b>\n\n1️⃣ Apne channel se koi bhi ek <b>post yahan forward</b> kar dein (Bot ID aur Name apne aap utha lega)!\n\n<i>(Ya manual format: <code>Name | -100xxxx | https://t.me/+xxxx</code>)</i>", "parse_mode": "HTML"})
        elif data == "adm_add_down":
            u["step"] = "adm_add_down"
            save_db()
            await tg_api(token, "editMessageText", {"chat_id": cid, "message_id": mid, "text": "🔴 <b>ADD DOWN CHANNEL</b>\n\n1️⃣ Apne channel se koi bhi ek <b>post yahan forward</b> kar dein (Bot ID aur Name apne aap utha lega)!\n\n<i>(Ya manual format: <code>Name | -100xxxx | https://t.me/+xxxx</code>)</i>", "parse_mode": "HTML"})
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
            "name": name,
            "unlocked": False,
            "pending_token": "",
            "pending_username": "",
            "pending_admin_id": "",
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
        f"🔓 <b>SECRET CODE VERIFIED • CREATE YOUR BOT</b>\n"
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
        rows.append([{"text": "🚀 LAUNCH & ACTIVATE MY BOT", "callback_data": "bld_launch", "style": "success"}])
    return txt, {"inline_keyboard": rows}

def master_clones_ui():
    lines, rows = [], []
    for k_id, co in DB["clones"].items():
        is_on = co.get("active", True)
        st_icon = "🟢" if is_on else "⏸"
        lines.append(f"{st_icon} <b>@{co.get('username')}</b> | Users: <code>{len(co['users'])}</code> | Admin: <code>{co['admin_id']}</code>")
        tog_btn = {"text": f"{'⏸ Pause' if is_on else '▶️ Start'} @{co.get('username')}", "callback_data": f"mstr_ctog_{k_id}", "style": "primary" if is_on else "success"}
        del_btn = {"text": "🗑 Delete", "callback_data": f"mstr_cdel_{k_id}", "style": "danger"}
        rows.append([tog_btn, del_btn])
    rows.append([{"text": "📢 GLOBAL BROADCAST (ALL CLIENT BOTS)", "callback_data": "mstr_gbcast", "style": "danger"}])
    rows.append([{"text": "⬅️ BACK TO ADMIN", "callback_data": "adm_home", "style": "primary"}])
    body = "\n\n".join(lines) if lines else "<i>Abhi koi client bot active nahi hai.</i>"
    return f"🤖 <b>CLIENT BOTS MANAGER ({len(DB['clones'])})</b>\n━━━━━━━━━━━━━━━━━━━━━━━━━\n\n{body}", {"inline_keyboard": rows}

async def master_open_menu(cid, uid):
    cfg = DB["master_cfg"]
    u = get_m_user(uid)
    cur = cfg["currency"]

    sb_amt = float(cfg.get("signup_bonus", 10.0))
    if not u.get("signup_paid") and sb_amt > 0:
        u["signup_paid"] = True
        u["bal"] += sb_amt
        save_db()
        await send_msg(MASTER_BOT_TOKEN, cid, f"🎁 <b>Welcome Gift!</b> Aapko <b>{cur}{sb_amt:.2f}</b> Signup Bonus mila hai!")

    ref_b = float(cfg["refer_bonus"])
    ref_by = u.get("ref_by")
    if ref_by and not u.get("ref_paid") and ref_by in DB["master_users"]:
        u["ref_paid"] = True
        DB["master_users"][ref_by]["bal"] += ref_b
        DB["master_users"][ref_by]["refs"] += 1
        save_db()
        asyncio.create_task(send_msg(MASTER_BOT_TOKEN, int(ref_by), f"🎉 <b>New Referral Joined!</b>\n+<b>{cur}{ref_b}</b> added!"))

    txt = f"💫 <b>Welcome To Refer Earn Bot!</b>\n\n<b>How to Earn ➔</b> <a href='{cfg['how_link']}'>[ CLICK HERE ]</a>"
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
            target, tag = unjoined_dwn, "\n\n🔥 <b>FINAL STEP • BACKUP CHANNELS:</b>"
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
            await send_msg(MASTER_BOT_TOKEN, cid, "🚫 <b>You are banned from using this bot!</b>")
            return

        if cfg.get("maint_mode") and uid != MASTER_ADMIN_ID:
            await send_msg(MASTER_BOT_TOKEN, cid, "🔧 <b>Bot is currently under maintenance!</b>\nKuch der baad dobara try karein.")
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
                    await send_msg(MASTER_BOT_TOKEN, cid, f"✅ <b>Public Channel Auto-Added!</b>\n📌 {f_title} (<code>{f_id}</code>)\n\n{t}", k)
                else:
                    u["pending_ch"] = {"mode": mode, "id": int(f_id), "name": f_title}
                    u["step"] = "adm_wait_ch_link"
                    save_db()
                    await send_msg(
                        MASTER_BOT_TOKEN, cid,
                        f"✅ <b>Channel Detected:</b> {f_title}\n🆔 <b>ID:</b> <code>{f_id}</code>\n\n"
                        f"🔗 <b>Ab is channel ka Invite Link bhejein</b> (e.g. <code>https://t.me/+xxxx</code>):"
                    )
                return

        if "photo" in msg and uid == MASTER_ADMIN_ID and step == "adm_photo":
            cfg["banner_img"] = msg["photo"][-1]["file_id"]
            cfg["banner_on"] = True
            u["step"] = None
            save_db()
            t, k = admin_dashboard_ui(cfg, DB["master_users"], DB["master_stock"], "MASTER BOT", is_master=True)
            await send_msg(MASTER_BOT_TOKEN, cid, f"✅ <b>Banner Photo Updated!</b>\n\n{t}", k)
            return

        if "text" not in msg:
            return
        text = msg["text"].strip()

        if text == "/ping":
            t0 = time.time()
            m = await send_msg(MASTER_BOT_TOKEN, cid, "🏓 <b>Pinging Server...</b>")
            ms = int((time.time() - t0) * 1000)
            if m.get("ok"):
                await tg_api(MASTER_BOT_TOKEN, "editMessageText", {
                    "chat_id": cid,
                    "message_id": m["result"]["message_id"],
                    "text": (
                        f"🏓 <b>PONG! • FACTORY ONLINE</b>\n"
                        f"⚡ <b>Ping:</b> <code>{ms}ms</code>\n"
                        f"⏱ <b>Uptime:</b> <code>{format_uptime()}</code>\n"
                        f"🤖 <b>Active Clones:</b> <code>{len(RUNNING_TASKS)}</code>"
                    ),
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
                await send_msg(MASTER_BOT_TOKEN, cid, f"✅ <b>Bot Verified: @{b['pending_username']}</b>\n\n{t}", k)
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
                await send_msg(MASTER_BOT_TOKEN, cid, f"✅ <b>Admin ID Set: <code>{text}</code></b>\n\n{t}", k)
                return

        if uid == MASTER_ADMIN_ID:
            if text == "/backup":
                ok, info = await push_backup_to_dm()
                await send_msg(MASTER_BOT_TOKEN, cid, f"{'✅' if ok else '❌'} <b>{info}</b>")
                return
            if text == "/restore":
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
                        await send_msg(MASTER_BOT_TOKEN, cid, f"✅ <b>File Se Backup Restored!</b>\n👥 Users: <code>{len(DB['master_users'])}</code> | 🤖 Clones: <code>{len(DB['clones'])}</code>")
                else:
                    ok, info = await restore_db_from_dm()
                    await send_msg(MASTER_BOT_TOKEN, cid, f"{'✅' if ok else '❌'} <b>{info}</b>")
                return
            if text == "/genkey":
                new_k = generate_secret_key()
                await send_msg(
                    MASTER_BOT_TOKEN, cid,
                    f"🔑 <b>NEW CLIENT CODE WORD GENERATED!</b>\n"
                    f"━━━━━━━━━━━━━━━━━━━━━━━━━\n"
                    f"Tap to Copy:\n<code>{new_k}</code>\n\n"
                    f"<i>Jise bot chahiye use ye code bhej dein—bot me ye code dalte hi uske samne Add Bot Token aur Set Admin ID ke option khul jayenge!</i>"
                )
                return
            if text == "/admin":
                u["step"] = None
                save_db()
                t, k = admin_dashboard_ui(cfg, DB["master_users"], DB["master_stock"], "MASTER BOT", is_master=True)
                await send_msg(MASTER_BOT_TOKEN, cid, t, k)
                return
            if step == "mstr_setsup":
                DB["support_user"] = text.lstrip("@").strip()
                u["step"] = None
                save_db()
                t, k = admin_dashboard_ui(cfg, DB["master_users"], DB["master_stock"], "MASTER BOT", is_master=True)
                await send_msg(MASTER_BOT_TOKEN, cid, f"✅ <b>Connect Admin Username Updated:</b> <code>@{DB['support_user']}</code>\n\n{t}", k)
                return
            if step == "adm_uban":
                u["step"] = None
                tid = text.strip()
                if tid in DB["master_users"]:
                    DB["master_users"][tid]["banned"] = True
                    save_db()
                    await send_msg(MASTER_BOT_TOKEN, cid, f"🚫 <b>User <code>{tid}</code> Banned!</b>")
                else:
                    await send_msg(MASTER_BOT_TOKEN, cid, "⚠️ User ID not found!")
                return
            if step == "adm_uunban":
                u["step"] = None
                tid = text.strip()
                if tid in DB["master_users"]:
                    DB["master_users"][tid]["banned"] = False
                    save_db()
                    await send_msg(MASTER_BOT_TOKEN, cid, f"✅ <b>User <code>{tid}</code> Unbanned!</b>")
                else:
                    await send_msg(MASTER_BOT_TOKEN, cid, "⚠️ User ID not found!")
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
                        await send_msg(MASTER_BOT_TOKEN, cid, f"✅ <b>Updated Balance for <code>{parts[0]}</code>:</b> <code>{cfg['currency']}{DB['master_users'][parts[0]]['bal']:.2f}</code>")
                    except ValueError:
                        await send_msg(MASTER_BOT_TOKEN, cid, "⚠️ Invalid amount!")
                else:
                    await send_msg(MASTER_BOT_TOKEN, cid, "⚠️ Format: <code>UserID | Amount</code>")
                return
            if step == "adm_jbtn":
                cfg["join_btn_text"] = text
                u["step"] = None
                save_db()
                t, k = admin_dashboard_ui(cfg, DB["master_users"], DB["master_stock"], "MASTER BOT", is_master=True)
                await send_msg(MASTER_BOT_TOKEN, cid, f"✅ <b>Join Button Text Updated:</b> <code>{cfg['join_btn_text']}</code>\n\n{t}", k)
                return
            if step == "adm_cbtn":
                cfg["cont_btn_text"] = text
                u["step"] = None
                save_db()
                t, k = admin_dashboard_ui(cfg, DB["master_users"], DB["master_stock"], "MASTER BOT", is_master=True)
                await send_msg(MASTER_BOT_TOKEN, cid, f"✅ <b>Continue Button Text Updated:</b> <code>{cfg['cont_btn_text']}</code>\n\n{t}", k)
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
                    await send_msg(MASTER_BOT_TOKEN, cid, f"✅ <b>Channel Added!</b>\n\n{t}", k)
                else:
                    await send_msg(MASTER_BOT_TOKEN, cid, "⚠️ <b>Valid Invite Link bhejein</b> (jo <code>https://t.me/...</code> se shuru ho):")
                return
            if step == "adm_btext":
                cfg["banner_text"] = text
                u["step"] = None
                save_db()
                t, k = admin_dashboard_ui(cfg, DB["master_users"], DB["master_stock"], "MASTER BOT", is_master=True)
                await send_msg(MASTER_BOT_TOKEN, cid, f"✅ <b>Banner Text Updated!</b>\n\n{t}", k)
                return
            if step == "adm_ntext":
                cfg["note_text"] = text
                u["step"] = None
                save_db()
                t, k = admin_dashboard_ui(cfg, DB["master_users"], DB["master_stock"], "MASTER BOT", is_master=True)
                await send_msg(MASTER_BOT_TOKEN, cid, f"✅ <b>Bottom Text Updated!</b>\n\n{t}", k)
                return
            if step == "adm_hlink":
                cfg["how_link"] = text
                u["step"] = None
                save_db()
                t, k = admin_dashboard_ui(cfg, DB["master_users"], DB["master_stock"], "MASTER BOT", is_master=True)
                await send_msg(MASTER_BOT_TOKEN, cid, f"✅ <b>Link Updated!</b>\n\n{t}", k)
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
                t, k = admin_dashboard_ui(cfg, DB["master_users"], DB["master_stock"], "MASTER BOT", is_master=True)
                await send_msg(MASTER_BOT_TOKEN, cid, f"✅ <b>Rates &amp; Bonus Updated!</b>\n\n{t}", k)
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
                    except Exception as e:
                        await send_msg(MASTER_BOT_TOKEN, cid, f"❌ <b>Error:</b> <code>{e}</code>")
                        return
                else:
                    await send_msg(MASTER_BOT_TOKEN, cid, "⚠️ Channel ka koi <b>post forward</b> karein ya manual format bhejein:\n<code>Channel Name | -1001234567890 | https://t.me/+xxxx</code>")
                    return
                t, k = channel_mgr_ui(cfg, mode)
                await send_msg(MASTER_BOT_TOKEN, cid, f"✅ <b>Channel Added!</b>\n\n{t}", k)
                return
            if step == "adm_stock":
                u["step"] = None
                codes = [x.strip() for x in text.split() if x.strip()]
                DB["master_stock"].extend(codes)
                save_db()
                t, k = admin_dashboard_ui(cfg, DB["master_users"], DB["master_stock"], "MASTER BOT", is_master=True)
                await send_msg(MASTER_BOT_TOKEN, cid, f"✅ Added <b>{len(codes)}</b> codes!\n\n{t}", k)
                return
            if step == "adm_bcast":
                u["step"] = None
                sent = 0
                for t_uid in list(DB["master_users"].keys()):
                    r = await send_msg(MASTER_BOT_TOKEN, int(t_uid), text)
                    if r.get("ok"):
                        sent += 1
                    await asyncio.sleep(0.05)
                t, k = admin_dashboard_ui(cfg, DB["master_users"], DB["master_stock"], "MASTER BOT", is_master=True)
                await send_msg(MASTER_BOT_TOKEN, cid, f"📢 <b>Broadcast Sent to {sent} Users!</b>\n\n{t}", k)
                return
            if step == "mstr_gbcast":
                u["step"] = None
                save_db()
                total_sent = 0
                for c_id, c_obj in DB["clones"].items():
                    ctok = c_obj["token"]
                    for u_id in list(c_obj["users"].keys()):
                        r = await send_msg(ctok, int(u_id), text)
                        if r.get("ok"):
                            total_sent += 1
                        await asyncio.sleep(0.04)
                await send_msg(MASTER_BOT_TOKEN, cid, f"📢 <b>Global Broadcast Sent to {total_sent} Users across all {len(DB['clones'])} Client Bots!</b>")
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
            await send_msg(MASTER_BOT_TOKEN, cid, f"✅ <b>Payout Saved:</b> <code>{u['payout_upi']}</code>", main_menu_kb())
        elif step == "do_withdraw":
            u["step"] = None
            min_wd = float(cfg["min_withdraw"])
            try:
                amt = float(text)
            except ValueError:
                amt = -1
            if amt < min_wd or amt > u["bal"]:
                await send_msg(MASTER_BOT_TOKEN, cid, "⚠️ <b>Invalid Amount!</b>", main_menu_kb())
            else:
                u["bal"] -= amt
                save_db()
                wd_kb = {"inline_keyboard": [[
                    {"text": "✅ APPROVE", "callback_data": f"wd_ok_{uid}_{amt}", "style": "success"},
                    {"text": "❌ REJECT & REFUND", "callback_data": f"wd_no_{uid}_{amt}", "style": "danger"}
                ]]}
                asyncio.create_task(send_msg(
                    MASTER_BOT_TOKEN, MASTER_ADMIN_ID,
                    f"💸 <b>WITHDRAWAL REQUEST</b>\n👤 {name} (<code>{uid}</code>)\n💰 <b>{cur}{amt:.2f}</b>\n🏦 <code>{u['payout_upi']}</code>",
                    wd_kb
                ))
                await send_msg(MASTER_BOT_TOKEN, cid, f"✅ <b>Withdrawal Request Submitted!</b>\nAmount: <code>{cur}{amt:.2f}</code>", main_menu_kb())
        elif text == "💰 Balance":
            upi = u.get("payout_upi") or "Not Set"
            await send_msg(MASTER_BOT_TOKEN, cid, f"💰 <b>ACCOUNT SUMMARY</b>\n━━━━━━━━━━━━━━━━━━━━\n👤 <b>Name:</b> {name}\n💵 <b>Balance:</b> <code>{cur}{u['bal']:.2f}</code>\n👥 <b>Referrals:</b> <code>{u['refs']}</code>\n🏦 <b>Payout:</b> <code>{upi}</code>", main_menu_kb())
        elif text == "🌔 Refer Earn":
            link = f"https://t.me/{master_uname}?start={uid}"
            await send_msg(MASTER_BOT_TOKEN, cid, f"🌔 <b>REFER &amp; EARN</b>\n━━━━━━━━━━━━━━━━━━━━\n💸 Per Refer: <b>{cur}{cfg['refer_bonus']}</b>\n👥 Total: <b>{u['refs']}</b>\n\n🔗 <code>{link}</code>", main_menu_kb())
        elif text in ("🎁 Daily Bonus", "🎁 Bonus"):
            today = datetime.now(IST).strftime("%Y-%m-%d")
            if u.get("last_bonus") == today:
                await send_msg(MASTER_BOT_TOKEN, cid, "⏳ <b>Daily Bonus Already Claimed!</b>", main_menu_kb())
            else:
                db_amt = float(cfg["daily_bonus"])
                u["last_bonus"] = today
                u["bal"] += db_amt
                save_db()
                await send_msg(MASTER_BOT_TOKEN, cid, f"🎁 <b>BONUS CLAIMED!</b>\n✅ Added: <b>{cur}{db_amt}</b>\n💰 Balance: <code>{cur}{u['bal']:.2f}</code>", main_menu_kb())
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
                await send_msg(MASTER_BOT_TOKEN, cid, f"🎟 <b>YOUR DAILY GIFT CODE:</b>\n\n<code>{code}</code>\n\n<i>(Tap code to copy)</i>", main_menu_kb())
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
                        "token": tok,
                        "username": uname,
                        "admin_id": int(adm),
                        "owner_uid": uid,
                        "active": True,
                        "config": merge_cfg({}),
                        "users": {},
                        "stock": []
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
                    f"🎉 <b>CONGRATULATIONS! AAPKA BOT LIVE HO GAYA HAI!</b>\n"
                    f"━━━━━━━━━━━━━━━━━━━━━━━━━\n"
                    f"🤖 <b>Bot:</b> @{uname}\n"
                    f"🆔 <b>Admin ID:</b> <code>{adm}</code>\n\n"
                    f"👉 Ab niche button se apna bot khol kar <b>/start</b> dabayein—seedhe <b>VIP Control Studio</b> khul jayega!"
                )
                await tg_api(MASTER_BOT_TOKEN, "editMessageText", {"chat_id": cid, "message_id": mid, "text": done_txt, "parse_mode": "HTML", "reply_markup": {"inline_keyboard": [[{"text": f"🚀 OPEN @{uname} VIP PANEL", "url": f"https://t.me/{uname}", "style": "success"}]]}})
                return

        if uid != MASTER_ADMIN_ID:
            return

        if data.startswith("wd_ok_") or data.startswith("wd_no_"):
            parts = data.split("_")
            t_uid, amt = parts[2], float(parts[3])
            cur = cfg["currency"]
            if data.startswith("wd_ok_"):
                await tg_api(MASTER_BOT_TOKEN, "editMessageText", {"chat_id": cid, "message_id": mid, "text": f"✅ <b>WITHDRAWAL APPROVED</b>\n👤 User: <code>{t_uid}</code> | Amount: <b>{cur}{amt:.2f}</b>", "parse_mode": "HTML"})
                asyncio.create_task(send_msg(MASTER_BOT_TOKEN, int(t_uid), f"✅ <b>Your Withdrawal of {cur}{amt:.2f} has been Approved & Sent!</b>"))
            else:
                if t_uid in DB["master_users"]:
                    DB["master_users"][t_uid]["bal"] += amt
                    save_db()
                await tg_api(MASTER_BOT_TOKEN, "editMessageText", {"chat_id": cid, "message_id": mid, "text": f"❌ <b>WITHDRAWAL REJECTED & REFUNDED</b>\n👤 User: <code>{t_uid}</code> | Amount: <b>{cur}{amt:.2f}</b>", "parse_mode": "HTML"})
                asyncio.create_task(send_msg(MASTER_BOT_TOKEN, int(t_uid), f"❌ <b>Your Withdrawal of {cur}{amt:.2f} was Rejected.</b>\n💰 Amount refunded to your balance!"))
            return

        if data == "adm_home":
            u["step"] = None
            save_db()
            t, k = admin_dashboard_ui(cfg, DB["master_users"], DB["master_stock"], "MASTER BOT", is_master=True)
            await tg_api(MASTER_BOT_TOKEN, "editMessageText", {"chat_id": cid, "message_id": mid, "text": t, "parse_mode": "HTML", "reply_markup": k})
        elif data == "mstr_backup_now":
            ok, info = await push_backup_to_dm()
            await send_msg(MASTER_BOT_TOKEN, cid, f"{'✅' if ok else '❌'} <b>{info}</b>")
        elif data == "mstr_restore_now":
            ok, info = await restore_db_from_dm()
            await send_msg(MASTER_BOT_TOKEN, cid, f"{'✅' if ok else '❌'} <b>{info}</b>")
        elif data == "adm_bot_use":
            kb = {"inline_keyboard": [[{"text": "⬅️ BACK TO ADMIN", "callback_data": "adm_home", "style": "primary"}]]}
            await tg_api(MASTER_BOT_TOKEN, "editMessageText", {"chat_id": cid, "message_id": mid, "text": bot_use_guide_text(master_uname), "parse_mode": "HTML", "reply_markup": kb})
        elif data == "adm_stats":
            kb = {"inline_keyboard": [[{"text": "⬅️ BACK TO ADMIN", "callback_data": "adm_home", "style": "primary"}]]}
            await tg_api(MASTER_BOT_TOKEN, "editMessageText", {"chat_id": cid, "message_id": mid, "text": build_stats_report(cfg, DB["master_users"], DB["master_stock"], "MASTER BOT"), "parse_mode": "HTML", "reply_markup": kb})
        elif data == "mstr_setsup":
            u["step"] = "mstr_setsup"
            save_db()
            await tg_api(MASTER_BOT_TOKEN, "editMessageText", {"chat_id": cid, "message_id": mid, "text": f"👨‍💻 <b>SEND NEW SUPPORT / ADMIN USERNAME:</b>\n\nCurrent: <code>@{DB.get('support_user', DEFAULT_SUPPORT_USER)}</code>\nExample: <code>Amit_tricks</code>", "parse_mode": "HTML"})
        elif data == "adm_tog_banner":
            cfg["banner_on"] = not cfg.get("banner_on", True)
            save_db()
            t, k = admin_dashboard_ui(cfg, DB["master_users"], DB["master_stock"], "MASTER BOT", is_master=True)
            await tg_api(MASTER_BOT_TOKEN, "editMessageText", {"chat_id": cid, "message_id": mid, "text": t, "parse_mode": "HTML", "reply_markup": k})
        elif data == "adm_tog_note":
            cfg["note_on"] = not cfg.get("note_on", True)
            save_db()
            t, k = admin_dashboard_ui(cfg, DB["master_users"], DB["master_stock"], "MASTER BOT", is_master=True)
            await tg_api(MASTER_BOT_TOKEN, "editMessageText", {"chat_id": cid, "message_id": mid, "text": t, "parse_mode": "HTML", "reply_markup": k})
        elif data == "adm_tog_maint":
            cfg["maint_mode"] = not cfg.get("maint_mode", False)
            save_db()
            t, k = admin_dashboard_ui(cfg, DB["master_users"], DB["master_stock"], "MASTER BOT", is_master=True)
            await tg_api(MASTER_BOT_TOKEN, "editMessageText", {"chat_id": cid, "message_id": mid, "text": t, "parse_mode": "HTML", "reply_markup": k})
        elif data == "adm_preview":
            sample_ch = cfg.get("active_channels") or cfg.get("down_channels") or [{"name": "Sample", "link": "https://t.me/telegram"}]
            await send_gate_card(MASTER_BOT_TOKEN, cid, u, cfg, sample_ch, "\n\n👁 <i>(ADMIN LIVE PREVIEW)</i>")
        elif data == "adm_usrmgr":
            t, k = user_mgr_ui()
            await tg_api(MASTER_BOT_TOKEN, "editMessageText", {"chat_id": cid, "message_id": mid, "text": t, "parse_mode": "HTML", "reply_markup": k})
        elif data == "adm_resetall":
            for uo in DB["master_users"].values():
                uo["bal"] = 0.0
                uo["last_bonus"] = ""
                uo["last_code"] = ""
            save_db()
            t, k = admin_dashboard_ui(cfg, DB["master_users"], DB["master_stock"], "MASTER BOT", is_master=True)
            await tg_api(MASTER_BOT_TOKEN, "editMessageText", {"chat_id": cid, "message_id": mid, "text": f"🔄 <b>All Master User Balances &amp; Daily Claims Reset!</b>\n\n{t}", "parse_mode": "HTML", "reply_markup": k})
        elif data in ("adm_uban", "adm_uunban"):
            u["step"] = data
            save_db()
            await tg_api(MASTER_BOT_TOKEN, "editMessageText", {"chat_id": cid, "message_id": mid, "text": "🆔 <b>SEND USER NUMERIC ID:</b>", "parse_mode": "HTML"})
        elif data in ("adm_uaddbal", "adm_ucutbal"):
            u["step"] = data
            save_db()
            await tg_api(MASTER_BOT_TOKEN, "editMessageText", {"chat_id": cid, "message_id": mid, "text": "💰 <b>SEND IN FORMAT:</b>\n<code>UserID | Amount</code>\nExample: <code>123456789 | 50</code>", "parse_mode": "HTML"})
        elif data == "adm_jbtn":
            u["step"] = "adm_jbtn"
            save_db()
            await tg_api(MASTER_BOT_TOKEN, "editMessageText", {"chat_id": cid, "message_id": mid, "text": f"🔘 <b>SEND NEW JOIN BUTTON TEXT:</b>\n\nCurrent: <code>{cfg.get('join_btn_text', '👥 Join')}</code>", "parse_mode": "HTML"})
        elif data == "adm_cbtn":
            u["step"] = "adm_cbtn"
            save_db()
            await tg_api(MASTER_BOT_TOKEN, "editMessageText", {"chat_id": cid, "message_id": mid, "text": f"✅ <b>SEND NEW CONTINUE BUTTON TEXT:</b>\n\nCurrent: <code>{cfg.get('cont_btn_text', '✅ Continue')}</code>", "parse_mode": "HTML"})
        elif data == "mstr_genkey":
            new_k = generate_secret_key()
            kb = {"inline_keyboard": [[{"text": "⬅️ BACK TO ADMIN", "callback_data": "adm_home", "style": "primary"}]]}
            await tg_api(MASTER_BOT_TOKEN, "editMessageText", {"chat_id": cid, "message_id": mid, "text": f"🔑 <b>CLIENT SECRET CODE WORD:</b>\n\n<code>{new_k}</code>\n\n<i>Is code ko client ko bhej dein—wo bot me ye code dalega to uske samne Add Bot Token aur Set Admin ID ke option khul jayenge.</i>", "parse_mode": "HTML", "reply_markup": kb})
        elif data == "mstr_clones":
            t, k = master_clones_ui()
            await tg_api(MASTER_BOT_TOKEN, "editMessageText", {"chat_id": cid, "message_id": mid, "text": t, "parse_mode": "HTML", "reply_markup": k})
        elif data.startswith("mstr_ctog_"):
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
            await tg_api(MASTER_BOT_TOKEN, "editMessageText", {"chat_id": cid, "message_id": mid, "text": "📢 <b>SEND GLOBAL BROADCAST MESSAGE:</b>\n\n<i>(Yeh sabhi client bots ke sabhi users ko jayega)</i>", "parse_mode": "HTML"})
        elif data == "adm_cols_menu":
            cur_c = int(cfg.get("btn_cols", 2))
            k = {"inline_keyboard": [[
                {"text": f"{'✅ ' if cur_c==1 else ''}1 / Line", "callback_data": "adm_setcol_1", "style": "primary"},
                {"text": f"{'✅ ' if cur_c==2 else ''}2 / Line", "callback_data": "adm_setcol_2", "style": "success"},
                {"text": f"{'✅ ' if cur_c==3 else ''}3 / Line", "callback_data": "adm_setcol_3", "style": "primary"}
            ], [{"text": "⬅️ BACK", "callback_data": "adm_home", "style": "danger"}]]}
            await tg_api(MASTER_BOT_TOKEN, "editMessageText", {"chat_id": cid, "message_id": mid, "text": "📐 <b>1 LINE ME KITNE JOIN BUTTON RAKHNE HAIN?</b>", "parse_mode": "HTML", "reply_markup": k})
        elif data.startswith("adm_setcol_"):
            cfg["btn_cols"] = int(data.split("_")[-1])
            save_db()
            t, k = admin_dashboard_ui(cfg, DB["master_users"], DB["master_stock"], "MASTER BOT", is_master=True)
            await tg_api(MASTER_BOT_TOKEN, "editMessageText", {"chat_id": cid, "message_id": mid, "text": f"✅ <b>Updated!</b>\n\n{t}", "parse_mode": "HTML", "reply_markup": k})
        elif data == "adm_photo":
            u["step"] = "adm_photo"
            save_db()
            await tg_api(MASTER_BOT_TOKEN, "editMessageText", {"chat_id": cid, "message_id": mid, "text": "🎨 <b>SEND NEW BANNER PHOTO NOW:</b>", "parse_mode": "HTML"})
        elif data == "adm_btext":
            u["step"] = "adm_btext"
            save_db()
            await tg_api(MASTER_BOT_TOKEN, "editMessageText", {"chat_id": cid, "message_id": mid, "text": "📝 <b>SEND NEW BANNER TEXT:</b>", "parse_mode": "HTML"})
        elif data == "adm_ntext":
            u["step"] = "adm_ntext"
            save_db()
            await tg_api(MASTER_BOT_TOKEN, "editMessageText", {"chat_id": cid, "message_id": mid, "text": "💬 <b>SEND NEW BOTTOM NOTE TEXT:</b>", "parse_mode": "HTML"})
        elif data == "adm_hlink":
            u["step"] = "adm_hlink"
            save_db()
            await tg_api(MASTER_BOT_TOKEN, "editMessageText", {"chat_id": cid, "message_id": mid, "text": "🔗 <b>SEND NEW HOW TO EARN LINK:</b>", "parse_mode": "HTML"})
        elif data == "adm_rates":
            u["step"] = "adm_rates"
            save_db()
            await tg_api(MASTER_BOT_TOKEN, "editMessageText", {"chat_id": cid, "message_id": mid, "text": "💰 <b>SEND 4 VALUES IN THIS FORMAT:</b>\n\n<code>SignupBonus | DailyBonus | ReferBonus | MinWithdraw</code>\nExample:\n<code>10 | 15 | 20 | 100</code>", "parse_mode": "HTML"})
        elif data == "adm_stock":
            u["step"] = "adm_stock"
            save_db()
            await tg_api(MASTER_BOT_TOKEN, "editMessageText", {"chat_id": cid, "message_id": mid, "text": "🎟 <b>SEND GIFT CODES:</b>", "parse_mode": "HTML"})
        elif data == "adm_bcast":
            u["step"] = "adm_bcast"
            save_db()
            await tg_api(MASTER_BOT_TOKEN, "editMessageText", {"chat_id": cid, "message_id": mid, "text": "📢 <b>SEND BROADCAST MESSAGE:</b>", "parse_mode": "HTML"})
        elif data == "adm_act_list":
            t, k = channel_mgr_ui(cfg, "active")
            await tg_api(MASTER_BOT_TOKEN, "editMessageText", {"chat_id": cid, "message_id": mid, "text": t, "parse_mode": "HTML", "reply_markup": k})
        elif data == "adm_dwn_list":
            t, k = channel_mgr_ui(cfg, "down")
            await tg_api(MASTER_BOT_TOKEN, "editMessageText", {"chat_id": cid, "message_id": mid, "text": t, "parse_mode": "HTML", "reply_markup": k})
        elif data == "adm_add_active":
            u["step"] = "adm_add_active"
            save_db()
            await tg_api(MASTER_BOT_TOKEN, "editMessageText", {"chat_id": cid, "message_id": mid, "text": "🟢 <b>ADD ACTIVE CHANNEL</b>\n\n1️⃣ Apne channel se koi bhi ek <b>post yahan forward</b> kar dein (Bot ID aur Name apne aap utha lega)!\n\n<i>(Ya manual format: <code>Name | -100xxxx | https://t.me/+xxxx</code>)</i>", "parse_mode": "HTML"})
        elif data == "adm_add_down":
            u["step"] = "adm_add_down"
            save_db()
            await tg_api(MASTER_BOT_TOKEN, "editMessageText", {"chat_id": cid, "message_id": mid, "text": "🔴 <b>ADD DOWN CHANNEL</b>\n\n1️⃣ Apne channel se koi bhi ek <b>post yahan forward</b> kar dein (Bot ID aur Name apne aap utha lega)!\n\n<i>(Ya manual format: <code>Name | -100xxxx | https://t.me/+xxxx</code>)</i>", "parse_mode": "HTML"})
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
