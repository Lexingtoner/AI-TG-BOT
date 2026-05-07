import logging

from telegram import Update
from telegram.constants import ChatAction
from telegram.error import BadRequest, TelegramError
from telegram.ext import ContextTypes

from bot.config import Settings
from bot.conversation import ConversationStore
from bot.deepseek_client import DeepSeekClient, DeepSeekClientError

logger = logging.getLogger(__name__)

TELEGRAM_MESSAGE_LIMIT = 4096


START_TEXT = """
Здравствуйте. Я AI-бот на базе DeepSeek для ответов на вопросы и помощи с текстами.

Основные команды:
/help - сценарии использования
/reset - сбросить контекст диалога
/privacy - как обрабатываются данные
""".strip()

HELP_TEXT = """
Основные сценарии использования:
1. Ответы на общие вопросы с учетом текущего диалога.
2. Объяснение сложных тем простым языком.
3. Помощь с письмами, идеями, планами и структурированием текста.
4. Перевод, резюмирование и переформулирование сообщений.
5. Уточняющие вопросы, если данных недостаточно.

Советы:
1. Пишите конкретно, чего хотите получить.
2. Используйте /reset, если хотите начать новую тему без старого контекста.
3. Не отправляйте пароли, токены, паспортные данные и другую чувствительную информацию.
""".strip()

PRIVACY_TEXT = """
Конфиденциальность:
1. Бот хранит контекст только в памяти процесса и теряет его после перезапуска.
2. Сообщения отправляются в DeepSeek API для генерации ответа.
3. Не передавайте секреты, персональные документы, платежные данные и медицинские данные без необходимости.
4. Для production-запуска ограничьте доступ к серверу, храните ключи в переменных окружения и включите ротацию токенов.
""".strip()


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _reply(update, START_TEXT)


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _reply(update, HELP_TEXT)


async def privacy(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _reply(update, PRIVACY_TEXT)


async def reset(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    store: ConversationStore = context.application.bot_data["conversation_store"]
    if update.effective_chat:
        store.reset(update.effective_chat.id)
    await _reply(update, "Контекст диалога сброшен. Можно начать новую тему.")


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_chat or not update.message or not update.message.text:
        return

    settings: Settings = context.application.bot_data["settings"]
    store: ConversationStore = context.application.bot_data["conversation_store"]
    deepseek: DeepSeekClient = context.application.bot_data["deepseek_client"]

    chat_id = update.effective_chat.id
    user_text = update.message.text.strip()
    if not user_text:
        await _reply(update, "Пожалуйста, отправьте текстовый вопрос.")
        return
    if len(user_text) > settings.max_user_message_chars:
        await _reply(
            update,
            f"Сообщение слишком длинное. Максимум: {settings.max_user_message_chars} символов.",
        )
        return

    store.add_user_message(chat_id, user_text)
    await context.bot.send_chat_action(chat_id=chat_id, action=ChatAction.TYPING)

    try:
        answer = await deepseek.answer(store.build_prompt(chat_id))
    except DeepSeekClientError:
        logger.exception("DeepSeek failed for chat_id=%s", chat_id)
        await _reply(
            update,
            "Сейчас не удалось получить ответ от AI-сервиса. Попробуйте еще раз позже.",
        )
        return

    store.add_assistant_message(chat_id, answer)
    await _reply_long(update, answer)


async def handle_unsupported(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _reply(update, "Я пока обрабатываю только текстовые сообщения.")


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    logger.exception("Unhandled Telegram bot error", exc_info=context.error)
    if isinstance(update, Update) and update.effective_message:
        try:
            await update.effective_message.reply_text(
                "Произошла непредвиденная ошибка. Попробуйте повторить запрос."
            )
        except TelegramError:
            logger.exception("Failed to send error message to user")


async def _reply(update: Update, text: str) -> None:
    if update.effective_message:
        await update.effective_message.reply_text(text)


async def _reply_long(update: Update, text: str) -> None:
    if not update.effective_message:
        return

    for chunk in _split_telegram_message(text):
        try:
            await update.effective_message.reply_text(chunk)
        except BadRequest:
            logger.exception("Failed to send Telegram message chunk")
            await update.effective_message.reply_text(
                "Ответ получен, но Telegram не смог отобразить часть сообщения."
            )
            return


def _split_telegram_message(text: str) -> list[str]:
    if len(text) <= TELEGRAM_MESSAGE_LIMIT:
        return [text]

    chunks: list[str] = []
    remaining = text
    while remaining:
        chunk = remaining[:TELEGRAM_MESSAGE_LIMIT]
        split_at = chunk.rfind("\n")
        if split_at < TELEGRAM_MESSAGE_LIMIT // 2:
            split_at = len(chunk)
        chunks.append(remaining[:split_at].strip())
        remaining = remaining[split_at:].strip()
    return [chunk for chunk in chunks if chunk]
