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
import asyncio
import time
import logging
from logging.handlers import RotatingFileHandler
from typing import List

# Configure logging
logging.basicConfig(
    format="[%(asctime)s - %(levelname)s] - %(name)s: %(message)s",
    datefmt="%d-%b-%y %H:%M:%S",
    handlers=[
        RotatingFileHandler("log.txt", maxBytes=10485760, backupCount=5),
        logging.StreamHandler(),
    ],
    level=logging.INFO,
)

# Reduce noise from third-party libraries
logging.getLogger("httpx").setLevel(logging.ERROR)
logging.getLogger("ntgcalls").setLevel(logging.CRITICAL)
logging.getLogger("pymongo").setLevel(logging.ERROR)
logging.getLogger("pyrogram").setLevel(logging.ERROR)
logging.getLogger("pytgcalls").setLevel(logging.ERROR)

logger = logging.getLogger("ArtistMusic")

# Version
__version__ = "3.0.1"

# Load configuration
from config import Config

config = Config()
config.check()

# Global task list for background tasks
tasks: List = []
boot: float = time.time()

# Initialize bot client
from ArtistMusic.engine.client import Bot
app = Bot()

# Ensure required directories exist
from ArtistMusic.engine.paths import ensure_dirs
ensure_dirs()

# Initialize userbot/assistant clients
from ArtistMusic.engine.ub import Userbot
userbot = Userbot()

# Initialize database connection
from ArtistMusic.engine.database import MongoDB
db = MongoDB()

# Initialize language system
from ArtistMusic.engine.language import Language
lang = Language()

# Initialize Telegram and YouTube utilities
from ArtistMusic.engine.tg import Telegram
from ArtistMusic.engine.yt import YouTube
tg = Telegram()
yt = YouTube()

# Initialize preload manager for background track downloading
from ArtistMusic.engine.prefetch import PreloadManager
preload = PreloadManager()

# Initialize queue manager
from ArtistMusic.toolkit import Queue
queue = Queue()

# Initialize preload manager for next-track downloading
from ArtistMusic.toolkit.warmup import PreloadManager
preload = PreloadManager()

# Initialize call handler
from ArtistMusic.engine.voice_calls import TgCall
tune = TgCall()


async def stop() -> None:
    """
    Gracefully shutdown the bot and all its components.
    
    This function:
    - Cancels all running background tasks
    - Closes bot and userbot connections
    - Closes database connection
    - Logs shutdown completion
    """
    logger.info("🛑 Stopping bot...")
    
    # Cancel all background tasks
    for task in tasks:
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            # Expected when cancelling tasks - suppress the error
            pass
        except Exception:
            pass
    
    # Close all connections
    await app.exit()
    await userbot.exit()
    await db.close()
    
    logger.info("✅ Bot stopped successfully.\n")
