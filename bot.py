import os, json, time, random, string, asyncio
from datetime import datetime, timezone, timedelta
from aiohttp import web, ClientSession

MASTER_BOT_TOKEN = os.environ.get("BOT_TOKEN", "YOUR_MASTER_BOT_TOKEN").strip()
MASTER_ADMIN_ID = int(os.environ.get("ADMIN_ID", "8853022207"))
PING_URL = os.environ.get("PING_URL", os.environ.get("RENDER_EXTERNAL_URL", "")).strip()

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
    "how_link": "https://t.me/+25wehwsKm4RlNTU1",
    "currency": "₹",
    "daily_bonus": 15.0,
    "refer_bonus": 20.0,
    "min_withdraw": 100.0,
    "btn_cols": 2,
    "active_channels": [],
    "down_channels": []
}

def load_db():
    if os.path.exists(DB_FILE):
        try:
            with open(DB_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                data.setdefault("master_users", {})
                data.setdefault("master_cfg", json.loads(json.dumps(DEFAULT_BOT_CFG)))
                data.setdefault("master_stock", [])
                data.setdefault("keys", [])
                data.setdefault("builders", {})
                data.setdefault("clones", {})
                return data
        except Exception:
            pass
    return {
        "master_users": {},
        "master_cfg": json.loads(json.dumps(DEFAULT_BOT_CFG)),
        "master_stock": [],
        "keys": [],
        "builders": {},
        "clones": {}
    }

DB = load_db()
RUNNING_TASKS = {}

def save_db():
    try:
        with open(DB_FILE, "w", encoding="utf-8") as f:
            json.dump(DB, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print("DBSaveErr:", e)

def format_uptime():
    sec = int(time.time() - START_TIME)
    hrs, rem = divmod(sec, 3600)
    mins, s = divmod(rem, 60)
    return f"{hrs}h {mins}m {s}s"

async def tg_api(token, method, payload):
    url = f"https://api.telegram.org/bot{token}/{method}"
    try:
        async with ClientSession() as cs:
            async with cs.post(url, json=payload, timeout=35) as r:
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

# Helper: Extract Forwarded Channel Info (Supports both old & new Telegram Bot API formats)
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
# AUTO SELF-PING KEEP-ALIVE WORKER
# ==============================================================================
async def keep_alive_pinger():
    await asyncio.sleep(15)
    port = os.environ.get("PORT", "8080")
    local_url = f"http://127.0.0.1:{port}/ping"
    while True:
        try:
            async with ClientSession() as cs:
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
# SHARED UI & GATE FUNCTIONS
# ==============================================================================
async def get_unjoined_from(token, uid, ch_list):
    unjoined = []
    for ch in ch_list:
        res = await tg_api(token, "getChatMember", {"chat_id": int(ch["id"]), "user_id": int(uid)})
        st = res.get("result", {}).get("status", "left")
        if st not in ("member", "administrator", "creator"):
            unjoined.append(ch)
    return unjoined

def main_menu_kb():
    return {
        "keyboard": [
            [{"text": "💰 Balance"}, {"text": "🌔 Refer Earn"}],
            [{"text": "🎁 Bonus"}, {"text": "💸 Withdraw"}],
            [{"text": "🏦 Payout Method"}]
        ],
        "resize_keyboard": True
    }

def build_channel_grid(cfg, ch_list):
    cols = int(cfg.get("btn_cols", 2))
    if cols not in (1, 2, 3):
        cols = 2
    btns, row = [], []
    for ch in ch_list:
        row.append({"text": "👥 Join", "url": ch["link"], "style": "primary"})
        if len(row) == cols:
            btns.append(row)
            row = []
    if row:
        btns.append(row)
    btns.append([{"text": "✅ Continue", "callback_data": "verify_joined", "style": "success"}])
    return {"inline_keyboard": btns}

def admin_dashboard_ui(cfg, users_dict, stock_list, title_tag, is_master=False):
    act_cnt = len(cfg.get("active_channels", []))
    dwn_cnt = len(cfg.get("down_channels", []))
    cols = int(cfg.get("btn_cols", 2))
    txt = (
        f"⚙️ <b>{title_tag} • ADMIN CONTROL PANEL</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"🟢 <b>Active Channels:</b> <code>{act_cnt}</code> | 🔴 <b>Down Channels:</b> <code>{dwn_cnt}</code>\n"
        f"📐 <b>Buttons Per Line:</b> <code>{cols}</code>\n"
        f"👥 <b>Total Users:</b> <code>{len(users_dict)}</code> | 🎟 <b>Stock:</b> <code>{len(stock_list)}</code>\n"
        f"💰 <b>Bonus:</b> <code>{cfg['currency']}{cfg['daily_bonus']}</code> | "
        f"👥 <b>Refer:</b> <code>{cfg['currency']}{cfg['refer_bonus']}</code> | "
        f"💸 <b>Min WD:</b> <code>{cfg['currency']}{cfg['min_withdraw']}</code>"
    )
    rows = [
        [{"text": "🖼 CHANGE BANNER PHOTO", "callback_data": "adm_photo", "style": "success"}],
        [{"text": "📝 EDIT BANNER TEXT", "callback_data": "adm_btext", "style": "primary"}, {"text": "💬 EDIT BOTTOM TEXT", "callback_data": "adm_ntext", "style": "primary"}],
        [{"text": f"🟢 ACTIVE ({act_cnt})", "callback_data": "adm_act_list", "style": "success"}, {"text": f"🔴 DOWN ({dwn_cnt})", "callback_data": "adm_dwn_list", "style": "danger"}],
        [{"text": f"📐 1 LINE ME: {cols} CHANNEL", "callback_data": "adm_cols_menu", "style": "primary"}],
        [{"text": "🔗 HOW TO EARN LINK", "callback_data": "adm_hlink", "style": "primary"}, {"text": "💰 RATES & MIN WD", "callback_data": "adm_rates", "style": "primary"}],
        [{"text": "🎟 ADD GIFT STOCK", "callback_data": "adm_stock", "style": "success"}, {"text": "📢 BROADCAST ALL", "callback_data": "adm_bcast", "style": "danger"}]
    ]
    if is_master:
        rows.append([
            {"text": "🔑 GENERATE CLIENT CODE", "callback_data": "mstr_genkey", "style": "success"},
            {"text": f"🤖 CLIENT BOTS ({len(DB['clones'])})", "callback_data": "mstr_clones", "style": "primary"}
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
    return f"<b>{title}</b>\n━━━━━━━━━━━━━━━━━━━━\n\n{body}", {"inline_keyboard": rows}

# ==============================================================================
# PART 1: CLIENT CLONE BOT ENGINE
# ==============================================================================
def get_c_user(clone_id, uid, name="User"):
    c = DB["clones"][clone_id]
    suid = str(uid)
    if suid not in c["users"]:
        c["users"][suid] = {
            "name": name, "bal": 0.0, "refs": 0, "ref_by": "", "ref_paid": False,
            "last_bonus": "", "payout_upi": "", "step": None,
            "pending_ch": None,
            "gate_photo_id": None, "gate_note_id": None
        }
        save_db()
    return c["users"][suid]

async def clone_open_menu(clone_id, cid, uid):
    c = DB["clones"][clone_id]
    token, cfg = c["token"], c["config"]
    u = get_c_user(clone_id, uid)
    cur = cfg["currency"]
    ref_b = float(cfg["refer_bonus"])
    ref_by = u.get("ref_by")
    if ref_by and not u.get("ref_paid") and ref_by in c["users"]:
        u["ref_paid"] = True
        c["users"][ref_by]["bal"] += ref_b
        c["users"][ref_by]["refs"] += 1
        save_db()
        await send_msg(token, int(ref_by), f"🎉 <b>New Referral Joined!</b>\n+<b>{cur}{ref_b}</b> added!")

    txt = f"💫 <b>Welcome To Refer Earn Bot!</b>\n\n<b>How to Earn ➔</b> <a href='{cfg['how_link']}'>[ CLICK HERE ]</a>"
    await send_msg(token, cid, txt, main_menu_kb())

async def clone_gate_or_menu(clone_id, cid, uid, name):
    c = DB["clones"][clone_id]
    token, cfg = c["token"], c["config"]
    u = get_c_user(clone_id, uid, name)

    await delete_msg(token, cid, u.get("gate_photo_id"))
    await delete_msg(token, cid, u.get("gate_note_id"))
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

    cap = f"{cfg['banner_text']}{tag}"
    r_p = await send_photo(token, cid, cfg["banner_img"], cap, build_channel_grid(cfg, target))
    r_n = await send_msg(token, cid, cfg["note_text"])
    if r_p.get("ok"):
        u["gate_photo_id"] = r_p["result"]["message_id"]
    if r_n.get("ok"):
        u["gate_note_id"] = r_n["result"]["message_id"]
    save_db()

async def run_clone_worker(clone_id):
    offset = 0
    while clone_id in DB["clones"] and DB["clones"][clone_id].get("active", True):
        c = DB["clones"][clone_id]
        token = c["token"]
        cfg = c["config"]
        admins = {int(c["admin_id"]), MASTER_ADMIN_ID}
        try:
            res = await tg_api(token, "getUpdates", {"offset": offset, "timeout": 25})
            if not res.get("ok"):
                await asyncio.sleep(5)
                continue
            for upd in res.get("result", []):
                offset = upd["update_id"] + 1
                if "message" in upd:
                    msg = upd["message"]
                    cid = msg["chat"]["id"]
                    uid = msg["from"]["id"]
                    name = msg["from"].get("first_name", "User")
                    u = get_c_user(clone_id, uid, name)
                    step = u.get("step")

                    # Forward-to-Add Channel Handler (Step 1: Receive Forwarded Post)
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
                            continue

                    if "photo" in msg and uid in admins and step == "adm_photo":
                        cfg["banner_img"] = msg["photo"][-1]["file_id"]
                        u["step"] = None
                        save_db()
                        t, k = admin_dashboard_ui(cfg, c["users"], c["stock"], f"@{c.get('username')}")
                        await send_msg(token, cid, f"✅ <b>Banner Photo Updated!</b>\n\n{t}", k)
                        continue

                    if "text" not in msg:
                        continue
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
                        continue

                    if uid in admins:
                        if text == "/admin":
                            u["step"] = None
                            save_db()
                            t, k = admin_dashboard_ui(cfg, c["users"], c["stock"], f"@{c.get('username')}")
                            await send_msg(token, cid, t, k)
                            continue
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
                            continue
                        if step == "adm_btext":
                            cfg["banner_text"] = text
                            u["step"] = None
                            save_db()
                            t, k = admin_dashboard_ui(cfg, c["users"], c["stock"], f"@{c.get('username')}")
                            await send_msg(token, cid, f"✅ <b>Banner Text Updated!</b>\n\n{t}", k)
                            continue
                        if step == "adm_ntext":
                            cfg["note_text"] = text
                            u["step"] = None
                            save_db()
                            t, k = admin_dashboard_ui(cfg, c["users"], c["stock"], f"@{c.get('username')}")
                            await send_msg(token, cid, f"✅ <b>Bottom Text Updated!</b>\n\n{t}", k)
                            continue
                        if step == "adm_hlink":
                            cfg["how_link"] = text.strip()
                            u["step"] = None
                            save_db()
                            t, k = admin_dashboard_ui(cfg, c["users"], c["stock"], f"@{c.get('username')}")
                            await send_msg(token, cid, f"✅ <b>Link Updated!</b>\n\n{t}", k)
                            continue
                        if step == "adm_rates":
                            u["step"] = None
                            parts = [x.strip() for x in text.split("|")]
                            if len(parts) == 3:
                                try:
                                    cfg["daily_bonus"] = float(parts[0])
                                    cfg["refer_bonus"] = float(parts[1])
                                    cfg["min_withdraw"] = float(parts[2])
                                    save_db()
                                except ValueError:
                                    pass
                            t, k = admin_dashboard_ui(cfg, c["users"], c["stock"], f"@{c.get('username')}")
                            await send_msg(token, cid, f"✅ <b>Rates Updated!</b>\n\n{t}", k)
                            continue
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
                                    continue
                            else:
                                await send_msg(token, cid, "⚠️ Channel ka koi <b>post forward</b> karein ya manual format bhejein:\n<code>Channel Name | -1001234567890 | https://t.me/+xxxx</code>")
                                continue
                            t, k = channel_mgr_ui(cfg, mode)
                            await send_msg(token, cid, f"✅ <b>Channel Added!</b>\n\n{t}", k)
                            continue
                        if step == "adm_stock":
                            u["step"] = None
                            codes = [x.strip() for x in text.split() if x.strip()]
                            c["stock"].extend(codes)
                            save_db()
                            t, k = admin_dashboard_ui(cfg, c["users"], c["stock"], f"@{c.get('username')}")
                            await send_msg(token, cid, f"✅ Added <b>{len(codes)}</b> codes!\n\n{t}", k)
                            continue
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
                            continue

                    if text.startswith("/start"):
                        u["step"] = None
                        parts = text.split(" ", 1)
                        if len(parts) > 1 and parts[1].isdigit() and parts[1] != str(uid) and not u.get("ref_by"):
                            if parts[1] in c["users"]:
                                u["ref_by"] = parts[1]
                                save_db()
                        if uid == int(c["admin_id"]):
                            t, k = admin_dashboard_ui(cfg, c["users"], c["stock"], f"@{c.get('username')}")
                            await send_msg(token, cid, f"👑 <b>WELCOME ADMIN!</b>\nAapka control panel niche ready hai (User view dekhne ke liye /user bhejein):\n\n{t}", k)
                            continue
                        await clone_gate_or_menu(clone_id, cid, uid, name)
                        continue

                    if text == "/user" and uid in admins:
                        await clone_gate_or_menu(clone_id, cid, uid, name)
                        continue

                    if await get_unjoined_from(token, uid, cfg.get("active_channels", [])) or await get_unjoined_from(token, uid, cfg.get("down_channels", [])):
                        await clone_gate_or_menu(clone_id, cid, uid, name)
                        continue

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
                            for adm in admins:
                                await send_msg(token, adm, f"💸 <b>WITHDRAWAL (@{c.get('username')})</b>\n👤 {name} (<code>{uid}</code>)\n💰 <b>{cur}{amt:.2f}</b>\n🏦 <code>{u['payout_upi']}</code>")
                            await send_msg(token, cid, f"✅ <b>Withdrawal Submitted!</b>\nAmount: <code>{cur}{amt:.2f}</code>", main_menu_kb())
                    elif text == "💰 Balance":
                        upi = u.get("payout_upi") or "Not Set"
                        await send_msg(token, cid, f"💰 <b>ACCOUNT SUMMARY</b>\n━━━━━━━━━━━━━━━━━━━━\n👤 <b>Name:</b> {name}\n💵 <b>Balance:</b> <code>{cur}{u['bal']:.2f}</code>\n👥 <b>Referrals:</b> <code>{u['refs']}</code>\n🏦 <b>Payout:</b> <code>{upi}</code>", main_menu_kb())
                    elif text == "🌔 Refer Earn":
                        link = f"https://t.me/{c.get('username', 'Bot')}?start={uid}"
                        await send_msg(token, cid, f"🌔 <b>REFER &amp; EARN</b>\n━━━━━━━━━━━━━━━━━━━━\n💸 Per Refer: <b>{cur}{cfg['refer_bonus']}</b>\n👥 Total: <b>{u['refs']}</b>\n\n🔗 <code>{link}</code>", main_menu_kb())
                    elif text == "🎁 Bonus":
                        today = datetime.now(IST).strftime("%Y-%m-%d")
                        if u.get("last_bonus") == today:
                            await send_msg(token, cid, "⏳ <b>Daily Bonus Already Claimed!</b>", main_menu_kb())
                        else:
                            db_amt = float(cfg["daily_bonus"])
                            u["last_bonus"] = today
                            u["bal"] += db_amt
                            cline = ""
                            if c["stock"]:
                                cline = f"\n🎟 <b>Gift Code:</b> <code>{c['stock'].pop(0)}</code>"
                            save_db()
                            await send_msg(token, cid, f"🎁 <b>BONUS CLAIMED!</b>\n✅ Added: <b>{cur}{db_amt}</b>{cline}\n💰 Balance: <code>{cur}{u['bal']:.2f}</code>", main_menu_kb())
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
                    await tg_api(token, "answerCallbackQuery", {"callback_query_id": cb["id"]})

                    if data == "verify_joined":
                        await clone_gate_or_menu(clone_id, cid, uid, name)
                        continue
                    if uid not in admins:
                        continue
                    u = get_c_user(clone_id, uid, name)
                    if data == "adm_home":
                        u["step"] = None
                        save_db()
                        t, k = admin_dashboard_ui(cfg, c["users"], c["stock"], f"@{c.get('username')}")
                        await tg_api(token, "editMessageText", {"chat_id": cid, "message_id": mid, "text": t, "parse_mode": "HTML", "reply_markup": k})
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
                        await tg_api(token, "editMessageText", {"chat_id": cid, "message_id": mid, "text": "🖼 <b>SEND NEW BANNER PHOTO NOW:</b>", "parse_mode": "HTML"})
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
                        await tg_api(token, "editMessageText", {"chat_id": cid, "message_id": mid, "text": "💰 <b>FORMAT:</b> <code>DailyBonus | ReferBonus | MinWithdraw</code>", "parse_mode": "HTML"})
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
        except asyncio.CancelledError:
            break
        except Exception as e:
            print(f"CloneErr({clone_id}):", e)
            await asyncio.sleep(4)

def start_clone_task(clone_id):
    if clone_id in RUNNING_TASKS and not RUNNING_TASKS[clone_id].done():
        return
    RUNNING_TASKS[clone_id] = asyncio.create_task(run_clone_worker(clone_id))

# ==============================================================================
# PART 2: MASTER BOT
# ==============================================================================
def get_m_user(uid, name="User"):
    suid = str(uid)
    if suid not in DB["master_users"]:
        DB["master_users"][suid] = {
            "name": name, "bal": 0.0, "refs": 0, "ref_by": "", "ref_paid": False,
            "last_bonus": "", "payout_upi": "", "step": None,
            "pending_ch": None,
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
        f"━━━━━━━━━━━━━━━━━━━━\n"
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

async def master_open_menu(cid, uid):
    cfg = DB["master_cfg"]
    u = get_m_user(uid)
    cur = cfg["currency"]
    ref_b = float(cfg["refer_bonus"])
    ref_by = u.get("ref_by")
    if ref_by and not u.get("ref_paid") and ref_by in DB["master_users"]:
        u["ref_paid"] = True
        DB["master_users"][ref_by]["bal"] += ref_b
        DB["master_users"][ref_by]["refs"] += 1
        save_db()
        await send_msg(MASTER_BOT_TOKEN, int(ref_by), f"🎉 <b>New Referral Joined!</b>\n+<b>{cur}{ref_b}</b> added!")

    txt = f"💫 <b>Welcome To Refer Earn Bot!</b>\n\n<b>How to Earn ➔</b> <a href='{cfg['how_link']}'>[ CLICK HERE ]</a>"
    await send_msg(MASTER_BOT_TOKEN, cid, txt, main_menu_kb())

async def master_gate_or_menu(cid, uid, name):
    cfg = DB["master_cfg"]
    u = get_m_user(uid, name)

    await delete_msg(MASTER_BOT_TOKEN, cid, u.get("gate_photo_id"))
    await delete_msg(MASTER_BOT_TOKEN, cid, u.get("gate_note_id"))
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

    cap = f"{cfg['banner_text']}{tag}"
    r_p = await send_photo(MASTER_BOT_TOKEN, cid, cfg["banner_img"], cap, build_channel_grid(cfg, target))
    r_n = await send_msg(MASTER_BOT_TOKEN, cid, cfg["note_text"])
    if r_p.get("ok"):
        u["gate_photo_id"] = r_p["result"]["message_id"]
    if r_n.get("ok"):
        u["gate_note_id"] = r_n["result"]["message_id"]
    save_db()

def generate_secret_key():
    rand_part = "".join(random.choices(string.ascii_uppercase + string.digits, k=6))
    code = f"KING-{rand_part}"
    DB["keys"].append(code)
    save_db()
    return code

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
                if "message" in upd:
                    msg = upd["message"]
                    cid = msg["chat"]["id"]
                    uid = msg["from"]["id"]
                    name = msg["from"].get("first_name", "User")
                    u = get_m_user(uid, name)
                    b = get_builder(uid, name)
                    cfg = DB["master_cfg"]
                    step = u.get("step")

                    # Master Forward-to-Add Channel Handler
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
                            continue

                    if "photo" in msg and uid == MASTER_ADMIN_ID and step == "adm_photo":
                        cfg["banner_img"] = msg["photo"][-1]["file_id"]
                        u["step"] = None
                        save_db()
                        t, k = admin_dashboard_ui(cfg, DB["master_users"], DB["master_stock"], "MASTER BOT", is_master=True)
                        await send_msg(MASTER_BOT_TOKEN, cid, f"✅ <b>Banner Photo Updated!</b>\n\n{t}", k)
                        continue

                    if "text" not in msg:
                        continue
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
                        continue

                    if text in DB["keys"]:
                        DB["keys"].remove(text)
                        b["unlocked"] = True
                        b["step"] = None
                        save_db()
                        t, k = builder_setup_ui(uid)
                        await send_msg(MASTER_BOT_TOKEN, cid, t, k)
                        continue

                    if b.get("unlocked"):
                        if b.get("step") == "bld_token":
                            b["step"] = None
                            check = await tg_api(text, "getMe", {})
                            if not check.get("ok"):
                                save_db()
                                await send_msg(MASTER_BOT_TOKEN, cid, "❌ <b>Invalid Bot Token!</b> @BotFather se sahi token bhejein:")
                                continue
                            b["pending_token"] = text
                            b["pending_username"] = check["result"].get("username", "Bot")
                            save_db()
                            t, k = builder_setup_ui(uid)
                            await send_msg(MASTER_BOT_TOKEN, cid, f"✅ <b>Bot Verified: @{b['pending_username']}</b>\n\n{t}", k)
                            continue

                        if b.get("step") == "bld_admin":
                            b["step"] = None
                            if not text.isdigit():
                                save_db()
                                await send_msg(MASTER_BOT_TOKEN, cid, "⚠️ <b>Sirf numeric Telegram ID bhejein</b> (e.g. <code>8853022207</code>):")
                                continue
                            b["pending_admin_id"] = text
                            save_db()
                            t, k = builder_setup_ui(uid)
                            await send_msg(MASTER_BOT_TOKEN, cid, f"✅ <b>Admin ID Set: <code>{text}</code></b>\n\n{t}", k)
                            continue

                    if uid == MASTER_ADMIN_ID:
                        if text == "/genkey":
                            new_k = generate_secret_key()
                            await send_msg(
                                MASTER_BOT_TOKEN, cid,
                                f"🔑 <b>NEW CLIENT CODE WORD GENERATED!</b>\n"
                                f"━━━━━━━━━━━━━━━━━━━━\n"
                                f"Tap to Copy:\n<code>{new_k}</code>\n\n"
                                f"<i>Jise bot chahiye use ye code bhej dein—bot me ye code dalte hi uske samne Add Bot Token aur Set Admin ID ke option khul jayenge!</i>"
                            )
                            continue
                        if text == "/admin":
                            u["step"] = None
                            save_db()
                            t, k = admin_dashboard_ui(cfg, DB["master_users"], DB["master_stock"], "MASTER BOT", is_master=True)
                            await send_msg(MASTER_BOT_TOKEN, cid, t, k)
                            continue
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
                            continue
                        if step == "adm_btext":
                            cfg["banner_text"] = text
                            u["step"] = None
                            save_db()
                            t, k = admin_dashboard_ui(cfg, DB["master_users"], DB["master_stock"], "MASTER BOT", is_master=True)
                            await send_msg(MASTER_BOT_TOKEN, cid, f"✅ <b>Banner Text Updated!</b>\n\n{t}", k)
                            continue
                        if step == "adm_ntext":
                            cfg["note_text"] = text
                            u["step"] = None
                            save_db()
                            t, k = admin_dashboard_ui(cfg, DB["master_users"], DB["master_stock"], "MASTER BOT", is_master=True)
                            await send_msg(MASTER_BOT_TOKEN, cid, f"✅ <b>Bottom Text Updated!</b>\n\n{t}", k)
                            continue
                        if step == "adm_hlink":
                            cfg["how_link"] = text
                            u["step"] = None
                            save_db()
                            t, k = admin_dashboard_ui(cfg, DB["master_users"], DB["master_stock"], "MASTER BOT", is_master=True)
                            await send_msg(MASTER_BOT_TOKEN, cid, f"✅ <b>Link Updated!</b>\n\n{t}", k)
                            continue
                        if step == "adm_rates":
                            u["step"] = None
                            parts = [x.strip() for x in text.split("|")]
                            if len(parts) == 3:
                                try:
                                    cfg["daily_bonus"] = float(parts[0])
                                    cfg["refer_bonus"] = float(parts[1])
                                    cfg["min_withdraw"] = float(parts[2])
                                    save_db()
                                except ValueError:
                                    pass
                            t, k = admin_dashboard_ui(cfg, DB["master_users"], DB["master_stock"], "MASTER BOT", is_master=True)
                            await send_msg(MASTER_BOT_TOKEN, cid, f"✅ <b>Rates Updated!</b>\n\n{t}", k)
                            continue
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
                                    continue
                            else:
                                await send_msg(MASTER_BOT_TOKEN, cid, "⚠️ Channel ka koi <b>post forward</b> karein ya manual format bhejein:\n<code>Channel Name | -1001234567890 | https://t.me/+xxxx</code>")
                                continue
                            t, k = channel_mgr_ui(cfg, mode)
                            await send_msg(MASTER_BOT_TOKEN, cid, f"✅ <b>Channel Added!</b>\n\n{t}", k)
                            continue
                        if step == "adm_stock":
                            u["step"] = None
                            codes = [x.strip() for x in text.split() if x.strip()]
                            DB["master_stock"].extend(codes)
                            save_db()
                            t, k = admin_dashboard_ui(cfg, DB["master_users"], DB["master_stock"], "MASTER BOT", is_master=True)
                            await send_msg(MASTER_BOT_TOKEN, cid, f"✅ Added <b>{len(codes)}</b> codes!\n\n{t}", k)
                            continue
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
                            continue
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
                            continue

                    if text.startswith("/start"):
                        u["step"] = None
                        parts = text.split(" ", 1)
                        if len(parts) > 1 and parts[1].isdigit() and parts[1] != str(uid) and not u.get("ref_by"):
                            if parts[1] in DB["master_users"]:
                                u["ref_by"] = parts[1]
                                save_db()
                        await master_gate_or_menu(cid, uid, name)
                        continue

                    if await get_unjoined_from(MASTER_BOT_TOKEN, uid, cfg.get("active_channels", [])) or await get_unjoined_from(MASTER_BOT_TOKEN, uid, cfg.get("down_channels", [])):
                        await master_gate_or_menu(cid, uid, name)
                        continue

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
                            await send_msg(MASTER_BOT_TOKEN, MASTER_ADMIN_ID, f"💸 <b>WITHDRAWAL</b>\n👤 {name} (<code>{uid}</code>)\n💰 <b>{cur}{amt:.2f}</b>\n🏦 <code>{u['payout_upi']}</code>")
                            await send_msg(MASTER_BOT_TOKEN, cid, f"✅ <b>Withdrawal Submitted!</b>\nAmount: <code>{cur}{amt:.2f}</code>", main_menu_kb())
                    elif text == "💰 Balance":
                        upi = u.get("payout_upi") or "Not Set"
                        await send_msg(MASTER_BOT_TOKEN, cid, f"💰 <b>ACCOUNT SUMMARY</b>\n━━━━━━━━━━━━━━━━━━━━\n👤 <b>Name:</b> {name}\n💵 <b>Balance:</b> <code>{cur}{u['bal']:.2f}</code>\n👥 <b>Referrals:</b> <code>{u['refs']}</code>\n🏦 <b>Payout:</b> <code>{upi}</code>", main_menu_kb())
                    elif text == "🌔 Refer Earn":
                        link = f"https://t.me/{master_uname}?start={uid}"
                        await send_msg(MASTER_BOT_TOKEN, cid, f"🌔 <b>REFER &amp; EARN</b>\n━━━━━━━━━━━━━━━━━━━━\n💸 Per Refer: <b>{cur}{cfg['refer_bonus']}</b>\n👥 Total: <b>{u['refs']}</b>\n\n🔗 <code>{link}</code>", main_menu_kb())
                    elif text == "🎁 Bonus":
                        today = datetime.now(IST).strftime("%Y-%m-%d")
                        if u.get("last_bonus") == today:
                            await send_msg(MASTER_BOT_TOKEN, cid, "⏳ <b>Daily Bonus Already Claimed!</b>", main_menu_kb())
                        else:
                            db_amt = float(cfg["daily_bonus"])
                            u["last_bonus"] = today
                            u["bal"] += db_amt
                            cline = ""
                            if DB["master_stock"]:
                                cline = f"\n🎟 <b>Gift Code:</b> <code>{DB['master_stock'].pop(0)}</code>"
                            save_db()
                            await send_msg(MASTER_BOT_TOKEN, cid, f"🎁 <b>BONUS CLAIMED!</b>\n✅ Added: <b>{cur}{db_amt}</b>{cline}\n💰 Balance: <code>{cur}{u['bal']:.2f}</code>", main_menu_kb())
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
                    await tg_api(MASTER_BOT_TOKEN, "answerCallbackQuery", {"callback_query_id": cb["id"]})

                    if data == "verify_joined":
                        await master_gate_or_menu(cid, uid, name)
                        continue

                    if b.get("unlocked"):
                        if data == "bld_set_token":
                            b["step"] = "bld_token"
                            save_db()
                            await tg_api(MASTER_BOT_TOKEN, "editMessageText", {"chat_id": cid, "message_id": mid, "text": "🤖 <b>STEP 1: SEND YOUR BOT TOKEN</b>\n\n@BotFather se apna token copy karke bhejein:", "parse_mode": "HTML"})
                            continue
                        if data == "bld_set_admin":
                            b["step"] = "bld_admin"
                            save_db()
                            await tg_api(MASTER_BOT_TOKEN, "editMessageText", {"chat_id": cid, "message_id": mid, "text": f"🆔 <b>STEP 2: SEND ADMIN NUMERIC ID</b>\n\nAapki ID: <code>{uid}</code>\n(Yehi ID ya jise Admin banana hai uski ID bhejein):", "parse_mode": "HTML"})
                            continue
                        if data == "bld_launch":
                            tok = b.get("pending_token")
                            adm = b.get("pending_admin_id")
                            uname = b.get("pending_username")
                            if not tok or not adm:
                                continue
                            clone_id = tok.split(":")[0]
                            if clone_id not in DB["clones"]:
                                DB["clones"][clone_id] = {
                                    "token": tok,
                                    "username": uname,
                                    "admin_id": int(adm),
                                    "owner_uid": uid,
                                    "active": True,
                                    "config": json.loads(json.dumps(DEFAULT_BOT_CFG)),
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

                            await send_msg(MASTER_BOT_TOKEN, MASTER_ADMIN_ID, f"🆕 <b>NEW CLIENT BOT ACTIVATED!</b>\n🤖 @{uname}\n👤 Owner: {name} (<code>{uid}</code>)\n🆔 Admin: <code>{adm}</code>")

                            done_txt = (
                                f"🎉 <b>CONGRATULATIONS! AAPKA BOT LIVE HO GAYA HAI!</b>\n"
                                f"━━━━━━━━━━━━━━━━━━━━\n"
                                f"🤖 <b>Bot:</b> @{uname}\n"
                                f"🆔 <b>Admin ID:</b> <code>{adm}</code>\n\n"
                                f"👉 Ab niche button se apna bot khol kar <b>/start</b> dabayein—aapko <b>/admin</b> likhne ki zarurat nahi padegi, seedhe <b>Admin Control Panel</b> mil jayega jahan se aap Channels, Banner aur Text sab badal sakte hain!"
                            )
                            await tg_api(MASTER_BOT_TOKEN, "editMessageText", {"chat_id": cid, "message_id": mid, "text": done_txt, "parse_mode": "HTML", "reply_markup": {"inline_keyboard": [[{"text": f"🚀 OPEN @{uname} ADMIN PANEL", "url": f"https://t.me/{uname}", "style": "success"}]]}})
                            continue

                    if uid != MASTER_ADMIN_ID:
                        continue

                    if data == "adm_home":
                        u["step"] = None
                        save_db()
                        t, k = admin_dashboard_ui(cfg, DB["master_users"], DB["master_stock"], "MASTER BOT", is_master=True)
                        await tg_api(MASTER_BOT_TOKEN, "editMessageText", {"chat_id": cid, "message_id": mid, "text": t, "parse_mode": "HTML", "reply_markup": k})
                    elif data == "mstr_genkey":
                        new_k = generate_secret_key()
                        kb = {"inline_keyboard": [[{"text": "⬅️ BACK TO ADMIN", "callback_data": "adm_home", "style": "primary"}]]}
                        await tg_api(MASTER_BOT_TOKEN, "editMessageText", {"chat_id": cid, "message_id": mid, "text": f"🔑 <b>CLIENT SECRET CODE WORD:</b>\n\n<code>{new_k}</code>\n\n<i>Is code ko client ko bhej dein—wo bot me ye code dalega to uske samne Add Bot Token aur Set Admin ID ke option khul jayenge.</i>", "parse_mode": "HTML", "reply_markup": kb})
                    elif data == "mstr_clones":
                        lines = [f"• @{co.get('username')} | Users: <code>{len(co['users'])}</code> | Admin: <code>{co['admin_id']}</code>" for co in DB["clones"].values()]
                        body = "\n".join(lines) if lines else "<i>Abhi koi client bot active nahi hai.</i>"
                        kb = {"inline_keyboard": [
                            [{"text": "📢 GLOBAL BROADCAST (ALL CLIENT BOTS)", "callback_data": "mstr_gbcast", "style": "danger"}],
                            [{"text": "⬅️ BACK TO ADMIN", "callback_data": "adm_home", "style": "primary"}]
                        ]}
                        await tg_api(MASTER_BOT_TOKEN, "editMessageText", {"chat_id": cid, "message_id": mid, "text": f"🤖 <b>ACTIVE CLIENT BOTS ({len(DB['clones'])})</b>\n━━━━━━━━━━━━━━━━━━━━\n\n{body}", "parse_mode": "HTML", "reply_markup": kb})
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
                        await tg_api(MASTER_BOT_TOKEN, "editMessageText", {"chat_id": cid, "message_id": mid, "text": "🖼 <b>SEND NEW BANNER PHOTO NOW:</b>", "parse_mode": "HTML"})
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
                        await tg_api(MASTER_BOT_TOKEN, "editMessageText", {"chat_id": cid, "message_id": mid, "text": "💰 <b>FORMAT:</b> <code>DailyBonus | ReferBonus | MinWithdraw</code>", "parse_mode": "HTML"})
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
        except Exception as e:
            print("MasterErr:", e)
            await asyncio.sleep(3)

async def main():
    app = web.Application()
    app.router.add_get("/", lambda r: web.Response(text=f"Bot Factory Active ({len(DB['clones'])} clones)"))
    app.router.add_get("/ping", lambda r: web.json_response({"status": "alive", "clones": len(RUNNING_TASKS), "uptime": format_uptime()}))
    runner = web.AppRunner(app)
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", int(os.environ.get("PORT", 8080))).start()
    asyncio.create_task(keep_alive_pinger())
    await poll_master()

if __name__ == "__main__":
    asyncio.run(main())
