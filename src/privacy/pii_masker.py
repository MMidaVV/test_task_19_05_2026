"""Маскирование ПДн перед отправкой в облачный LLM."""

from __future__ import annotations

import json
import re
from typing import Any

_ACCOUNT_RE = re.compile(
    r"(?:(?:лицев(?:ой|ого)?\s*)?сч[её]т|л/с|л\.с\.?)\s*[:№]?\s*(\d{4,6})\b|"
    r"\bсч[её]т\s*[:№]?\s*(\d{4,6})\b",
    re.IGNORECASE,
)

_ADDRESS_RE = re.compile(
    r"г\.\s*[^,]+,\s*(?:ул\.|пр-т|проспект|пер\.)\s*[^,]+,\s*д\.\s*\d+[^,]*(?:,\s*кв\.\s*\d+)?",
    re.IGNORECASE,
)

_FIO_RE = re.compile(r"\b[А-ЯЁ][а-яё]+\s+[А-ЯЁ][а-яё]+(?:\s+[А-ЯЁ][а-яё]+)?\b")
_PHONE_RE = re.compile(r"\+?\d[\d\s\-()]{8,}\d")

_PII_JSON_KEYS = frozenset({"full_name", "address", "account_id", "name", "owner", "resident"})


class PiiMasker:
    """Замена ПДн на плейсхолдеры с обратимым словарём в рамках одного запроса."""

    def __init__(self) -> None:
        self._map: dict[str, str] = {}
        self._counter = 0

    def reset(self) -> None:
        self._map.clear()
        self._counter = 0

    def _placeholder(self, kind: str, value: str) -> str:
        for token, original in self._map.items():
            if original == value:
                return token
        self._counter += 1
        token = f"<<{kind}_{self._counter}>>"
        self._map[token] = value
        return token

    def mask_text(self, text: str) -> str:
        if not text:
            return text

        def _mask_account(m: re.Match[str]) -> str:
            num = m.group(1) or m.group(2)
            return m.group(0).replace(num, self._placeholder("ACCOUNT", num))

        text = _ACCOUNT_RE.sub(_mask_account, text)
        text = _ADDRESS_RE.sub(lambda m: self._placeholder("ADDRESS", m.group(0)), text)
        text = _FIO_RE.sub(lambda m: self._placeholder("FIO", m.group(0)), text)
        text = _PHONE_RE.sub(lambda m: self._placeholder("PHONE", m.group(0)), text)
        return text

    def mask_json_string(self, raw: str) -> str:
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            return self.mask_text(raw)
        return json.dumps(self._mask_json_value(data), ensure_ascii=False)

    def _mask_json_value(self, value: Any) -> Any:
        if isinstance(value, dict):
            out: dict[str, Any] = {}
            for k, v in value.items():
                if k in _PII_JSON_KEYS and isinstance(v, str):
                    out[k] = self.mask_text(v)
                else:
                    out[k] = self._mask_json_value(v)
            return out
        if isinstance(value, list):
            return [self._mask_json_value(item) for item in value]
        if isinstance(value, str):
            return self.mask_text(value)
        return value

    def unmask_text(self, text: str) -> str:
        for token, original in self._map.items():
            text = text.replace(token, original)
        return text

    def unmask_value(self, value: Any) -> Any:
        if isinstance(value, str):
            return self.unmask_text(value)
        if isinstance(value, dict):
            return {k: self.unmask_value(v) for k, v in value.items()}
        if isinstance(value, list):
            return [self.unmask_value(v) for v in value]
        return value

    def mask_messages(self, messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
        masked: list[dict[str, Any]] = []
        for msg in messages:
            copy = dict(msg)
            role = copy.get("role")
            if role in ("user", "assistant", "system") and isinstance(copy.get("content"), str):
                copy["content"] = self.mask_text(copy["content"])
            elif role == "tool" and isinstance(copy.get("content"), str):
                copy["content"] = self.mask_json_string(copy["content"])
            elif role == "assistant" and copy.get("tool_calls"):
                if isinstance(copy.get("content"), str):
                    copy["content"] = self.mask_text(copy["content"])
            masked.append(copy)
        return masked
