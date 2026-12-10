import asyncio
import os
from dotenv import load_dotenv
from pyrogram import Client, filters
from pyrogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)
from pytgcalls import PyTgCalls, idle
from pytgcalls.types import AudioQuality, MediaStream, VideoQuality
from pytgcalls.types.stream import StreamEnded

load_dotenv("config.env")

API_ID = int(os.getenv("API_ID", "0"))
API_HASH = os.getenv("API_HASH", "")
BOT_TOKEN = os.getenv("BOT_TOKEN", "")
STRING_SESSION = os.getenv("STRING_SESSION", "")

bot = Client(
    "AlluVCStreamBot",
    api_id=API_ID,
    api_hash=API_HASH,
    bot_token=BOT_TOKEN,
)

assistant = Client(
    "AlluVCAssistant",
    api_id=API_ID,
    api_hash=API_HASH,
    session_string=STRING_SESSION,
)

call_py = PyTgCalls(assistant)

# Chat states
QUEUES = {}         # {chat_id: [{"title": str, "source": str, "is_live": bool}]}
CURRENT_PLAY = {}   # {chat_id: {"title": str, "source": str, "is_live": bool, "status": str}}
PENDING_VIDEOS = {} # {f"{chat_id}_{msg_id}": {"title": str}}


def control_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("⏸ Pause", callback_data="vc_pause"),
                InlineKeyboardButton("▶️ Resume", callback_data="vc_resume"),
            ],
            [
                InlineKeyboardButton("⏭ Skip", callback_data="vc_skip"),
                InlineKeyboardButton("⏹ Stop", callback_data="vc_stop"),
            ],
            [
                InlineKeyboardButton("📊 Stream Status", callback_data="vc_status"),
            ],
        ]
    )


async def start_vc_stream(chat_id: int, item: dict):
    stream = MediaStream(
        item["source"],
        audio_parameters=AudioQuality.HIGH,
        video_parameters=VideoQuality.HD_720p,
    )
    await call_py.play(chat_id, stream)
    CURRENT_PLAY[chat_id] = {
        "title": item["title"],
        "source": item["source"],
        "is_live": item.get("is_live", False),
        "status": "Playing ▶️",
    }


async def play_next_in_queue(chat_id: int):
    queue = QUEUES.get(chat_id, [])
    if queue:
        nxt = queue.pop(0)
        try:
            await start_vc_stream(chat_id, nxt)
            kind = "Live M3U8 Stream" if nxt.get("is_live") else "Video File"
            await bot.send_message(
                chat_id,
                f"🎬 **ഇപ്പോൾ പ്ലേ ചെയ്യുന്നത്:** `{nxt['title']}`\n📡 **തരം:** {kind}",
                reply_markup=control_keyboard(),
            )
        except Exception as exc:
            await bot.send_message(chat_id, f"❌ അടുത്ത സ്ട്രീം ആരംഭിക്കുന്നതിൽ പിശക്: `{exc}`")
            await play_next_in_queue(chat_id)
    else:
        CURRENT_PLAY.pop(chat_id, None)
        try:
            await call_py.leave_call(chat_id)
        except Exception:
            pass
        await bot.send_message(chat_id, "✅ പ്ലേലിസ്റ്റ് അവസാനിച്ചു. സ്ട്രീമിംഗ് നിർത്തി.")


@call_py.on_update(filters.stream_end())
async def handle_stream_end(_, update: StreamEnded):
    await play_next_in_queue(update.chat_id)


@bot.on_message(filters.command("start"))
async def cmd_start(_, message: Message):
    await message.reply_text(
        "👋 **നമസ്കാരം! Allu VC Video & M3U8 Live Stream Bot**\n\n"
        "ഗ്രൂപ്പ് വീഡിയോ ചാറ്റിൽ വീഡിയോകളും M3U8 ലൈവ് ചാനലുകളും സ്ട്രീം ചെയ്യാൻ ഈ ബോട്ട് ഉപയോഗിക്കാം.\n"
        "സഹായത്തിനായി `/help` അയക്കുക."
    )


@bot.on_message(filters.command("help"))
async def cmd_help(_, message: Message):
    await message.reply_text(
        "📖 **കമാൻഡുകൾ:**\n\n"
        "• `/start` - ബോട്ട് ആരംഭിക്കാൻ\n"
        "• `/play` - ഒരു വീഡിയോയ്ക്ക് Reply ആയി നൽകുക\n"
        "• `/stream <m3u8_url1> [m3u8_url2 ...]` - ഒന്ന് അല്ലെങ്കിൽ ഒന്നിലധികം M3U8 ലിങ്കുകൾ പ്ലേ ചെയ്യാൻ / Queue ചെയ്യാൻ\n"
        "• `/pause` - സ്ട്രീം Pause ചെയ്യാൻ\n"
        "• `/resume` - വീണ്ടും Play ചെയ്യാൻ\n"
        "• `/skip` - അടുത്ത വീഡിയോ / സ്ട്രീമിലേക്ക് മാറാൻ\n"
        "• `/queue` - നിലവിലെ വീഡിയോയും Queue-വും Stream Status-ഉം കാണാൻ\n"
        "• `/stop` - സ്ട്രീമിംഗ് നിർത്താൻ\n"
        "• `/help` - സഹായം"
    )


@bot.on_message(filters.group & (filters.video | filters.document))
async def on_group_video(_, message: Message):
    media = message.video or message.document
    if message.document and not (message.document.mime_type or "").startswith("video/"):
        return

    title = getattr(media, "file_name", None) or f"Video_{message.id}.mp4"
    PENDING_VIDEOS[f"{message.chat.id}_{message.id}"] = {"title": title}

    markup = InlineKeyboardMarkup(
        [[InlineKeyboardButton("▶️ Play Video", callback_data=f"play_msg:{message.id}")]]
    )
    await message.reply_text(
        f"🎥 **വീഡിയോ കണ്ടെത്തി:** `{title}`\nപ്ലേ ചെയ്യാൻ താഴെയുള്ള Play ബട്ടൺ അമർത്തുക:",
        reply_markup=markup,
        quote=True,
    )


@bot.on_message(filters.command("play") & filters.group)
async def cmd_play(_, message: Message):
    chat_id = message.chat.id
    reply = message.reply_to_message

    if not reply or not (reply.video or reply.document):
        return await message.reply_text("⚠️ ഒരു വീഡിയോ മെസ്സേജിന് Reply ആയി `/play` അയക്കുക.")

    media = reply.video or reply.document
    if reply.document and not (reply.document.mime_type or "").startswith("video/"):
        return await message.reply_text("⚠️ ഇതൊരു വീഡിയോ ഫയൽ അല്ല.")

    title = getattr(media, "file_name", None) or f"Video_{reply.id}.mp4"
    status_msg = await message.reply_text(f"⏳ `{title}` ഡൗൺലോഡ് ചെയ്യുന്നു...")

    os.makedirs("downloads", exist_ok=True)
    local_path = await bot.download_media(
        reply, file_name=f"downloads/{chat_id}_{reply.id}_{title}"
    )
    item = {"title": title, "source": local_path, "is_live": False}

    if chat_id in CURRENT_PLAY:
        QUEUES.setdefault(chat_id, []).append(item)
        await status_msg.edit_text(
            f"➕ **Queue-ലേക്ക് ചേർത്തു (#{len(QUEUES[chat_id])}):** `{title}`",
            reply_markup=control_keyboard(),
        )
    else:
        try:
            await start_vc_stream(chat_id, item)
            await status_msg.edit_text(
                f"🎬 **സ്ട്രീമിംഗ് ആരംഭിച്ചു!**\n📹 **നിലവിലെ വീഡിയോ:** `{title}`",
                reply_markup=control_keyboard(),
            )
        except Exception as exc:
            await status_msg.edit_text(f"❌ സ്ട്രീം ആരംഭിക്കാൻ കഴിഞ്ഞില്ല:\n`{exc}`")


@bot.on_message(filters.command("stream") & filters.group)
async def cmd_stream(_, message: Message):
    chat_id = message.chat.id
    urls = [u for u in message.text.split()[1:] if u.startswith(("http://", "https://"))]

    if not urls:
        return await message.reply_text(
            "⚠️ ഉപയോഗിക്കേണ്ട രീതി:\n`/stream https://example.com/live/channel.m3u8`"
        )

    for idx, url in enumerate(urls):
        short_name = url.split("/")[-1].split("?")[0][:30] or f"Live_{idx + 1}"
        item = {"title": f"M3U8 Live - {short_name}", "source": url, "is_live": True}

        if idx == 0 and chat_id not in CURRENT_PLAY:
            try:
                await start_vc_stream(chat_id, item)
                await message.reply_text(
                    f"📡 **M3U8 ലൈവ് സ്ട്രീമിംഗ് ആരംഭിച്ചു!**\n"
                    f"📺 **നിലവിലെ ചാനൽ:** `{item['title']}`\n"
                    f"🔗 **ലിങ്ക്:** `{url}`",
                    reply_markup=control_keyboard(),
                )
            except Exception as exc:
                return await message.reply_text(f"❌ ലൈവ് സ്ട്രീം പിശക്:\n`{exc}`")
        else:
            QUEUES.setdefault(chat_id, []).append(item)

    if len(urls) > 1 or chat_id in QUEUES:
        await message.reply_text(
            f"✅ **{len(urls)}** സ്ട്രീം ലിങ്കുകൾ ചേർത്തു. നിലവിലെ Queue: `{len(QUEUES.get(chat_id, []))}`",
            reply_markup=control_keyboard(),
        )


@bot.on_message(filters.command("pause") & filters.group)
async def cmd_pause(_, message: Message):
    chat_id = message.chat.id
    if chat_id not in CURRENT_PLAY:
        return await message.reply_text("⚠️ നിലവിൽ സ്ട്രീമിംഗ് നടക്കുന്നില്ല.")
    await call_py.pause_stream(chat_id)
    CURRENT_PLAY[chat_id]["status"] = "Paused ⏸"
    await message.reply_text(
        f"⏸ **Pause ചെയ്തു:** `{CURRENT_PLAY[chat_id]['title']}`",
        reply_markup=control_keyboard(),
    )


@bot.on_message(filters.command("resume") & filters.group)
async def cmd_resume(_, message: Message):
    chat_id = message.chat.id
    if chat_id not in CURRENT_PLAY:
        return await message.reply_text("⚠️ നിലവിൽ സ്ട്രീമിംഗ് നടക്കുന്നില്ല.")
    await call_py.resume_stream(chat_id)
    CURRENT_PLAY[chat_id]["status"] = "Playing ▶️"
    await message.reply_text(
        f"▶️ **വീണ്ടും Play ചെയ്യുന്നു:** `{CURRENT_PLAY[chat_id]['title']}`",
        reply_markup=control_keyboard(),
    )


@bot.on_message(filters.command("skip") & filters.group)
async def cmd_skip(_, message: Message):
    chat_id = message.chat.id
    if chat_id not in CURRENT_PLAY:
        return await message.reply_text("⚠️ Skip ചെയ്യാൻ സ്ട്രീമുകളൊന്നുമില്ല.")
    await message.reply_text("⏭ അടുത്ത വീഡിയോയിലേക്ക് മാറുന്നു...")
    await play_next_in_queue(chat_id)


@bot.on_message(filters.command("stop") & filters.group)
async def cmd_stop(_, message: Message):
    chat_id = message.chat.id
    QUEUES.pop(chat_id, None)
    CURRENT_PLAY.pop(chat_id, None)
    try:
        await call_py.leave_call(chat_id)
    except Exception:
        pass
    await message.reply_text("⏹ **സ്ട്രീമിംഗ് പൂർണ്ണമായി നിർത്തി.**")


@bot.on_message(filters.command("queue") & filters.group)
async def cmd_queue(_, message: Message):
    chat_id = message.chat.id
    curr = CURRENT_PLAY.get(chat_id)
    q = QUEUES.get(chat_id, [])

    if not curr and not q:
        return await message.reply_text("📭 നിലവിൽ പ്ലേലിസ്റ്റ് ശൂന്യമാണ്. Stream Status: `Idle`")

    lines = ["📊 **Stream Status & Playlist**\n"]
    if curr:
        lines.append(
            f"🎬 **നിലവിലെ വീഡിയോ:** `{curr['title']}`\n"
            f"📌 **Status:** {curr['status']}\n"
        )
    if q:
        lines.append("📜 **അടുത്തതായി വരുന്നവ (Queue):**")
        for i, item in enumerate(q, start=1):
            badge = "📡 LIVE" if item.get("is_live") else "🎞 VIDEO"
            lines.append(f"`{i}.` [{badge}] `{item['title']}`")
    else:
        lines.append("📜 *Queue-വിൽ മറ്റ് ഐറ്റങ്ങൾ ഇല്ല.*")

    await message.reply_text("\n".join(lines), reply_markup=control_keyboard())


@bot.on_callback_query(filters.regex(r"^play_msg:(\d+)$"))
async def cb_play_msg(_, query: CallbackQuery):
    chat_id = query.message.chat.id
    msg_id = int(query.matches[0].group(1))
    meta = PENDING_VIDEOS.get(f"{chat_id}_{msg_id}")
    if not meta:
        return await query.answer("⚠️ വീഡിയോ കണ്ടെത്താൻ കഴിഞ്ഞില്ല, വീണ്ടും അയക്കുക.", show_alert=True)

    target_msg = await bot.get_messages(chat_id, msg_id)
    if not target_msg or not (target_msg.video or target_msg.document):
        return await query.answer("⚠️ ഒറിജിനൽ വീഡിയോ മെസ്സേജ് ലഭ്യമല്ല.", show_alert=True)

    title = meta["title"]
    await query.answer("▶️ വീഡിയോ തയ്യാറാക്കുന്നു...")
    await query.message.edit_text(f"⏳ `{title}` ഡൗൺലോഡ് ചെയ്യുന്നു...")

    os.makedirs("downloads", exist_ok=True)
    local_path = await bot.download_media(
        target_msg, file_name=f"downloads/{chat_id}_{msg_id}_{title}"
    )
    item = {"title": title, "source": local_path, "is_live": False}

    if chat_id in CURRENT_PLAY:
        QUEUES.setdefault(chat_id, []).append(item)
        await query.message.edit_text(
            f"➕ **Queue-ലേക്ക് ചേർത്തു (#{len(QUEUES[chat_id])}):** `{title}`",
            reply_markup=control_keyboard(),
        )
    else:
        try:
            await start_vc_stream(chat_id, item)
            await query.message.edit_text(
                f"🎬 **സ്ട്രീമിംഗ് ആരംഭിച്ചു!**\n📹 **നിലവിലെ വീഡിയോ:** `{title}`",
                reply_markup=control_keyboard(),
            )
        except Exception as exc:
            await query.message.edit_text(f"❌ സ്ട്രീം ആരംഭിക്കുന്നതിൽ പിശക്:\n`{exc}`")


@bot.on_callback_query(filters.regex(r"^vc_(pause|resume|skip|stop|status)$"))
async def cb_vc_controls(_, query: CallbackQuery):
    chat_id = query.message.chat.id
    action = query.matches[0].group(1)

    if action == "status":
        curr = CURRENT_PLAY.get(chat_id)
        if not curr:
            return await query.answer("Status: Idle", show_alert=True)
        return await query.answer(
            f"🎬 {curr['title']}\n📌 {curr['status']}\n📋 Queue: {len(QUEUES.get(chat_id, []))}",
            show_alert=True,
        )

    if chat_id not in CURRENT_PLAY:
        return await query.answer("⚠️ നിലവിൽ സ്ട്രീമിംഗ് നടക്കുന്നില്ല.", show_alert=True)

    if action == "pause":
        await call_py.pause_stream(chat_id)
        CURRENT_PLAY[chat_id]["status"] = "Paused ⏸"
        await query.answer("⏸ Pause ചെയ്തു")
        await query.message.edit_text(
            f"⏸ **Pause ചെയ്തു:** `{CURRENT_PLAY[chat_id]['title']}`",
            reply_markup=control_keyboard(),
        )
    elif action == "resume":
        await call_py.resume_stream(chat_id)
        CURRENT_PLAY[chat_id]["status"] = "Playing ▶️"
        await query.answer("▶️ വീണ്ടും Play ചെയ്യുന്നു")
        await query.message.edit_text(
            f"▶️ **വീണ്ടും Play ചെയ്യുന്നു:** `{CURRENT_PLAY[chat_id]['title']}`",
            reply_markup=control_keyboard(),
        )
    elif action == "skip":
        await query.answer("⏭ അടുത്തതിലേക്ക്...")
        await play_next_in_queue(chat_id)
    elif action == "stop":
        QUEUES.pop(chat_id, None)
        CURRENT_PLAY.pop(chat_id, None)
        try:
            await call_py.leave_call(chat_id)
        except Exception:
            pass
        await query.answer("⏹ നിർത്തി")
        await query.message.edit_text("⏹ **സ്ട്രീമിംഗ് നിർത്തി.**")


async def main():
    await bot.start()
    await call_py.start()
    print("✅ Allu VC Stream Bot Started!")
    await idle()
    await bot.stop()


if __name__ == "__main__":
    asyncio.get_event_loop().run_until_complete(main())
      
