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

import time

from pyrogram import filters, types

from ArtistMusic import app, db, lang
from ArtistMusic.toolkit import admin_check, is_admin, is_anon_admin, utils


@app.on_message(filters.command(["auth", "unauth"]) & filters.group)
@lang.language()
@admin_check
async def _auth(_, m: types.Message):
    # Auto-delete command message
    try:
        await m.delete()
    except Exception:
        pass
    
    user = await utils.extract_user(m)
    if not user:
        return await utils.safe_text(m, "<blockquote>❓  ᴘʀσᴠɪᴅє ᴧ υsєʀ ɪᴅ σʀ ʀєᴘʟʏ ᴛσ sσϻєσηє's ϻєssᴧɢє.</blockquote>")

    if m.command[0] == "auth":
        if await is_admin(m.chat.id, user.id):
            return await utils.safe_text(m, '<blockquote>⚠️  ᴛʜɪs υsєʀ ɪs ᴧʟʀєᴧᴅʏ ᴧη <b>ᴧᴅϻɪη</b> — ᴄᴧηησᴛ ᴧᴅᴅ ᴛσ ᴧυᴛʜσʀɪᴢєᴅ ʟɪsᴛ.</blockquote>')

        await db.add_auth(m.chat.id, user.id)
        await utils.safe_text(m, '<blockquote>✅  ᴧυᴛʜσʀɪᴢєᴅ\n\n{0} ʜᴧs ʙєєη ᴧᴅᴅєᴅ ᴛσ ᴛʜє ᴧυᴛʜσʀɪᴢєᴅ υsєʀs ʟɪsᴛ.</blockquote>'.format(user.mention))
    else:
        await db.rm_auth(m.chat.id, user.id)
        await utils.safe_text(m, '<blockquote>🚫  ʀєϻσᴠєᴅ\n\n{0} ʜᴧs ʙєєη ʀєϻσᴠєᴅ ғʀσϻ ᴛʜє ᴧυᴛʜσʀɪᴢєᴅ υsєʀs ʟɪsᴛ.</blockquote>'.format(user.mention))


@app.on_message(filters.command(["authlist"]) & filters.group)
@lang.language()
@admin_check
async def _authlist(_, m: types.Message):
    """Display the authorized users for the chat."""
    auth_users = await db._get_auth(m.chat.id)
    if not auth_users:
        return await utils.safe_text(m, '<blockquote>📋  ᴧυᴛʜσʀɪᴢєᴅ υsєʀs ʟɪsᴛ ɪs <b>єϻᴘᴛʏ</b>.</blockquote>')

    auth_txt = '<b>🔐  ᴧυᴛʜσʀɪᴢєᴅ υsєʀs ɪη {0}:</b>\n\n'.format(m.chat.title)
    for idx, user_id in enumerate(sorted(auth_users), start=1):
        auth_txt += f"\n{idx}. <a href=\"tg://user?id={user_id}\">{user_id}</a>"

    await utils.safe_text(m, auth_txt)


rel_hist = {}


@app.on_message(filters.command(["admincache", "reload"]) & filters.group)
@lang.language()
async def _admincache(_, m: types.Message):
    # Auto-delete command message
    try:
        await m.delete()
    except Exception:
        pass
    
    # Anonymous admins are allowed too (cooldown is tracked per chat for them)
    if not m.from_user and not is_anon_admin(m):
        return

    _key = m.from_user.id if m.from_user else m.chat.id
    if _key in rel_hist:
        if time.time() < rel_hist[_key]:
            return await utils.safe_text(m, '<blockquote>⏳  ʏσυ ᴄᴧη σηʟʏ ʀєғʀєsʜ ᴛʜє ᴧᴅϻɪη ᴄᴧᴄʜє σηᴄє єᴠєʀʏ <b>10 ϻɪηυᴛєs</b>.</blockquote>')

    rel_hist[_key] = time.time() + 600
    sent = await utils.safe_text(m, '🔄  ʀєʟσᴧᴅɪηɢ ᴧᴅϻɪη ᴄᴧᴄʜє...')
    await db.get_admins(m.chat.id, reload=True)
    if not await utils.safe_edit(sent, '<blockquote>✅  ᴧᴅϻɪη ᴄᴧᴄʜє ʀєғʀєsʜєᴅ sυᴄᴄєssғυʟʟʏ!</blockquote>'):
        await utils.safe_text(m, '<blockquote>✅  ᴧᴅϻɪη ᴄᴧᴄʜє ʀєғʀєsʜєᴅ sυᴄᴄєssғυʟʟʏ!</blockquote>')
