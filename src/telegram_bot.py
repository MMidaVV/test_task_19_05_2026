"""Telegram-бот — обёртка над тем же оркестратором, что и CLI."""

from __future__ import annotations

import asyncio
import logging
import sys
from pathlib import Path

# Корень проекта в PYTHONPATH
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from telegram import Update
from telegram.error import Conflict
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

from src.bootstrap import create_orchestrator, get_llm
from src.config import settings
from src.llm.openai_compat_client import ToolsNotSupportedError
from src.orchestrator import Orchestrator

logger = logging.getLogger(__name__)

WELCOME = (
    "Здравствуйте! Я помощник абонента Московского Водоканала.\n\n"
    "Могу помочь с балансом, показаниями счётчиков, заявками и вопросами по тарифам.\n\n"
    "Команды:\n"
    "/clear — начать диалог заново\n"
    "/help — эта подсказка\n\n"
    "Тестовые лицевые счета: 1001, 1002, 1003"
)

# Отдельная сессия (история) на каждый Telegram-чат
_orchestrators: dict[int, Orchestrator] = {}


def _get_orchestrator(chat_id: int) -> Orchestrator:
    if chat_id not in _orchestrators:
        _orchestrators[chat_id] = create_orchestrator()
    return _orchestrators[chat_id]


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.message:
        await update.message.reply_text(WELCOME)


async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.message:
        await update.message.reply_text(WELCOME)


async def cmd_clear(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat:
        return
    chat_id = update.effective_chat.id
    if chat_id in _orchestrators:
        _orchestrators[chat_id].session.clear()
    await update.message.reply_text("Сессия очищена. Можете задать новый вопрос.")


async def _post_init(application: Application) -> None:
    """Снять webhook, если был — иначе long polling конфликтует с getUpdates."""
    await application.bot.delete_webhook(drop_pending_updates=True)
    logger.info("Webhook сброшен, режим: long polling")


async def _on_error(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    err = context.error
    if isinstance(err, Conflict):
        logger.error(
            "Conflict getUpdates: уже работает другой экземпляр бота с этим TELEGRAM_BOT_TOKEN. "
            "Остановите лишние процессы (PyCharm Run, другой терминал, фоновый python) "
            "и оставьте только один запуск telegram_bot."
        )
        return
    logger.exception("Ошибка Telegram-бота", exc_info=err)


async def on_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.message.text or not update.effective_chat:
        return

    chat_id = update.effective_chat.id
    user_text = update.message.text.strip()
    if not user_text:
        return

    await update.message.chat.send_action("typing")

    orchestrator = _get_orchestrator(chat_id)

    try:
        answer = await asyncio.to_thread(orchestrator.process_user_message, user_text)
        await update.message.reply_text(answer)
    except ToolsNotSupportedError:
        await update.message.reply_text(
            "Модель не поддерживает вызов инструментов. "
            "Переключите LLM_PROVIDER=yandex в .env или используйте Ollama-модель с tools."
        )
    except Exception as exc:
        logger.exception("Ошибка обработки сообщения chat_id=%s", chat_id)
        await update.message.reply_text(f"Произошла ошибка: {exc}")


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-7s | %(message)s",
        datefmt="%H:%M:%S",
    )
    for name in ("httpx", "httpcore", "openai", "telegram"):
        logging.getLogger(name).setLevel(logging.WARNING)

    token = settings.telegram_bot_token
    if not token:
        print("Задайте TELEGRAM_BOT_TOKEN в .env (токен от @BotFather)")
        sys.exit(1)

    # Прогрев LLM при старте
    get_llm()

    app = (
        Application.builder()
        .token(token)
        .post_init(_post_init)
        .build()
    )
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("help", cmd_help))
    app.add_handler(CommandHandler("clear", cmd_clear))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    app.add_error_handler(_on_error)

    logger.info("Telegram-бот запущен (long polling)...")
    app.run_polling(allowed_updates=Update.ALL_TYPES, drop_pending_updates=True)


if __name__ == "__main__":
    main()
