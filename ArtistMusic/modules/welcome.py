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

from pyrogram import enums, errors, filters, types

from ArtistMusic import app, config, db, lang
from ArtistMusic.toolkit import buttons, utils


@app.on_message(filters.command(["help"]) & filters.private)
@lang.language()
async def _help(_, m: types.Message):
    """Handle /help command in private chats - shows help menu with image."""
    try:
        await m.delete()
    except Exception:
        pass

    try:
        await utils.reply(
            m,
            photo=config.START_IMG,
            caption='<b>✦  ᴄσϻϻᴧηᴅ  ᴄєηᴛʀє  ✦</b>\n\n<blockquote>єxᴘʟσʀє ᴧʟʟ ᴄσϻϻᴧηᴅs ʙєʟσᴡ.\nᴧʟʟ ᴄσϻϻᴧηᴅs sᴛᴧʀᴛ ᴡɪᴛʜ /</blockquote>',
            reply_markup=buttons.help_markup(),
            quote=True,
        )
    except Exception:
        await utils.reply(
            m,
            text='<b>✦  ᴄσϻϻᴧηᴅ  ᴄєηᴛʀє  ✦</b>\n\n<blockquote>єxᴘʟσʀє ᴧʟʟ ᴄσϻϻᴧηᴅs ʙєʟσᴡ.\nᴧʟʟ ᴄσϻϻᴧηᴅs sᴛᴧʀᴛ ᴡɪᴛʜ /</blockquote>',
            reply_markup=buttons.help_markup(),
            quote=True,
        )


@app.on_message(filters.command(["start"]))
@lang.language()
async def start(_, message: types.Message):
    """Handle /start command."""
    if message.chat.type != enums.ChatType.PRIVATE:
        try:
            await message.delete()
        except Exception:
            pass

    if not message.from_user:
        return

    if len(message.command) > 1 and message.command[1] == "help":
        return await _help(_, message)

    private = message.chat.type == enums.ChatType.PRIVATE

    _text = (
        '👋  ʜєʏ, {0}  \n\n🎵  <b>{1}</b>  \n\n🥀  sϻσσᴛʜ ᴧηᴅ ʟᴧɢ ғʀєє ϻυsɪᴄ ʙσᴛ ᴡɪᴛʜ єᴧsʏ ǫυєυє ϻᴧηᴧɢєϻєηᴛ ᴧηᴅ υsєғυʟ ғєᴧᴛυʀє\n\n  ᴄʟɪᴄᴋ ση ᴛʜє ʜєʟᴘ ʙυᴛᴛση ғσʀ ϻσʀє ɪηғσ'.format(message.from_user.first_name, app.name)
        if private
        else '🎵  <b>{0}</b>  ɪs ʜєʀє!\n\n<blockquote>ᴧᴅᴠᴧηᴄєᴅ ϻυsɪᴄ sᴛʀєᴧϻɪηɢ ʙσᴛ\n24/7 υᴘᴛɪϻє  ╌  ʜɪɢʜ ǫυᴧʟɪᴛʏ ᴧυᴅɪσ</blockquote>\n\n<i>υsє /play ᴛσ sᴛᴧʀᴛ sᴛʀєᴧϻɪηɢ  🎵</i>'.format(app.name)
    )
    key = buttons.start_key(private)

    try:
        await utils.reply(
            message,
            photo=config.START_IMG,
            caption=_text,
            reply_markup=key,
            quote=not private,
        )
    except errors.ChatSendPhotosForbidden:
        try:
            await utils.reply(
                message,
                text=_text,
                reply_markup=key,
                quote=not private,
            )
        except Exception:
            pass
    except Exception:
        pass

    if private:
        if await db.is_user(message.from_user.id):
            return
        await utils.send_log(message)
        return await db.add_user(message.from_user.id)


@app.on_message(filters.command(["playmode", "settings"]) & filters.group)
@lang.language()
async def settings(_, message: types.Message):
    """Handle /playmode or /settings command - show group settings."""
    try:
        await message.delete()
    except Exception:
        pass

    admin_only = await db.get_play_mode(message.chat.id)
    force_admin = await db.get_force_mode(message.chat.id)
    await utils.safe_text(
        message,
        "<b>⚙  {0}  sєᴛᴛɪηɢs</b>\n\n<i>ᴄʟɪᴄᴋ ᴛʜє ʙυᴛᴛσηs ʙєʟσᴡ ᴛσ ᴄʜᴧηɢє ᴛʜɪs ᴄʜᴧᴛ's sєᴛᴛɪηɢs.</i>".format(message.chat.title),
        reply_markup=buttons.settings_markup(
            admin_only, force_admin, message.chat.id
        ),
        quote=True,
    )


@app.on_message(filters.new_chat_members, group=7)
@lang.language()
async def _new_member(_, message: types.Message):
    """Handle new member events - detect when bot is added to groups."""
    if message.chat.type != enums.ChatType.SUPERGROUP:
        return await message.chat.leave()

    for member in message.new_chat_members:
        if member.id == app.id:
            if await db.is_chat(message.chat.id):
                return
            await db.add_chat(message.chat.id)
