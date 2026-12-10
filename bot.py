import os, json, asyncio
from datetime import datetime, timezone, timedelta
from aiohttp import web, ClientSession

BOT_TOKEN = os.environ.get("BOT_TOKEN", "YOUR_NEW_BOT_TOKEN").strip()
ADMIN_ID = int(os.environ.get("ADMIN_ID", "8853022207"))
TG_API = f"https://api.telegram.org/bot{BOT_TOKEN}"
IST = timezone(timedelta(hours=5, minutes=30))
DB_FILE = "refer_bot_db.json"

DEFAULT_CONFIG = {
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
    "active_channels": [
        {"id": -1003942790406, "name": "MAIN HUB", "link": "https://t.me/+25wehwsKm4RlNTU1"},
        {"id": -1003795704373, "name": "GIFT CODES", "link": "https://t.me/+OHBkjRv0udI4MzNl"},
    ],
    "down_channels": [
        {"id": -1004478369059, "name": "VIP BACKUP 1", "link": "https://t.me/+k31Nqng40Pc3ZThl"},
        {"id": -1003860473624, "name": "VIP BACKUP 2", "link": "https://t.me/+RwHmeJ0mV1tiNzVl"},
    ]
}

def load_db():
    if os.path.exists(DB_FILE):
        try:
            with open(DB_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                cfg = dict(DEFAULT_CONFIG)
                cfg.update(data.get("config", {}))
                data["config"] = cfg
                return data
        except Exception:
            pass
    return {"config": dict(DEFAULT_CONFIG), "users": {}, "stock": [], "bot_username": ""}

DB = load_db()
CFG = DB["config"]

def save_db():
    try:
        DB["config"] = CFG
        with open(DB_FILE, "w", encoding="utf-8") as f:
            json.dump(DB, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print("DBSaveErr:", e)

def get_user(uid, name="User"):
    suid = str(uid)
    if suid not in DB["users"]:
        DB["users"][suid] = {
            "name": name,
            "bal": 0.0,
            "refs": 0,
            "ref_by": "",
            "ref_paid": False,
            "last_bonus": "",
            "payout_upi": "",
            "step": None,
            "gate_photo_id": None,
            "gate_note_id": None
        }
        save_db()
    return DB["users"][suid]

async def api(method, payload):
    async with ClientSession() as cs:
        async with cs.post(f"{TG_API}/{method}", json=payload, timeout=30) as r:
            return await r.json()

async def send_msg(cid, text, markup=None):
    p = {
        "chat_id": cid,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True
    }
    if markup:
        p["reply_markup"] = markup
    return await api("sendMessage", p)

async def send_photo(cid, photo, caption, markup=None):
    p = {
        "chat_id": cid,
        "photo": photo,
        "caption": caption,
        "parse_mode": "HTML"
    }
    if markup:
        p["reply_markup"] = markup
    res = await api("sendPhoto", p)
    if not res.get("ok"):
        return await send_msg(cid, caption, markup)
    return res

async def delete_msg(cid, mid):
    if mid:
        try:
            await api("deleteMessage", {"chat_id": cid, "message_id": int(mid)})
        except Exception:
            pass

# Check specific channel list (returns only unjoined channels)
async def get_unjoined_from(uid, ch_list):
    unjoined = []
    for ch in ch_list:
        try:
            res = await api("getChatMember", {"chat_id": int(ch["id"]), "user_id": int(uid)})
            st = res.get("result", {}).get("status", "left")
            if st not in ("member", "administrator", "creator"):
                unjoined.append(ch)
        except Exception as e:
            print(f"JoinCheckErr({ch['id']}):", e)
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

async def open_main_menu(cid, uid):
    u = get_user(uid)
    cur = CFG["currency"]
    ref_b = float(CFG["refer_bonus"])
    ref_by = u.get("ref_by")
    if ref_by and not u.get("ref_paid") and ref_by in DB["users"]:
        u["ref_paid"] = True
        DB["users"][ref_by]["bal"] += ref_b
        DB["users"][ref_by]["refs"] += 1
        save_db()
        await send_msg(
            int(ref_by),
            f"🎉 <b>New Referral Joined!</b>\n+<b>{cur}{ref_b}</b> added to your balance!"
        )

    txt = (
        f"💫 <b>Welcome To Refer Earn Bot!</b>\n\n"
        f"<b>How to Earn ➔</b> <a href='{CFG['how_link']}'>[ CLICK HERE ]</a>"
    )
    await send_msg(cid, txt, main_menu_kb())

# 2-Part Priority Gate: Pehle Active Channels, phir Down Channels
async def show_gate_or_menu(cid, uid, name):
    u = get_user(uid, name)
    await delete_msg(cid, u.get("gate_photo_id"))
    await delete_msg(cid, u.get("gate_note_id"))
    u["gate_photo_id"] = None
    u["gate_note_id"] = None

    # Part 1: Pehle Active Channels check karein
    unjoined_active = await get_unjoined_from(uid, CFG.get("active_channels", []))
    if unjoined_active:
        target_list = unjoined_active
        part_tag = ""
    else:
        # Part 2: Saare Active join hain, ab Down Channels check karein
        unjoined_down = await get_unjoined_from(uid, CFG.get("down_channels", []))
        if unjoined_down:
            target_list = unjoined_down
            part_tag = "\n\n🔥 <b>FINAL STEP • BACKUP CHANNELS:</b>"
        else:
            save_db()
            await open_main_menu(cid, uid)
            return

    btns = [[{"text": "👥 Join", "url": ch["link"], "style": "primary"}] for ch in target_list]
    btns.append([{"text": "✅ Continue", "callback_data": "verify_joined", "style": "success"}])

    cap = f"{CFG['banner_text']}{part_tag}"
    r_photo = await send_photo(cid, CFG["banner_img"], cap, {"inline_keyboard": btns})
    r_note = await send_msg(cid, CFG["note_text"])

    if r_photo.get("ok"):
        u["gate_photo_id"] = r_photo["result"]["message_id"]
    if r_note.get("ok"):
        u["gate_note_id"] = r_note["result"]["message_id"]
    save_db()

# --- ADMIN CONTROL PANEL (/admin) ---
def admin_panel_ui():
    act_cnt = len(CFG.get("active_channels", []))
    dwn_cnt = len(CFG.get("down_channels", []))
    txt = (
        f"⚙️ <b>VIP BOT ADMIN CONTROL PANEL</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"🟢 <b>Part 1 (Active Channels):</b> <code>{act_cnt}</code>\n"
        f"🔴 <b>Part 2 (Down Channels):</b> <code>{dwn_cnt}</code>\n"
        f"👥 <b>Total Users:</b> <code>{len(DB['users'])}</code> | 🎟 <b>Stock:</b> <code>{len(DB['stock'])}</code>\n"
        f"💰 <b>Bonus:</b> <code>{CFG['currency']}{CFG['daily_bonus']}</code> | "
        f"👥 <b>Refer:</b> <code>{CFG['currency']}{CFG['refer_bonus']}</code> | "
        f"💸 <b>Min WD:</b> <code>{CFG['currency']}{CFG['min_withdraw']}</code>"
    )
    kb = {
        "inline_keyboard": [
            [{"text": "🖼 CHANGE BANNER PHOTO", "callback_data": "adm_photo", "style": "success"}],
            [{"text": "📝 EDIT BANNER TEXT", "callback_data": "adm_btext", "style": "primary"}, {"text": "💬 EDIT BOTTOM TEXT", "callback_data": "adm_ntext", "style": "primary"}],
            [{"text": f"🟢 ACTIVE CHANNELS ({act_cnt})", "callback_data": "adm_act_list", "style": "success"}, {"text": f"🔴 DOWN CHANNELS ({dwn_cnt})", "callback_data": "adm_dwn_list", "style": "danger"}],
            [{"text": "🔗 HOW TO EARN LINK", "callback_data": "adm_hlink", "style": "primary"}, {"text": "💰 RATES & MIN WD", "callback_data": "adm_rates", "style": "primary"}],
            [{"text": "🎟 ADD GIFT STOCK", "callback_data": "adm_stock", "style": "success"}, {"text": "📢 BROADCAST ALL", "callback_data": "adm_bcast", "style": "danger"}]
        ]
    }
    return txt, kb

def channel_mgr_ui(mode):
    is_act = (mode == "active")
    key = "active_channels" if is_act else "down_channels"
    ch_list = CFG.get(key, [])
    title = "🟢 PART 1 • ACTIVE CHANNELS (Pehle Ye Dikhenge)" if is_act else "🔴 PART 2 • DOWN / BACKUP CHANNELS (Baad Me Ye Dikhenge)"
    
    lines = []
    rows = []
    for i, ch in enumerate(ch_list):
        lines.append(f"<b>{i+1}. {ch.get('name', 'Channel')}</b>\n   🆔 <code>{ch['id']}</code> | 🔗 {ch['link']}")
        move_btn = {"text": "⬇️ Move to Down", "callback_data": f"adm_mv_{mode}_{i}", "style": "primary"} if is_act else {"text": "⬆️ Move to Active", "callback_data": f"adm_mv_{mode}_{i}", "style": "success"}
        del_btn = {"text": "🗑 Delete", "callback_data": f"adm_del_{mode}_{i}", "style": "danger"}
        rows.append([move_btn, del_btn])

    rows.append([{"text": f"➕ ADD {'ACTIVE' if is_act else 'DOWN'} CHANNEL", "callback_data": f"adm_add_{mode}", "style": "success"}])
    rows.append([{"text": "⬅️ BACK TO ADMIN", "callback_data": "adm_home", "style": "primary"}])
    
    body = "\n\n".join(lines) if lines else "<i>Abhi koi channel add nahi hai.</i>"
    return f"<b>{title}</b>\n━━━━━━━━━━━━━━━━━━━━\n\n{body}", {"inline_keyboard": rows}

async def handle_text(cid, uid, name, text):
    u = get_user(uid, name)
    step = u.get("step")

    # --- ADMIN COMMANDS & INPUTS ---
    if uid == ADMIN_ID:
        if text == "/admin":
            u["step"] = None
            save_db()
            txt, kb = admin_panel_ui()
            await send_msg(cid, txt, kb)
            return

        if step == "adm_btext":
            CFG["banner_text"] = text
            u["step"] = None
            save_db()
            txt, kb = admin_panel_ui()
            await send_msg(cid, f"✅ <b>Banner Text Updated!</b>\n\n{txt}", kb)
            return

        if step == "adm_ntext":
            CFG["note_text"] = text
            u["step"] = None
            save_db()
            txt, kb = admin_panel_ui()
            await send_msg(cid, f"✅ <b>Bottom Note Text Updated!</b>\n\n{txt}", kb)
            return

        if step == "adm_hlink":
            CFG["how_link"] = text.strip()
            u["step"] = None
            save_db()
            txt, kb = admin_panel_ui()
            await send_msg(cid, f"✅ <b>How To Earn Link Updated!</b>\n\n{txt}", kb)
            return

        if step == "adm_rates":
            u["step"] = None
            parts = [x.strip() for x in text.split("|")]
            if len(parts) == 3:
                try:
                    CFG["daily_bonus"] = float(parts[0])
                    CFG["refer_bonus"] = float(parts[1])
                    CFG["min_withdraw"] = float(parts[2])
                    save_db()
                except ValueError:
                    pass
            txt, kb = admin_panel_ui()
            await send_msg(cid, f"✅ <b>Rates Updated!</b>\n\n{txt}", kb)
            return

        if step in ("adm_add_active", "adm_add_down"):
            u["step"] = None
            mode = "active" if step == "adm_add_active" else "down"
            key = "active_channels" if mode == "active" else "down_channels"
            # Format: Name | -100xxxx | https://t.me/...
            parts = [x.strip() for x in text.split("|")]
            if len(parts) >= 3:
                try:
                    cname = parts[0]
                    ch_id = int(parts[1])
                    clink = parts[2]
                    CFG.setdefault(key, []).append({"id": ch_id, "name": cname, "link": clink})
                    save_db()
                except Exception as e:
                    await send_msg(cid, f"❌ <b>Format Error:</b> <code>{e}</code>")
                    return
            else:
                await send_msg(cid, "⚠️ <b>Galat Format!</b> Aise bhejein:\n<code>Channel Name | -1001234567890 | https://t.me/+xxxx</code>")
                return
            txt, kb = channel_mgr_ui(mode)
            await send_msg(cid, f"✅ <b>Channel Added!</b>\n\n{txt}", kb)
            return

        if step == "adm_stock":
            u["step"] = None
            codes = [c.strip() for c in text.split() if c.strip()]
            DB["stock"].extend(codes)
            save_db()
            txt, kb = admin_panel_ui()
            await send_msg(cid, f"✅ Added <b>{len(codes)}</b> Gift Codes!\n\n{txt}", kb)
            return

        if step == "adm_bcast":
            u["step"] = None
            sent = 0
            for t_uid in list(DB["users"].keys()):
                res = await send_msg(int(t_uid), text)
                if res.get("ok"):
                    sent += 1
                await asyncio.sleep(0.05)
            txt, kb = admin_panel_ui()
            await send_msg(cid, f"📢 <b>Broadcast Sent to {sent} Users!</b>\n\n{txt}", kb)
            return

    # --- USER /start ---
    if text.startswith("/start"):
        u["step"] = None
        parts = text.split(" ", 1)
        if len(parts) > 1 and parts[1].isdigit() and parts[1] != str(uid) and not u.get("ref_by"):
            if parts[1] in DB["users"]:
                u["ref_by"] = parts[1]
                save_db()
        await show_gate_or_menu(cid, uid, name)
        return

    # Force-join check on every action (Active + Down dono clear hone chahiye)
    if await get_unjoined_from(uid, CFG.get("active_channels", [])) or await get_unjoined_from(uid, CFG.get("down_channels", [])):
        await show_gate_or_menu(cid, uid, name)
        return

    # User Input Steps
    if step == "save_payout":
        u["payout_upi"] = text.strip()
        u["step"] = None
        save_db()
        await send_msg(cid, f"✅ <b>Payout Method Saved:</b> <code>{u['payout_upi']}</code>", main_menu_kb())
        return

    if step == "do_withdraw":
        u["step"] = None
        min_wd = float(CFG["min_withdraw"])
        cur = CFG["currency"]
        try:
            amt = float(text.strip())
        except ValueError:
            amt = -1
        if amt < min_wd or amt > u["bal"]:
            await send_msg(cid, "⚠️ <b>Invalid Amount!</b>", main_menu_kb())
            return
        u["bal"] -= amt
        save_db()
        await send_msg(
            ADMIN_ID,
            f"💸 <b>NEW WITHDRAWAL REQUEST</b>\n"
            f"👤 User: {name} (<code>{uid}</code>)\n"
            f"💰 Amount: <b>{cur}{amt:.2f}</b>\n"
            f"🏦 UPI/Method: <code>{u['payout_upi']}</code>"
        )
        await send_msg(
            cid,
            f"✅ <b>Withdrawal Request Submitted!</b>\nAmount: <code>{cur}{amt:.2f}</code>\nTo: <code>{u['payout_upi']}</code>",
            main_menu_kb()
        )
        return

    # Main Menu Buttons
    cur = CFG["currency"]
    if text == "💰 Balance":
        upi = u.get("payout_upi") or "Not Set"
        await send_msg(
            cid,
            f"💰 <b>YOUR ACCOUNT SUMMARY</b>\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"👤 <b>Name:</b> {name}\n"
            f"💵 <b>Balance:</b> <code>{cur}{u['bal']:.2f}</code>\n"
            f"👥 <b>Total Referrals:</b> <code>{u['refs']}</code>\n"
            f"🏦 <b>Payout ID:</b> <code>{upi}</code>",
            main_menu_kb()
        )
        return

    if text == "🌔 Refer Earn":
        buser = DB.get("bot_username") or "YourBot"
        link = f"https://t.me/{buser}?start={uid}"
        await send_msg(
            cid,
            f"🌔 <b>REFER &amp; EARN PROGRAM</b>\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"💸 Per Valid Refer: <b>{cur}{CFG['refer_bonus']}</b>\n"
            f"👥 Total Invites: <b>{u['refs']}</b>\n\n"
            f"🔗 <b>Your Invite Link (Tap to Copy):</b>\n<code>{link}</code>",
            main_menu_kb()
        )
        return

    if text == "🎁 Bonus":
        today = datetime.now(IST).strftime("%Y-%m-%d")
        if u.get("last_bonus") == today:
            await send_msg(cid, "⏳ <b>Daily Bonus Already Claimed!</b>\nKal dobara try karein.", main_menu_kb())
            return
        dbonus = float(CFG["daily_bonus"])
        u["last_bonus"] = today
        u["bal"] += dbonus
        code_line = ""
        if DB["stock"]:
            code = DB["stock"].pop(0)
            code_line = f"\n🎟 <b>Bonus Gift Code:</b> <code>{code}</code>"
        save_db()
        await send_msg(
            cid,
            f"🎁 <b>DAILY BONUS CLAIMED!</b>\n\n"
            f"✅ Added: <b>{cur}{dbonus}</b>{code_line}\n"
            f"💰 New Balance: <code>{cur}{u['bal']:.2f}</code>",
            main_menu_kb()
        )
        return

    if text == "🏦 Payout Method":
        cur_upi = u.get("payout_upi") or "None"
        u["step"] = "save_payout"
        save_db()
        await send_msg(
            cid,
            f"🏦 <b>SET PAYOUT METHOD</b>\n\nCurrent: <code>{cur_upi}</code>\n\nApna <b>UPI ID</b> (e.g. <code>name@upi</code>) ya <b>Game UID</b> bhejein:"
        )
        return

    if text == "💸 Withdraw":
        if not u.get("payout_upi"):
            await send_msg(cid, "⚠️ <b>Pehle 🏦 Payout Method set karein!</b>", main_menu_kb())
            return
        min_wd = float(CFG["min_withdraw"])
        if u["bal"] < min_wd:
            await send_msg(
                cid,
                f"⚠️ <b>Minimum Withdrawal {cur}{min_wd} hai!</b>\nAapka balance: <code>{cur}{u['bal']:.2f}</code>",
                main_menu_kb()
            )
            return
        u["step"] = "do_withdraw"
        save_db()
        await send_msg(
            cid,
            f"💸 <b>ENTER WITHDRAWAL AMOUNT</b>\nAvailable: <code>{cur}{u['bal']:.2f}</code> (Min: {cur}{min_wd}):"
        )
        return

    await open_main_menu(cid, uid)

# Admin Photo Upload Handler (Banner Photo directly from Telegram)
async def handle_photo(cid, uid, photo_arr):
    if uid != ADMIN_ID:
        return
    u = get_user(uid)
    if u.get("step") == "adm_photo":
        file_id = photo_arr[-1]["file_id"]
        CFG["banner_img"] = file_id
        u["step"] = None
        save_db()
        txt, kb = admin_panel_ui()
        await send_msg(cid, f"✅ <b>New Banner Photo Saved!</b>\n\n{txt}", kb)

async def handle_callback(cid, mid, uid, name, cb_id, data):
    await api("answerCallbackQuery", {"callback_query_id": cb_id})

    if data == "verify_joined":
        await show_gate_or_menu(cid, uid, name)
        return

    if uid != ADMIN_ID:
        return

    u = get_user(uid, name)
    if data == "adm_home":
        u["step"] = None
        save_db()
        txt, kb = admin_panel_ui()
        await api("editMessageText", {"chat_id": cid, "message_id": mid, "text": txt, "parse_mode": "HTML", "reply_markup": kb})
    elif data == "adm_photo":
        u["step"] = "adm_photo"
        save_db()
        await api("editMessageText", {"chat_id": cid, "message_id": mid, "text": "🖼 <b>SEND NEW BANNER PHOTO NOW:</b>\n\n<i>Telegram se seedhe koi bhi photo bhejein:</i>", "parse_mode": "HTML"})
    elif data == "adm_btext":
        u["step"] = "adm_btext"
        save_db()
        await api("editMessageText", {"chat_id": cid, "message_id": mid, "text": "📝 <b>SEND NEW BANNER CAPTION TEXT:</b>\n\n<i>(HTML bold/emoji supported)</i>", "parse_mode": "HTML"})
    elif data == "adm_ntext":
        u["step"] = "adm_ntext"
        save_db()
        await api("editMessageText", {"chat_id": cid, "message_id": mid, "text": "💬 <b>SEND NEW BOTTOM NOTE TEXT:</b>", "parse_mode": "HTML"})
    elif data == "adm_hlink":
        u["step"] = "adm_hlink"
        save_db()
        await api("editMessageText", {"chat_id": cid, "message_id": mid, "text": f"🔗 <b>SEND NEW 'HOW TO EARN' LINK:</b>\n\nCurrent: <code>{CFG['how_link']}</code>", "parse_mode": "HTML"})
    elif data == "adm_rates":
        u["step"] = "adm_rates"
        save_db()
        await api("editMessageText", {"chat_id": cid, "message_id": mid, "text": "💰 <b>SEND NEW RATES IN THIS FORMAT:</b>\n\n<code>DailyBonus | ReferBonus | MinWithdraw</code>\nExample:\n<code>15 | 20 | 100</code>", "parse_mode": "HTML"})
    elif data == "adm_stock":
        u["step"] = "adm_stock"
        save_db()
        await api("editMessageText", {"chat_id": cid, "message_id": mid, "text": "🎟 <b>SEND GIFT CODES (Space ya New Line me):</b>", "parse_mode": "HTML"})
    elif data == "adm_bcast":
        u["step"] = "adm_bcast"
        save_db()
        await api("editMessageText", {"chat_id": cid, "message_id": mid, "text": "📢 <b>SEND BROADCAST MESSAGE FOR ALL USERS:</b>", "parse_mode": "HTML"})
    elif data == "adm_act_list":
        txt, kb = channel_mgr_ui("active")
        await api("editMessageText", {"chat_id": cid, "message_id": mid, "text": txt, "parse_mode": "HTML", "reply_markup": kb})
    elif data == "adm_dwn_list":
        txt, kb = channel_mgr_ui("down")
        await api("editMessageText", {"chat_id": cid, "message_id": mid, "text": txt, "parse_mode": "HTML", "reply_markup": kb})
    elif data == "adm_add_active":
        u["step"] = "adm_add_active"
        save_db()
        await api("editMessageText", {"chat_id": cid, "message_id": mid, "text": "🟢 <b>ADD ACTIVE CHANNEL (Part 1)</b>\n\nFormat:\n<code>Channel Name | -1001234567890 | https://t.me/+xxxx</code>", "parse_mode": "HTML"})
    elif data == "adm_add_down":
        u["step"] = "adm_add_down"
        save_db()
        await api("editMessageText", {"chat_id": cid, "message_id": mid, "text": "🔴 <b>ADD DOWN / BACKUP CHANNEL (Part 2)</b>\n\nFormat:\n<code>Channel Name | -1001234567890 | https://t.me/+xxxx</code>", "parse_mode": "HTML"})
    elif data.startswith("adm_mv_"):
        _, _, mode, idx_s = data.split("_")
        idx = int(idx_s)
        src_k = "active_channels" if mode == "active" else "down_channels"
        dst_k = "down_channels" if mode == "active" else "active_channels"
        if idx < len(CFG.get(src_k, [])):
            item = CFG[src_k].pop(idx)
            CFG.setdefault(dst_k, []).append(item)
            save_db()
        txt, kb = channel_mgr_ui(mode)
        await api("editMessageText", {"chat_id": cid, "message_id": mid, "text": txt, "parse_mode": "HTML", "reply_markup": kb})
    elif data.startswith("adm_del_"):
        _, _, mode, idx_s = data.split("_")
        idx = int(idx_s)
        key = "active_channels" if mode == "active" else "down_channels"
        if idx < len(CFG.get(key, [])):
            CFG[key].pop(idx)
            save_db()
        txt, kb = channel_mgr_ui(mode)
        await api("editMessageText", {"chat_id": cid, "message_id": mid, "text": txt, "parse_mode": "HTML", "reply_markup": kb})

async def poll_bot():
    me = await api("getMe", {})
    if me.get("ok"):
        DB["bot_username"] = me["result"].get("username", "")
        save_db()
    offset = 0
    while True:
        try:
            res = await api("getUpdates", {"offset": offset, "timeout": 30})
            for upd in res.get("result", []):
                offset = upd["update_id"] + 1
                if "message" in upd:
                    msg = upd["message"]
                    cid = msg["chat"]["id"]
                    uid = msg["from"]["id"]
                    name = msg["from"].get("first_name", "User")
                    if "text" in msg:
                        await handle_text(cid, uid, name, msg["text"])
                    elif "photo" in msg:
                        await handle_photo(cid, uid, msg["photo"])
                elif "callback_query" in upd:
                    cb = upd["callback_query"]
                    cid = cb["message"]["chat"]["id"]
                    mid = cb["message"]["message_id"]
                    uid = cb["from"]["id"]
                    name = cb["from"].get("first_name", "User")
                    await handle_callback(cid, mid, uid, name, cb["id"], cb["data"])
        except Exception as e:
            print("PollErr:", e)
            await asyncio.sleep(3)

async def main():
    app = web.Application()
    app.router.add_get("/", lambda r: web.Response(text="Bot Running"))
    app.router.add_route("HEAD", "/", lambda r: web.Response(text="OK"))
    runner = web.AppRunner(app)
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", int(os.environ.get("PORT", 8080))).start()
    await poll_bot()

if __name__ == "__main__":
    asyncio.run(main())
