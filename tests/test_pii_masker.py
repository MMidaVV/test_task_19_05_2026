"""Тесты маскирования ПДн."""

from __future__ import annotations

import json

from src.privacy.pii_masker import PiiMasker


class TestPiiMasker:
    def test_masks_account_in_text(self) -> None:
        masker = PiiMasker()
        text = "Проверьте лицевой счёт 1001"
        masked = masker.mask_text(text)
        assert "1001" not in masked
        assert "<<ACCOUNT_" in masked
        assert masker.unmask_text(masked) == text

    def test_masks_address(self) -> None:
        masker = PiiMasker()
        addr = "г. Москва, ул. Ленина, д. 10, кв. 25"
        masked = masker.mask_text(addr)
        assert "Ленина" not in masked
        assert masker.unmask_text(masked) == addr

    def test_unmask_tool_arguments(self) -> None:
        masker = PiiMasker()
        masked = masker.mask_text("счёт 1001")
        assert "<<ACCOUNT_" in masked
        args = masker.unmask_value({"account_id": masked.split()[-1]})
        assert args["account_id"] == "1001"

    def test_masks_json_tool_result(self) -> None:
        masker = PiiMasker()
        payload = {
            "status": "ok",
            "data": {
                "full_name": "Иванов Петр Сергеевич",
                "address": "г. Москва, ул. Ленина, д. 10, кв. 25",
                "account_id": "1001",
            },
        }
        raw = json.dumps(payload, ensure_ascii=False)
        masked_raw = masker.mask_json_string(raw)
        assert "Иванов" not in masked_raw
        restored = masker.unmask_text(masked_raw)
        assert json.loads(restored) == payload
