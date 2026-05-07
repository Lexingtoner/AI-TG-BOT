import logging

from telegram.ext import Application, CommandHandler, MessageHandler, filters

from bot.config import load_settings
from bot.conversation import ConversationStore
from bot.deepseek_client import DeepSeekClient
from bot.handlers import (
    error_handler,
    handle_text,
    handle_unsupported,
    help_command,
    privacy,
    reset,
    start,
)


async def _close_deepseek_client(app: Application) -> None:
    deepseek_client: DeepSeekClient = app.bot_data["deepseek_client"]
    await deepseek_client.close()


def run_bot() -> None:
    settings = load_settings()
    logging.basicConfig(
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        level=getattr(logging, settings.log_level, logging.INFO),
    )

    deepseek_client = DeepSeekClient(settings)
    app = (
        Application.builder()
        .token(settings.telegram_bot_token)
        .post_shutdown(_close_deepseek_client)
        .build()
    )
    app.bot_data["settings"] = settings
    app.bot_data["conversation_store"] = ConversationStore(settings.max_context_messages)
    app.bot_data["deepseek_client"] = deepseek_client

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("reset", reset))
    app.add_handler(CommandHandler("privacy", privacy))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    app.add_handler(MessageHandler(~filters.TEXT, handle_unsupported))
    app.add_error_handler(error_handler)

    app.run_polling(allowed_updates=None)
