[9:33 ص، 2026/1/7] ً: import asyncio
import random
import string
import re
from datetime import datetime, timedelta
from telethon import TelegramClient, events, Button
from telethon.errors import SessionPasswordNeededError

import os

API_ID = int(os.environ.get("API_ID"))
API_HASH = os.environ.get("API_HASH")
BOT_TOKEN = os.environ.get("BOT_TOKEN")

bot = TelegramClient("bot", API_ID, API_HASH).start(bot_token=BOT_TOKEN)
state = {}

def rnd_name():
    return ''.join(random.choices(string.ascii_letters + string.digits, k=10)) + ".mp4"

@bot.on(events.NewMessage(pattern="/start"))
async def start(event):
    uid = event.sender_id
    state[uid] = {
        "step": "phone",
        "mode": None,
        "delay": 0,
        "link": None,
        "client": None,
        "running": False,
        "sent": 0,
        "total": 0,
        "status": None,
        "start_time": None,
        "tmp": None
    }
    await event.respond("📱 أرسل رقم الهاتف مع المفتاح الدولي")

@bot.on(events.NewMessage)
async def flow(event):
    uid = event.sender_id
    if uid not in state:
        return

    s = state[uid]
    txt = (event.text or "").strip()

    if s["step"] == "phone":
        s["phone"] = txt
        s["step"] = "code"
        await event.respond("🔑 أرسل كود التحقق")

    elif s["step"] == "code":
        c = TelegramClient(f"s_{uid}", API_ID, API_HASH)
        await c.connect()
        try:
            await c.sign_in(s["phone"], txt)
        except SessionPasswordNeededError:
            s["tmp"] = c
            s["step"] = "2fa"
            await event.respond("🔐 أرسل رمز 2FA")
            return
        s["client"] = c
        s["step"] = "mode"
        await choose_mode(event)

    elif s["step"] == "2fa":
        await s["tmp"].sign_in(password=txt)
        s["client"] = s["tmp"]
        s["step"] = "mode"
        await choose_mode(event)

    elif s["step"] == "link":
        s["link"] = txt
        s["step"] = "delay"
        await event.respond("⏱️ أرسل التأخير بالثواني (مثال: 0 أو 5 أو 10)")

    elif s["step"] == "delay":
        s["delay"] = int(txt)
        await start_job(event, s)

async def choose_mode(event):
    buttons = [
        [Button.inline("🕵️‍♂️ سرقة", b"steal")],
        [Button.inline("📤 نقل", b"transfer")]
    ]
    await event.respond("اختر العملية:", buttons=buttons)

@bot.on(events.CallbackQuery)
async def cb(event):
    uid = event.sender_id
    if uid not in state:
        return
    s = state[uid]
    if event.data == b"steal":
        s["mode"] = "steal"
    elif event.data == b"transfer":
        s["mode"] = "transfer"
    s["step"] = "link"
    await event.edit("🔗 أرسل رابط القناة أو الكروب")

async def start_job(event, s):
    s["running"] = True
    s["sent"] = 0
    s["start_time"] = datetime.now()
    s["step"] = "run"

    s["status"] = await event.respond("🚀 بدء العملية...")
    asyncio.create_task(run(s))

async def run(s):
    c = s["client"]

    if s["mode"] == "steal":
        src = await c.get_entity(s["link"])
        dst = await c.get_entity("me")
    else:
        src = await c.get_entity("me")
        dst = await c.get_entity(s["link"])

    msgs = await c.get_messages(src, limit=0)
    vids = [m for m in msgs if m.video]
    s["total"] = len(vids)

    for m in vids:
        if not s["running"]:
            break

        cap = re.sub(r'@\w+|https?://\S+', '', m.text or '')
        await c.send_file(dst, m.video, caption=cap, file_name=rnd_name())
        s["sent"] += 1
        await update_status(s)
        if s["delay"] > 0:
            await asyncio.sleep(s["delay"])

async def update_status(s):
    rem = s["total"] - s["sent"]
    eta = timedelta(seconds=rem * max(s["delay"], 1))
    pct = (s["sent"] / s["total"] * 100) if s["total"] else 0
    await s["status"].edit(
        f"📊 التقدم\n"
        f"🎞️ {s['sent']} / {s['total']} ({pct:.2f}%)\n"
        f"⏳ المتبقي: {eta}\n"
        f"⏱️ التأخير: {s['delay']} ث"
    )

bot.run_until_disconnected()