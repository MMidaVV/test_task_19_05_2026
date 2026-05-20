"""JSON Schema для инструментов (function calling)."""

GET_ACCOUNT_INFO_SCHEMA = {
    "type": "function",
    "function": {
        "name": "get_account_info",
        "description": (
            "Получить информацию об абоненте по лицевому счёту: ФИО, адрес, тарифы. "
            "Вызывай, когда пользователь спрашивает о данных абонента или тарифах."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "account_id": {
                    "type": "string",
                    "description": "Номер лицевого счёта абонента (например, 1001)",
                }
            },
            "required": ["account_id"],
        },
    },
}

GET_BALANCE_SCHEMA = {
    "type": "function",
    "function": {
        "name": "get_balance",
        "description": (
            "Получить текущий баланс лицевого счёта и дату последней оплаты. "
            "Вызывай при вопросах о задолженности, оплате, балансе."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "account_id": {
                    "type": "string",
                    "description": "Номер лицевого счёта абонента",
                }
            },
            "required": ["account_id"],
        },
    },
}

SUBMIT_METER_READING_SCHEMA = {
    "type": "function",
    "function": {
        "name": "submit_meter_reading",
        "description": (
            "Передать показания счётчика (холодная/горячая вода, электричество). "
            "Требуется лицевой счёт, ID счётчика и значение показаний. "
            "Если пользователь указал только тип (холодная вода), уточни meter_id или "
            "используй стандартный формат CW-{account_id}-01 для холодной воды."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "account_id": {
                    "type": "string",
                    "description": "Номер лицевого счёта",
                },
                "meter_id": {
                    "type": "string",
                    "description": "Идентификатор счётчика (например, CW-1001-01)",
                },
                "value": {
                    "type": "number",
                    "description": "Текущие показания счётчика (куб.м или кВт·ч)",
                },
            },
            "required": ["account_id", "meter_id", "value"],
        },
    },
}

CREATE_SERVICE_REQUEST_SCHEMA = {
    "type": "function",
    "function": {
        "name": "create_service_request",
        "description": (
            "Создать заявку в службу обслуживания: авария, поверка счётчика, "
            "консультация, ремонт. Собери все обязательные данные перед вызовом."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "account_id": {
                    "type": "string",
                    "description": "Номер лицевого счёта",
                },
                "request_type": {
                    "type": "string",
                    "description": "Тип заявки: авария, поверка, консультация, ремонт",
                    "enum": ["авария", "поверка", "консультация", "ремонт"],
                },
                "description": {
                    "type": "string",
                    "description": "Подробное описание проблемы или запроса",
                },
            },
            "required": ["account_id", "request_type", "description"],
        },
    },
}

SEARCH_KNOWLEDGE_BASE_SCHEMA = {
    "type": "function",
    "function": {
        "name": "search_knowledge_base",
        "description": (
            "Поиск ответа в базе знаний (FAQ) по вопросам о тарифах, начислениях, "
            "поверке счётчиков, оплате. Используй при общих вопросах без привязки к счёту."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Поисковый запрос на русском языке",
                }
            },
            "required": ["query"],
        },
    },
}

ALL_SCHEMAS = [
    GET_ACCOUNT_INFO_SCHEMA,
    GET_BALANCE_SCHEMA,
    SUBMIT_METER_READING_SCHEMA,
    CREATE_SERVICE_REQUEST_SCHEMA,
    SEARCH_KNOWLEDGE_BASE_SCHEMA,
]
