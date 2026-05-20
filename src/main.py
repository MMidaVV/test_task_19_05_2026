"""Точка входа — интерактивный CLI-чат с ботом."""

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

from colorama import Fore, Style, init as colorama_init

# Добавляем корень проекта в PYTHONPATH
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import settings  # noqa: E402
from src.config import LLMProvider  # noqa: E402
from src.llm.factory import create_llm_client  # noqa: E402
from src.llm.openai_compat_client import ToolsNotSupportedError  # noqa: E402
from src.orchestrator import Orchestrator  # noqa: E402
from src.prompts import SYSTEM_PROMPT  # noqa: E402
from src.session import ChatSession  # noqa: E402
from src.tools import tool_registry  # noqa: E402
from src.tools import implementations  # noqa: F401, E402 — регистрация tools
from src.tools.implementations import init_services  # noqa: E402

colorama_init(autoreset=True)

BANNER = f"""
{Fore.CYAN}╔══════════════════════════════════════════════════════════╗
║         Помощник абонента — Московский Водоканал         ║
╚══════════════════════════════════════════════════════════╝{Style.RESET_ALL}
Команды: {Fore.YELLOW}/exit{Style.RESET_ALL} — выход, {Fore.YELLOW}/clear{Style.RESET_ALL} — новая сессия
Тестовые лицевые счета: 1001, 1002, 1003 (9999 — имитация сбоя сервиса)
"""


def setup_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-7s | %(message)s",
        datefmt="%H:%M:%S",
    )
    # HTTP-логи openai/httpx не выводим в консоль — мешают вводу в CLI
    for name in ("httpx", "httpcore", "openai"):
        logging.getLogger(name).setLevel(logging.WARNING)


def on_tool_start(name: str, args: dict) -> None:
    print(f"\n{Fore.MAGENTA}⚙ Вызов инструмента:{Style.RESET_ALL} {Fore.YELLOW}{name}{Style.RESET_ALL}")
    print(f"  {Fore.WHITE}Аргументы: {json.dumps(args, ensure_ascii=False)}{Style.RESET_ALL}")


def _warn_if_model_likely_no_tools(model: str) -> None:
    """Предупреждение о моделях Ollama без native tool calling."""
    name = model.lower()
    no_tools_hints = ("yandexgpt", "saiga", "vikhr", "ruadapt", "gguf")
    if any(h in name for h in no_tools_hints):
        print(
            f"{Fore.YELLOW}⚠ Модель, похоже, не поддерживает tools (function calling) в Ollama.{Style.RESET_ALL}\n"
            f"  Для локального запуска: {Fore.CYAN}ollama pull llama3.1{Style.RESET_ALL} "
            f"или {Fore.CYAN}qwen2.5:7b-instruct{Style.RESET_ALL}\n"
            f"  Либо верните {Fore.CYAN}LLM_PROVIDER=yandex{Style.RESET_ALL} для облачного API."
        )


def _print_tools_not_supported_help(exc: ToolsNotSupportedError) -> None:
    print(f"\n{Fore.RED}Модель не поддерживает function calling (tools){Style.RESET_ALL}")
    print(f"  Модель: {exc.model}\n")
    print(f"{Fore.YELLOW}Что сделать:{Style.RESET_ALL}")
    print("  1. Ollama — поставьте модель с поддержкой tools:")
    print("     ollama pull llama3.1")
    print("     OPENAI_MODEL=llama3.1")
    print("  2. Или используйте облачный YandexGPT (уже работал у вас):")
    print("     LLM_PROVIDER=yandex")
    print("  3. YandexGPT-5-Lite GGUF в Ollama — только текст, без tools.")
    print("     Для tool calling нужен vLLM с --enable-auto-tool-choice (см. README).\n")


def on_tool_end(name: str, result: dict, duration: float) -> None:
    status = result.get("status", "?")
    color = Fore.GREEN if status == "ok" else Fore.RED
    print(f"  {color}Результат ({duration:.2f}с): {json.dumps(result, ensure_ascii=False)}{Style.RESET_ALL}")


def main() -> None:
    setup_logging()
    print(BANNER)

    init_services(settings.data_dir_path)

    try:
        llm = create_llm_client(settings)
    except ValueError as exc:
        print(f"{Fore.RED}Ошибка конфигурации LLM: {exc}{Style.RESET_ALL}")
        print(f"Провайдер: {settings.llm_provider.value}. См. .env.example")
        sys.exit(1)

    print(f"{Fore.GREEN}LLM-провайдер: {settings.llm_provider.value}{Style.RESET_ALL}")
    if settings.llm_provider == LLMProvider.OPENAI_COMPAT:
        print(f"{Fore.WHITE}Модель: {settings.openai_model}{Style.RESET_ALL}")
        _warn_if_model_likely_no_tools(settings.openai_model)
    print()

    session = ChatSession(
        system_prompt=SYSTEM_PROMPT,
        max_messages=settings.max_history_messages,
    )
    orchestrator = Orchestrator(
        llm=llm,
        registry=tool_registry,
        session=session,
        on_tool_start=on_tool_start,
        on_tool_end=on_tool_end,
    )

    while True:
        try:
            user_input = input(f"{Fore.BLUE}Вы:{Style.RESET_ALL} ").strip()
        except (EOFError, KeyboardInterrupt):
            print(f"\n{Fore.CYAN}До свидания!{Style.RESET_ALL}")
            break

        if not user_input:
            continue
        if user_input.lower() in ("/exit", "exit", "quit", "выход"):
            print(f"{Fore.CYAN}До свидания!{Style.RESET_ALL}")
            break
        if user_input.lower() in ("/clear", "clear"):
            session.clear()
            print(f"{Fore.YELLOW}Сессия очищена.{Style.RESET_ALL}")
            continue

        print(f"\n{Fore.CYAN}… обрабатываю запрос …{Style.RESET_ALL}")
        try:
            answer = orchestrator.process_user_message(user_input)
            print(f"\n{Fore.GREEN}Бот:{Style.RESET_ALL} {answer}\n")
        except ToolsNotSupportedError as exc:
            _print_tools_not_supported_help(exc)
        except Exception as exc:
            logging.exception("Ошибка при обработке сообщения")
            print(f"\n{Fore.RED}Ошибка: {exc}{Style.RESET_ALL}\n")


if __name__ == "__main__":
    main()
