# ==========================================================
# Copyright (c) 2026 ArtistBots
# All Rights Reserved.
#
# Project      : ArtistBots API Telegram Music Bot
# Powered By   : Artist
# Type         : API Based Telegram Music Bot
#
# Bot          : @ArtistApibot
# Channel      : https://t.me/artistbots
# GitHub       : https://github.com/elevenyts/ArtistMusic
#
# Unauthorized copying, modification, or redistribution
# of this source code without permission is prohibited.
# ==========================================================

import re
import asyncio
from functools import wraps

from pyrogram import filters, types
from pyrogram.errors import FloodWait, QueryIdInvalid

from ArtistMusic import tune, app, config, db, lang, logger, queue, tg, yt
from ArtistMusic.toolkit import admin_check, buttons, can_manage_vc, utils


def safe_callback(func):
    """Decorator to handle exceptions in callback handlers."""
    @wraps(func)
    async def wrapper(client, query: types.CallbackQuery):
        try:
            return await func(client, query)
        except QueryIdInvalid:
            return
        except Exception as e:
            logger.error(f"Error in callback {func.__name__}: {e}", exc_info=True)
            try:
                await query.answer("❌ An error occurred. Please try again.", show_alert=True)
            except Exception:
                pass
    return wrapper


@app.on_callback_query(filters.regex("^start$"))
@lang.language()
@safe_callback
async def _start_callback(_, query: types.CallbackQuery):
    """Handle start button callback - return to start message."""
    await query.answer()
    
    _text = '👋  ʜєʏ, {0}  \n\n🎵  <b>{1}</b>  \n\n🥀  sϻσσᴛʜ ᴧηᴅ ʟᴧɢ ғʀєє ϻυsɪᴄ ʙσᴛ ᴡɪᴛʜ єᴧsʏ ǫυєυє ϻᴧηᴧɢєϻєηᴛ ᴧηᴅ υsєғυʟ ғєᴧᴛυʀє\n\n  ᴄʟɪᴄᴋ ση ᴛʜє ʜєʟᴘ ʙυᴛᴛση ғσʀ ϻσʀє ɪηғσ'.format(query.from_user.first_name, app.name)
    key = buttons.start_key(True)
    
    try:
        await query.edit_message_caption(
            caption=_text,
            reply_markup=key,
        )
    except Exception:
        try:
            await query.edit_message_text(
                text=_text,
                reply_markup=key,
            )
        except Exception:
            pass


@app.on_callback_query(filters.regex("^support$"))
@lang.language()
@safe_callback
async def _support_callback(_, query: types.CallbackQuery):
    """Show Channel | Support, Source and Back buttons."""
    await query.answer()
    try:
        await query.edit_message_reply_markup(reply_markup=buttons.support_key())
    except Exception:
        pass


@app.on_callback_query(filters.regex("cancel_dl"))
@lang.language()
@safe_callback
async def cancel_dl(_, query: types.CallbackQuery):
    await query.answer()
    await tg.cancel(query)


@app.on_callback_query(filters.regex("^controls"))
@lang.language()
@safe_callback
async def _controls(_, query: types.CallbackQuery):
    args = query.data.split()
    action, chat_id = args[1], int(args[2])

    # FIX #1: qaction is now checked against the "q" value, not just the arg count.
    # Otherwise the 4-arg callbacks from play_queued() (which carry an item_id)
    # would wrongly go through the queue_markup flow.
    qaction = len(args) == 4 and args[3] == "q"
    item_id = args[3] if len(args) == 4 and args[3] != "q" else None

    user = query.from_user.mention

    # Handle close action first - allow any user to delete the message (no popup notification)
    if action == "close":
        await query.answer()
        try:
            await query.message.delete()
        except Exception:
            pass
        return

    # Check admin permissions for all other controls
    # Inline permission check: sudo users, authorized users, or group admins
    user_id = query.from_user.id
    has_permission = False
    
    if user_id in app.sudoers:
        has_permission = True
    elif await db.is_auth(chat_id, user_id):
        has_permission = True
    else:
        admins = await db.get_admins(chat_id)
        if user_id in admins:
            has_permission = True
    
    if not has_permission:
        return await query.answer("⚠️ You don't have permission to use this.", show_alert=True)

    if not await db.get_call(chat_id):
        return await query.answer("<blockquote>🔇  ησᴛ  ᴘʟᴧʏɪηɢ\n\n◈  ʙσᴛ ɪsη'ᴛ sᴛʀєᴧϻɪηɢ ɪη ᴠσɪᴄє ᴄʜᴧᴛ.</blockquote>", show_alert=True)

    if action == "status":
        return await query.answer()
    
    # Handle seek actions
    if action.startswith("seek_"):
        return await handle_seek(query, chat_id, action, user)
    
    # Handle loop action
    if action == "loop":
        return await handle_loop(query, chat_id, user)
    
    # Handle shuffle action
    if action == "shuffle":
        return await handle_shuffle(query, chat_id, user)
    
    # Handle autoplay toggle (button next to Close)
    if action == "autoplay":
        new_state = not await db.get_autoplay(chat_id)
        await db.set_autoplay(chat_id, new_state)
        await query.answer("🔁 Autoplay: ON" if new_state else "⏹ Autoplay: OFF")
        await utils.autoplay_log(
            query.message.chat, query.from_user, new_state,
            source="button", target_chat_id=chat_id, link=query.message.link,
        )
        # keep the existing status/timer row, rebuild the rest
        status = None
        try:
            first = query.message.reply_markup.inline_keyboard[0][0]
            if (first.callback_data or "").startswith("controls status"):
                status = first.text
        except Exception:
            pass
        markup = buttons.controls(chat_id, status=status)
        try:
            # "Added to queue" message has no replay button -> keep it that way
            old_rows = query.message.reply_markup.inline_keyboard
            if not any((b.callback_data or "").startswith("controls replay") for r in old_rows for b in r):
                markup.inline_keyboard = [
                    [b for b in r if not (b.callback_data or "").startswith("controls replay")]
                    for r in markup.inline_keyboard
                ]
        except Exception:
            pass
        try:
            await query.edit_message_reply_markup(reply_markup=markup)
        except Exception:
            pass
        return

    await query.answer('⚙️  ᴘʀσᴄєssɪηɢ...', show_alert=True)

    if action == "pause":
        if not await db.playing(chat_id):
            return await query.answer(
                '<blockquote>⚠️  ᴛʜє sᴛʀєᴧϻ ɪs ᴧʟʀєᴧᴅʏ <b>ᴘʟᴧʏɪηɢ</b>. ᴅɪᴅ ʏσυ ғσʀɢєᴛ ᴛσ ᴘᴧυsє?</blockquote>', show_alert=True
            )
        if not await tune.pause(chat_id):
            return await query.answer("<blockquote>🔇  ησᴛ  ᴘʟᴧʏɪηɢ\n\n◈  ʙσᴛ ɪsη'ᴛ sᴛʀєᴧϻɪηɢ ɪη ᴠσɪᴄє ᴄʜᴧᴛ.</blockquote>", show_alert=True)
        if qaction:
            return await query.edit_message_reply_markup(
                reply_markup=buttons.queue_markup(
                    chat_id, '⏸  ᴘᴧυsєᴅ', False)
            )
        status = '⏸  ᴘᴧυsєᴅ'
        reply = '<blockquote>⏸  sᴛʀєᴧϻ  ᴘᴧυsєᴅ\n\n◈  ᴘᴧυsєᴅ ʙʏ  ╌  {0}</blockquote>'.format(user)

    elif action == "resume":
        status = '▷  ᴘʟᴧʏɪηɢ'
        if await db.playing(chat_id):
            return await query.answer('<blockquote>⚠️  ᴛʜє sᴛʀєᴧϻ ɪs ᴧʟʀєᴧᴅʏ <b>ᴘᴧυsєᴅ</b>. υsє ʀєsυϻє ᴛσ ᴄσηᴛɪηυє.</blockquote>', show_alert=True)
        if not await tune.resume(chat_id):
            return await query.answer("<blockquote>🔇  ησᴛ  ᴘʟᴧʏɪηɢ\n\n◈  ʙσᴛ ɪsη'ᴛ sᴛʀєᴧϻɪηɢ ɪη ᴠσɪᴄє ᴄʜᴧᴛ.</blockquote>", show_alert=True)
        if qaction:
            return await query.edit_message_reply_markup(
                reply_markup=buttons.queue_markup(
                    chat_id, '▷  ᴘʟᴧʏɪηɢ', True)
            )
        reply = '<blockquote>◀️  sᴛʀєᴧϻ  ʀєsυϻєᴅ\n\n◈  ʀєsυϻєᴅ ʙʏ  ╌  {0}</blockquote>'.format(user)

    elif action == "skip":
        await tune.play_next(chat_id)

        # play_next() plays the next queued song, or (if the queue is empty and
        # autoplay is ON) finds a similar song. If it did, the call is still
        # active and the new "now playing" message is already out, so just
        # remove the old message - no "skipped" notice needed.
        if await db.get_call(chat_id):
            try:
                await query.message.delete()
            except Exception:
                pass
            return

        # Nothing left to play (queue empty and autoplay OFF / failed):
        # fall through and show the usual "skipped" message.
        status = '‣‣ɪ  sᴋɪᴘᴘєᴅ'
        reply = '<blockquote>⏭  ᴛʀᴧᴄᴋ  sᴋɪᴘᴘєᴅ\n\n💠  sᴋɪᴘᴘєᴅ ʙʏ  ╌  {0}</blockquote>'.format(user)

    elif action == "force":
        pos, media = queue.check_item(chat_id, args[3])
        if not media or pos == -1:
            return await query.edit_message_text('<blockquote>⏳  ᴛʜɪs ʙυᴛᴛση ʜᴧs <b>єxᴘɪʀєᴅ</b>.</blockquote>')

        current = queue.get_current(chat_id)
        m_id = current.message_id if current else None
        queue.force_add(chat_id, media, remove=pos)
        try:
            await app.delete_messages(
                chat_id=chat_id, message_ids=[
                    m_id, media.message_id], revoke=True
            )
            media.message_id = None
        except:
            pass

        msg = await app.send_message(chat_id=chat_id, text='⏳  ғєᴛᴄʜɪηɢ ηєxᴛ ᴛʀᴧᴄᴋ...')
        if not media.file_path:
            media.file_path = await yt.download(
                media.id,
                video=getattr(media, "video", False),
            )
        media.message_id = msg.id
        return await tune.play_media(chat_id, msg, media)

    elif action == "replay":
        media = queue.get_current(chat_id)
        media.user = user
        media.user_id = query.from_user.id
        await tune.replay(chat_id)
        status = '↻  ʀєᴘʟᴧʏєᴅ'
        reply = '<blockquote>🔺  ᴛʀᴧᴄᴋ  ʀєᴘʟᴧʏєᴅ\n\n◈  ʀєᴘʟᴧʏєᴅ ʙʏ  ╌  {0}</blockquote>'.format(user)

    elif action == "stop":
        await tune.stop(chat_id)
        status = '▢  sᴛσᴘᴘєᴅ'
        reply = '❖ sᴛʀєᴧᴍ єηᴅєᴅ/sᴛσᴘᴘєᴅ 🎄\n│\n│\n│\n└ʙʏ ‣ {0} 🥀'.format(user)

    try:
        if action in ["skip", "replay", "stop"]:
            sent_msg = None
            markup = utils.close_markup(query.message.chat.id) if action == "stop" else None
            try:
                sent_msg = await utils.reply(query.message, text=reply, quote=False, reply_markup=markup)
            except FloodWait as e:
                # If FloodWait occurs, wait and retry once
                await asyncio.sleep(e.value)
                try:
                    sent_msg = await utils.reply(query.message, text=reply, quote=False, reply_markup=markup)
                except Exception:
                    pass
            except Exception:
                pass
            await query.message.delete()
            
            # Auto-delete the reply message after 5 seconds
            if sent_msg:
                await asyncio.sleep(5)
                try:
                    await sent_msg.delete()
                except Exception:
                    pass
        else:
            # FIX #2: mtext/keyboard are only needed here (pause/resume/etc), but
            # edit_message_text used to sit OUTSIDE the if/else, so it also ran
            # after skip/replay/stop and raised a NameError because mtext/keyboard
            # were undefined (silently swallowed by a bare except).
            # The edit call is now inside this branch.
            mtext = re.sub(
                r"\n\n<blockquote>.*?</blockquote>",
                "",
                query.message.caption.html or query.message.text.html,
                flags=re.DOTALL,
            )
            keyboard = buttons.controls(
                chat_id, status=status if action != "resume" else None
            )
            await query.edit_message_text(
                f"{mtext}\n\n<blockquote>{reply}</blockquote>", reply_markup=keyboard
            )
    except FloodWait as e:
        # Handle FloodWait on edit_message_text
        await asyncio.sleep(e.value)
        try:
            await query.edit_message_text(
                f"{mtext}\n\n<blockquote>{reply}</blockquote>", reply_markup=keyboard
            )
        except Exception:
            pass
    except Exception:
        pass


async def handle_seek(query: types.CallbackQuery, chat_id: int, action: str, user: str):
    """Handle seek forward/backward actions."""
    media = queue.get_current(chat_id)
    if not media or media.is_live:
        return await query.answer("⚠️ Cannot seek in live streams!", show_alert=True)
    
    if not media.duration_sec or media.duration_sec == 0:
        return await query.answer("⚠️ Cannot seek in this track!", show_alert=True)
    
    # Determine seek amount and direction
    if action == "seek_back_10":
        seconds = -10
        label = "« 10s"
    elif action == "seek_back_30":
        seconds = -30
        label = "« 30s"
    elif action == "seek_forward_10":
        seconds = 10
        label = "10s »"
    elif action == "seek_forward_30":
        seconds = 30
        label = "30s »"
    else:
        return await query.answer("⚠️ Invalid seek action!", show_alert=True)
    
    # Calculate new position
    current_time = getattr(media, 'time', 0)
    new_time = max(0, min(current_time + seconds, media.duration_sec - 5))
    
    # Check if we're at the boundaries
    if new_time == 0 and seconds < 0:
        return await query.answer(f"⏮️ Already at the beginning!", show_alert=True)
    if new_time >= media.duration_sec - 5 and seconds > 0:
        return await query.answer(f"⏭️ Too close to the end!", show_alert=True)
    
    # Perform seek
    success = await tune.seek_stream(chat_id, int(new_time))
    if success:
        # Format time display
        import time as time_module
        if media.duration_sec >= 3600:
            time_str = time_module.strftime('%H:%M:%S', time_module.gmtime(new_time))
        else:
            time_str = time_module.strftime('%M:%S', time_module.gmtime(new_time))
        
        # Use callback answer to avoid FloodWait
        _dir = "⏩ ꜰᴏʀᴡᴀʀᴅᴇᴅ" if seconds > 0 else "⏪ ʀᴇᴡɪɴᴅᴇᴅ"
        await query.answer(f"Seeked to {time_str}", show_alert=True)
        
        # Try to send reply message with FloodWait handling and auto-delete after 5 seconds
        try:
            sent_msg = await utils.reply(
                query.message,
                text=f"<blockquote><b>{_dir}</b>\n\n⏱  ᴅᴜʀᴀᴛɪᴏɴ ╌ {time_str}\n👤  ʙʏ ╌ {user}</blockquote>",
                quote=False,
            )
            # Auto-delete after 5 seconds
            await asyncio.sleep(5)
            try:
                await sent_msg.delete()
            except Exception:
                pass
        except FloodWait as e:
            # If rate limited, just skip the message since user already got feedback via callback
            pass
        except Exception:
            pass


async def handle_loop(query: types.CallbackQuery, chat_id: int, user: str):
    """Handle loop mode toggling."""
    current_loop = await db.get_loop(chat_id)
    
    # Cycle through loop modes: 0 (off) -> 1 (single) -> 10 (queue) -> 0
    if current_loop == 0:
        new_loop = 1
        text = "🔂 Loop: Single Track"
        message = f"🔂 Loop mode set to <b>Single Track</b>"
    elif current_loop == 1:
        new_loop = 10
        text = "🔁 Loop: Queue"
        message = f"🔁 Loop mode set to <b>Queue</b>"
    else:
        new_loop = 0
        text = "➡️ Loop: Off"
        message = f"➡️ Loop mode <b>Disabled</b>"
    
    await db.set_loop(chat_id, new_loop)
    await query.answer(text, show_alert=False)
    await utils.reply(query.message, text=message, quote=False)


async def handle_shuffle(query: types.CallbackQuery, chat_id: int, user: str):
    """Handle queue shuffling."""
    import random
    
    items = queue.get_queue(chat_id)
    if not items or len(items) <= 1:
        return await query.answer("⚠️ Queue is empty or has only one track!", show_alert=True)
    
    # Get current track and remove from list
    current = items[0] if items else None
    remaining = items[1:] if len(items) > 1 else []
    
    if not remaining:
        return await query.answer("⚠️ No tracks to shuffle!", show_alert=True)
    
    # Shuffle remaining tracks
    random.shuffle(remaining)
    
    # Rebuild queue with current track first
    queue.clear(chat_id)
    if current:
        queue.add(chat_id, current)
    for item in remaining:
        queue.add(chat_id, item)
    
    await query.answer("🔀 Queue shuffled!", show_alert=False)
    await utils.reply(
        query.message,
        text=f"🔀 Queue <b>shuffled</b> ({len(remaining)} tracks)",
        quote=False,
    )


@app.on_callback_query(filters.regex(r"^help"))
@lang.language()
async def _help(_, query: types.CallbackQuery):
    await query.answer()
    
    # Handle plain "help" callback - show main menu
    if query.data == "help":
        try:
            # Try to edit as photo message first
            await query.edit_message_caption(
                caption='<b>✦  ᴄσϻϻᴧηᴅ  ᴄєηᴛʀє  ✦</b>\n\n<blockquote>єxᴘʟσʀє ᴧʟʟ ᴄσϻϻᴧηᴅs ʙєʟσᴡ.\nᴧʟʟ ᴄσϻϻᴧηᴅs sᴛᴧʀᴛ ᴡɪᴛʜ /</blockquote>', 
                reply_markup=buttons.help_markup()
            )
        except Exception:
            # Fallback to text edit if not a photo message
            try:
                await query.edit_message_text(
                    text='<b>✦  ᴄσϻϻᴧηᴅ  ᴄєηᴛʀє  ✦</b>\n\n<blockquote>єxᴘʟσʀє ᴧʟʟ ᴄσϻϻᴧηᴅs ʙєʟσᴡ.\nᴧʟʟ ᴄσϻϻᴧηᴅs sᴛᴧʀᴛ ᴡɪᴛʜ /</blockquote>', 
                    reply_markup=buttons.help_markup()
                )
            except Exception:
                pass
        return
    
    category = query.data.replace("help_", "")
    
    if category == "main":
        # Return to main help menu from category
        try:
            await query.edit_message_caption(
                caption='<b>✦  ᴄσϻϻᴧηᴅ  ᴄєηᴛʀє  ✦</b>\n\n<blockquote>єxᴘʟσʀє ᴧʟʟ ᴄσϻϻᴧηᴅs ʙєʟσᴡ.\nᴧʟʟ ᴄσϻϻᴧηᴅs sᴛᴧʀᴛ ᴡɪᴛʜ /</blockquote>', 
                reply_markup=buttons.help_markup()
            )
        except Exception:
            try:
                await query.edit_message_text(
                    text='<b>✦  ᴄσϻϻᴧηᴅ  ᴄєηᴛʀє  ✦</b>\n\n<blockquote>єxᴘʟσʀє ᴧʟʟ ᴄσϻϻᴧηᴅs ʙєʟσᴡ.\nᴧʟʟ ᴄσϻϻᴧηᴅs sᴛᴧʀᴛ ᴡɪᴛʜ /</blockquote>', 
                    reply_markup=buttons.help_markup()
                )
            except Exception:
                pass
        return

    # Handle all help categories
    help_text = (
        buttons.help_text(category)
        or buttons.help_raw(category)
        or '<b>🛡  ᴧᴅϻɪη  ᴄσϻϻᴧηᴅs</b>\n\n<blockquote>▸  /pause — ᴘᴧυsє ᴛʜє sᴛʀєᴧϻ\n▸  /resume — ʀєsυϻє ᴛʜє sᴛʀєᴧϻ\n▸  /skip — sᴋɪᴘ ᴄυʀʀєηᴛ ᴛʀᴧᴄᴋ\n▸  /stop — sᴛσᴘ ᴛʜє sᴛʀєᴧϻ\n\n▸  /seek [sєᴄ/mm:ss] — sєєᴋ ᴛσ ᴘσsɪᴛɪση\n▸  /seekback [ᴅυʀ] — sєєᴋ ʙᴧᴄᴋᴡᴧʀᴅ\n▸  /seekforward [ᴅυʀ] — sєєᴋ ғσʀᴡᴧʀᴅ\n\n▸  /loop [ᴅɪsᴧʙʟє/single/queue] — sєᴛ ʟσσᴘ ϻσᴅє\n▸  /shuffle — sʜυғғʟє ᴛʜє ǫυєυє\n\n▸  /channelplay — ᴄσηғɪɢυʀє ᴄʜᴧηηєʟ ᴘʟᴧʏ\n▸  /reload — ʀєʟσᴧᴅ ᴧᴅϻɪη ᴄᴧᴄʜє</blockquote>'
    )
    
    try:
        await query.edit_message_caption(
            caption=help_text,
            reply_markup=buttons.help_markup(True),
        )
    except Exception:
        try:
            await query.edit_message_text(
                text=help_text,
                reply_markup=buttons.help_markup(True),
            )
        except Exception:
            pass


@app.on_callback_query(filters.regex("^playmode$"))
@lang.language()
@admin_check
async def _playmode(_, query: types.CallbackQuery):
    await query.answer('⚙️  ᴘʀσᴄєssɪηɢ...', show_alert=True)
    chat_id = query.message.chat.id
    admin_only = await db.get_play_mode(chat_id)
    force_admin = await db.get_force_mode(chat_id)
    await db.set_play_mode(chat_id, admin_only)
    await query.edit_message_reply_markup(
        reply_markup=buttons.settings_markup(
            not admin_only,
            force_admin,
            chat_id,
        )
    )


@app.on_callback_query(filters.regex("^forcemode$"))
@lang.language()
@admin_check
async def _forcemode(_, query: types.CallbackQuery):
    await query.answer('⚙️  ᴘʀσᴄєssɪηɢ...', show_alert=True)
    chat_id = query.message.chat.id
    admin_only = await db.get_play_mode(chat_id)
    force_admin = await db.get_force_mode(chat_id)
    await db.set_force_mode(chat_id, force_admin)
    await query.edit_message_reply_markup(
        reply_markup=buttons.settings_markup(
            admin_only,
            not force_admin,
            chat_id,
        )
    )
