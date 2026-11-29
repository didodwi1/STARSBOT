import urllib.request
import urllib.parse
import urllib.error
import json
import time

# --- НАСТРОЙКИ МАГАЗИНА (ЗАПОЛНИ ЭТИ 5 СТРОЧЕК) ---
TOKEN = "9173957915:AAF4jFMzskg5cwOO3YsjYuhrLdYIi2wOR90"
FRAGAPI_TOKEN = "fg_DBOFpjJKWjTWp8JUTmWl5WKEzxouLw1qb5N1x4FJ8Xa"
CRYPTOBOT_TOKEN = "688825:AAfTq0q9h0y7IrVfERSDr2FKMWql4vqOCtN"
CRYSTAL_LOGIN = "de3299cebe50212b71de403cc4c9a1f7f0fcaa19"
CRYSTAL_SECRET = "e5755f9107ace4e89b3f8e434beb214b711af8b4"

STAR_PRICE = 1.4       # Цена за 1 звезду в рублях
MIN_STARS = 50         # Минимум 50 звёзд (требование FragAPI)
MAX_STARS = 10000      # Максимальное количество звёзд
SUPPORT_USER = "@Mavrik016"
# --------------------------------------------------

URL = "https://api." + "telegram.org/bot" + TOKEN.strip() + "/"
FRAG_URL = "https://api." + "fragapi.com"
CRYPTO_URL = "https://pay." + "crypt.bot/api/"
CRYSTAL_URL = "https://api." + "crystalpay.io/v2/"

user_states = {}
completed_invoices = set()

def api_call(method, data=None):
    req_data = urllib.parse.urlencode(data).encode("utf-8") if data else None
    req = urllib.request.urlopen(URL + method, data=req_data, timeout=15)
    return json.loads(req.read().decode("utf-8"))

def crypto_call(method, payload_dict):
    payload = json.dumps(payload_dict).encode("utf-8")
    req = urllib.request.Request(
        CRYPTO_URL + method,
        data=payload,
        headers={
            "Crypto-Pay-API-Token": CRYPTOBOT_TOKEN.strip(),
            "Content-Type": "application/json",
            "User-Agent": "Mozilla/5.0"
        },
        method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="ignore")
        return {"ok": False, "code": e.code, "error": err_body}
    except Exception as e:
        return {"ok": False, "error": str(e)}

def crystal_call(endpoint, payload_dict):
    full_payload = {
        "auth_login": CRYSTAL_LOGIN.strip(),
        "auth_secret": CRYSTAL_SECRET.strip()
    }
    full_payload.update(payload_dict)
    payload = json.dumps(full_payload).encode("utf-8")
    req = urllib.request.Request(
        CRYSTAL_URL + endpoint,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "User-Agent": "Mozilla/5.0"
        },
        method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="ignore")
        return {"error": True, "errors": [f"HTTP {e.code}: {err_body}"]}
    except Exception as e:
        return {"error": True, "errors": [str(e)]}

def send_stars_via_fragapi(recipient_username, quantity):
    clean_name = recipient_username.lstrip("@").strip()
    payload = json.dumps({
        "username": clean_name,
        "quantity": int(quantity),
        "showSender": False
    }).encode("utf-8")

    req = urllib.request.Request(
        FRAG_URL,
        data=payload,
        headers={
            "Authorization": f"Bearer {FRAGAPI_TOKEN.strip()}",
            "Content-Type": "application/json",
            "User-Agent": "Mozilla/5.0"
        },
        method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            body = json.loads(resp.read().decode("utf-8"))
            return True, body
    except urllib.error.HTTPError as e:
        err_text = e.read().decode("utf-8", errors="ignore")
        return False, f"HTTP {e.code}: {err_text}"
    except Exception as e:
        return False, str(e)

def calc_price(stars):
    total = round(stars * STAR_PRICE, 2)
    return int(total) if total.is_integer() else total

def get_main_menu():
    return json.dumps({
        "inline_keyboard": [
            [{"text": "⭐ Купить звёзды", "callback_data": "menu_buy"}],
            [{"text": "🧮 Калькулятор стоимости", "callback_data": "menu_calc"}],
            [
                {"text": "ℹ️ Как это работает?", "callback_data": "menu_info"},
                {"text": "📜 Правила", "callback_data": "menu_rules"}
            ],
            [{"text": "💬 Поддержка и контакты", "callback_data": "menu_support"}]
        ]
    })

def get_packages_menu():
    return json.dumps({
        "inline_keyboard": [
            [
                {"text": f"⭐ 50 звёзд — {calc_price(50)} ₽", "callback_data": "pack_50"},
                {"text": f"⭐ 100 звёзд — {calc_price(100)} ₽", "callback_data": "pack_100"}
            ],
            [
                {"text": f"⭐ 250 звёзд — {calc_price(250)} ₽", "callback_data": "pack_250"},
                {"text": f"⭐ 500 звёзд — {calc_price(500)} ₽", "callback_data": "pack_500"}
            ],
            [{"text": "✏️ Ввести своё количество звёзд", "callback_data": "custom_amount"}],
            [{"text": "🔙 В главное меню", "callback_data": "back_main"}]
        ]
    })

def get_back_menu():
    return json.dumps({
        "inline_keyboard": [
            [{"text": "🔙 Отмена / В главное меню", "callback_data": "back_main"}]
        ]
    })

def ask_recipient(chat_id, stars):
    price = calc_price(stars)
    user_states[chat_id] = {"step": "wait_username", "stars": stars, "price": price}
    kb = json.dumps({
        "inline_keyboard": [
            [{"text": "👤 Купить себе (на мой аккаунт)", "callback_data": "for_myself"}],
            [{"text": "🔙 Отмена", "callback_data": "back_main"}]
        ]
    })
    api_call("sendMessage", {
        "chat_id": chat_id,
        "text": (
            f"✨ Выбрано: {stars} ⭐ (к оплате: {price} ₽)\n\n"
            "Кому отправить звёзды?\n"
            "Напиши @username получателя в чат или нажми кнопку ниже:"
        ),
        "reply_markup": kb
    })

def show_order_summary(chat_id, recipient, stars, price):
    user_states[chat_id] = {
        "step": "ready_to_pay",
        "recipient": recipient,
        "stars": stars,
        "price": price
    }
    kb = json.dumps({
        "inline_keyboard": [
            [{"text": f"🇷🇺 Оплатить рублями — {price} ₽ (СБП / Карта)", "callback_data": "pay_crystal"}],
            [{"text": f"💎 Оплатить криптой — {price} ₽ (CryptoBot)", "callback_data": "pay_crypto"}],
            [{"text": "🔄 Изменить заказ", "callback_data": "menu_buy"}],
            [{"text": "🔙 В главное меню", "callback_data": "back_main"}]
        ]
    })
    api_call("sendMessage", {
        "chat_id": chat_id,
        "text": (
            "🧾 Ваш заказ сформирован:\n\n"
            f"• Товар: {stars} Telegram Stars ⭐\n"
            f"• Получатель: {recipient}\n"
            f"• Итого к оплате: {price} ₽\n\n"
            "Оплачивая заказ, вы соглашаетесь с правилами сервиса (раздел «Правила»).\n"
            "Выбери удобный способ оплаты ниже:"
        ),
        "reply_markup": kb
    })

def fulfill_paid_order(chat_id, inv_key, recipient, stars):
    completed_invoices.add(inv_key)
    user_states.pop(chat_id, None)

    api_call("sendMessage", {
        "chat_id": chat_id,
        "text": "🎉 Оплата подтверждена! Отправляю звёзды через Fragment..."
    })

    ok, result = send_stars_via_fragapi(recipient, stars)
    if ok:
        api_call("sendMessage", {
            "chat_id": chat_id,
            "text": f"✅ Успешно! {stars} ⭐ отправлены на {recipient}. Спасибо за покупку!",
            "reply_markup": get_main_menu()
        })
    else:
        print("Ошибка FragAPI после оплаты:", result)
        api_call("sendMessage", {
            "chat_id": chat_id,
            "text": (
                f"⚠️ Оплата прошла, но при автоотправке возникла заминка.\n"
                f"Напиши в поддержку {SUPPORT_USER} и укажи чек {inv_key} — выдадим вручную!"
            ),
            "reply_markup": get_main_menu()
        })

me = api_call("getMe")
print(f"Магазин @{me.get('result', {}).get('username')} запущен! Все разделы активны.")

offset = 0

while True:
    try:
        updates = api_call("getUpdates", {"offset": offset, "timeout": 10})
        items = updates.get("result") or list()
        for item in items:
            offset = item.get("update_id", 0) + 1

            if "message" in item:
                msg = item.get("message")
                chat_id = msg.get("chat").get("id")
                first_name = msg.get("from", {}).get("first_name", "друг")
                text = msg.get("text", "").strip()

                if text == "/start":
                    user_states.pop(chat_id, None)
                    api_call("sendMessage", {
                        "chat_id": chat_id,
                        "text": (
                            f"Привет, {first_name}! 👋\n\n"
                            "Добро пожаловать в магазин цифровых товаров MavrikStars ⭐\n"
                            "У нас вы можете приобрести внутреннюю валюту Telegram Stars по @username.\n"
                            f"Текущий курс: 1 ⭐ = {STAR_PRICE} ₽ (минимум {MIN_STARS} ⭐).\n\n"
                            "Выбери нужное действие в меню:"
                        ),
                        "reply_markup": get_main_menu()
                    })
                    continue

                state = user_states.get(chat_id)
                if state:
                    step = state.get("step")

                    if step in ("wait_calc", "wait_custom_amount"):
                        if not text.isdigit():
                            api_call("sendMessage", {
                                "chat_id": chat_id,
                                "text": f"Пожалуйста, введи целое число от {MIN_STARS} до {MAX_STARS} (например: 75):",
                                "reply_markup": get_back_menu()
                            })
                            continue

                        stars = int(text)
                        if stars < MIN_STARS or stars > MAX_STARS:
                            api_call("sendMessage", {
                                "chat_id": chat_id,
                                "text": f"Можно указать от {MIN_STARS} до {MAX_STARS} звёзд. Попробуй ещё раз:",
                                "reply_markup": get_back_menu()
                            })
                            continue

                        if step == "wait_calc":
                            price = calc_price(stars)
                            user_states.pop(chat_id, None)
                            kb = json.dumps({
                                "inline_keyboard": [
                                    [{"text": f"🛒 Купить эти {stars} ⭐ за {price} ₽", "callback_data": f"pack_{stars}"}],
                                    [{"text": "🧮 Посчитать другое число", "callback_data": "menu_calc"}],
                                    [{"text": "🔙 В главное меню", "callback_data": "back_main"}]
                                ]
                            })
                            api_call("sendMessage", {
                                "chat_id": chat_id,
                                "text": f"🧮 Расчёт готов:\n\n{stars} ⭐ = {price} ₽",
                                "reply_markup": kb
                            })
                        else:
                            ask_recipient(chat_id, stars)

                    elif step == "wait_username":
                        clean_user = text if text.startswith("@") else f"@{text}"
                        if len(clean_user) < 5 or " " in clean_user:
                            api_call("sendMessage", {
                                "chat_id": chat_id,
                                "text": "Некорректный юзернейм. Введи его в формате @username (без пробелов):",
                                "reply_markup": get_back_menu()
                            })
                            continue
                        show_order_summary(chat_id, clean_user, state.get("stars"), state.get("price"))

            elif "callback_query" in item:
                cb = item.get("callback_query")
                chat_id = cb.get("message").get("chat").get("id")
                username = cb.get("from", {}).get("username")
                data = cb.get("data", "")

                if data == "back_main":
                    user_states.pop(chat_id, None)
                    api_call("sendMessage", {
                        "chat_id": chat_id,
                        "text": "Главное меню магазина MavrikStars ⭐\nВыбери нужное действие:",
                        "reply_markup": get_main_menu()
                    })

                elif data == "menu_buy":
                    user_states.pop(chat_id, None)
                    api_call("sendMessage", {
                        "chat_id": chat_id,
                        "text": "Выбери готовый пакет Telegram Stars или укажи своё точное количество:",
                        "reply_markup": get_packages_menu()
                    })

                elif data == "menu_calc":
                    user_states[chat_id] = {"step": "wait_calc"}
                    api_call("sendMessage", {
                        "chat_id": chat_id,
                        "text": (
                            f"🧮 Калькулятор звёзд (курс: 1 ⭐ = {STAR_PRICE} ₽)\n\n"
                            f"Напиши в чат любое количество звёзд (от {MIN_STARS} до {MAX_STARS}), "
                            "и я сразу посчитаю итоговую стоимость:"
                        ),
                        "reply_markup": get_back_menu()
                    })

                elif data == "custom_amount":
                    user_states[chat_id] = {"step": "wait_custom_amount"}
                    api_call("sendMessage", {
                        "chat_id": chat_id,
                        "text": f"✏️ Напиши в чат нужное количество звёзд (от {MIN_STARS} до {MAX_STARS}):",
                        "reply_markup": get_back_menu()
                    })

                elif data.startswith("pack_"):
                    stars = int(data.replace("pack_", ""))
                    ask_recipient(chat_id, stars)

                elif data == "for_myself":
                    state = user_states.get(chat_id)
                    if not state:
                        api_call("sendMessage", {"chat_id": chat_id, "text": "Заказ устарел, начни заново через /start"})
                    elif not username:
                        api_call("sendMessage", {
                            "chat_id": chat_id,
                            "text": "У твоего аккаунта в Telegram не задан @username в настройках профиля. Введи его вручную в чат:",
                            "reply_markup": get_back_menu()
                        })
                    else:
                        show_order_summary(chat_id, f"@{username}", state.get("stars"), state.get("price"))

                elif data == "pay_crystal":
                    state = user_states.get(chat_id)
                    if not state or state.get("step") != "ready_to_pay":
                        api_call("sendMessage", {"chat_id": chat_id, "text": "Заказ устарел, начни заново через /start"})
                    else:
                        stars = state.get("stars")
                        price = state.get("price")
                        recipient = state.get("recipient")

                        res = crystal_call("invoice/create/", {
                            "amount": price,
                            "type": "purchase",
                            "lifetime": 15,
                            "description": f"Покупка {stars} Telegram Stars для {recipient}"
                        })

                        if not res.get("error") and res.get("url"):
                            inv_id = str(res.get("id"))
                            pay_url = res.get("url")
                            user_states[chat_id] = {
                                "step": "waiting_payment",
                                "provider": "crystal",
                                "invoice_id": inv_id,
                                "recipient": recipient,
                                "stars": stars,
                                "price": price
                            }
                            kb = json.dumps({
                                "inline_keyboard": [
                                    [{"text": f"🇷🇺 Оплатить {price} ₽ (СБП / Карта)", "url": pay_url}],
                                    [{"text": "✅ Я оплатил — Проверить оплату", "callback_data": "check_crystal"}],
                                    [{"text": "🔙 Отменить заказ", "callback_data": "back_main"}]
                                ]
                            })
                            api_call("sendMessage", {
                                "chat_id": chat_id,
                                "text": (
                                    f"💳 Счёт CrystalPay на сумму {price} ₽ создан!\n\n"
                                    "1. Нажми кнопку «Оплатить (СБП / Карта)» и заверши перевод (счёт действует 15 минут).\n"
                                    "2. Вернись сюда и нажми «✅ Я оплатил — Проверить оплату» — звёзды отправятся автоматически!"
                                ),
                                "reply_markup": kb
                            })
                        else:
                            print("Ошибка CrystalPay:", res)
                            api_call("sendMessage", {
                                "chat_id": chat_id,
                                "text": (
                                    "❌ Оплата рублями временно недоступна (касса проходит проверку модерации).\n"
                                    "Попробуй оплатить через CryptoBot или напиши в поддержку: " + SUPPORT_USER
                                ),
                                "reply_markup": get_main_menu()
                            })

                elif data == "check_crystal":
                    state = user_states.get(chat_id)
                    if not state or state.get("provider") != "crystal":
                        api_call("sendMessage", {
                            "chat_id": chat_id,
                            "text": "Данные заказа не найдены или устарели. Если ты оплатил счёт, напиши в поддержку: " + SUPPORT_USER,
                            "reply_markup": get_main_menu()
                        })
                    else:
                        inv_id = state.get("invoice_id")
                        inv_key = f"crystal_{inv_id}"
                        if inv_key in completed_invoices:
                            api_call("sendMessage", {
                                "chat_id": chat_id,
                                "text": "✅ Звёзды по этому счёту уже были отправлены!",
                                "reply_markup": get_main_menu()
                            })
                        else:
                            info = crystal_call("invoice/info/", {"id": inv_id})
                            status = info.get("state")

                            if status == "payed":
                                fulfill_paid_order(chat_id, inv_key, state.get("recipient"), state.get("stars"))
                            elif status in ("notpayed", "processing"):
                                api_call("sendMessage", {
                                    "chat_id": chat_id,
                                    "text": "⏳ Оплата ещё не поступила. Заверши перевод и нажми кнопку проверки ещё раз!"
                                })
                            else:
                                user_states.pop(chat_id, None)
                                api_call("sendMessage", {
                                    "chat_id": chat_id,
                                    "text": "⌛ Срок действия счёта истёк или платёж отменён. Оформи новый заказ.",
                                    "reply_markup": get_main_menu()
                                })

                elif data == "pay_crypto":
                    state = user_states.get(chat_id)
                    if not state or state.get("step") != "ready_to_pay":
                        api_call("sendMessage", {"chat_id": chat_id, "text": "Заказ устарел, начни заново через /start"})
                    else:
                        stars = state.get("stars")
                        price = state.get("price")
                        recipient = state.get("recipient")

                        res = crypto_call("createInvoice", {
                            "currency_type": "fiat",
                            "fiat": "RUB",
                            "accepted_assets": "USDT,TON,BTC,ETH,LTC,BNB,TRX,USDC",
                            "amount": str(price),
                            "description": f"Покупка {stars} Telegram Stars для {recipient}",
                            "expires_in": 900
                        })

                        if res.get("ok"):
                            inv = res.get("result", {})
                            invoice_id = inv.get("invoice_id")
                            pay_url = inv.get("bot_invoice_url")
                            user_states[chat_id] = {
                                "step": "waiting_payment",
                                "provider": "crypto",
                                "invoice_id": invoice_id,
                                "recipient": recipient,
                                "stars": stars,
                                "price": price
                            }
                            kb = json.dumps({
                                "inline_keyboard": [
                                    [{"text": f"💎 Оплатить {price} ₽ в CryptoBot", "url": pay_url}],
                                    [{"text": "✅ Я оплатил — Проверить оплату", "callback_data": "check_crypto"}],
                                    [{"text": "🔙 Отменить заказ", "callback_data": "back_main"}]
                                ]
                            })
                            api_call("sendMessage", {
                                "chat_id": chat_id,
                                "text": (
                                    f"💳 Счёт CryptoBot #{invoice_id} на сумму {price} ₽ создан!\n\n"
                                    "1. Нажми кнопку «Оплатить в CryptoBot» и заверши перевод (счёт действует 15 минут).\n"
                                    "2. Вернись сюда и нажми «✅ Я оплатил — Проверить оплату» — звёзды отправятся автоматически!"
                                ),
                                "reply_markup": kb
                            })
                        else:
                            print("Ошибка CryptoBot:", res)
                            api_call("sendMessage", {
                                "chat_id": chat_id,
                                "text": f"❌ Не удалось создать счёт в CryptoBot. Напиши в поддержку: {SUPPORT_USER}",
                                "reply_markup": get_main_menu()
                            })

                elif data == "check_crypto":
                    state = user_states.get(chat_id)
                    if not state or state.get("provider") != "crypto":
                        api_call("sendMessage", {
                            "chat_id": chat_id,
                            "text": "Данные заказа не найдены или устарели. Если ты оплатил счёт, напиши в поддержку: " + SUPPORT_USER,
                            "reply_markup": get_main_menu()
                        })
                    else:
                        invoice_id = state.get("invoice_id")
                        inv_key = f"crypto_{invoice_id}"
                        if inv_key in completed_invoices:
                            api_call("sendMessage", {
                                "chat_id": chat_id,
                                "text": "✅ Звёзды по этому счёту уже были отправлены!",
                                "reply_markup": get_main_menu()
                            })
                        else:
                            check_res = crypto_call("getInvoices", {"invoice_ids": [invoice_id]})
                            items_inv = check_res.get("result", {}).get("items") or list()
                            first_inv = next(iter(items_inv), {})
                            status = first_inv.get("status")

                            if status == "paid":
                                fulfill_paid_order(chat_id, inv_key, state.get("recipient"), state.get("stars"))
                            elif status == "expired":
                                user_states.pop(chat_id, None)
                                api_call("sendMessage", {
                                    "chat_id": chat_id,
                                    "text": "⌛ Время действия счёта истекло. Оформи новый заказ через меню.",
                                    "reply_markup": get_main_menu()
                                })
                            else:
                                api_call("sendMessage", {
                                    "chat_id": chat_id,
                                    "text": "⏳ Оплата ещё не поступила. Заверши перевод в CryptoBot и нажми кнопку проверки ещё раз!"
                                })

                elif data == "menu_info":
                    api_call("sendMessage", {
                        "chat_id": chat_id,
                        "text": (
                            "ℹ️ Как проходит покупка:\n\n"
                            f"1. Выбираешь нужное количество звёзд (от {MIN_STARS} штук).\n"
                            "2. Указываешь свой @username или ник друга.\n"
                            "3. Выбираешь удобный способ оплаты: рублями (СБП / карта) или криптовалютой.\n"
                            "4. Нажимаешь «Проверить оплату» — и звёзды моментально приходят на аккаунт!"
                        ),
                        "reply_markup": get_main_menu()
                    })

                elif data == "menu_rules":
                    api_call("sendMessage", {
                        "chat_id": chat_id,
                        "text": (
                            "📜 Правила сервиса и пользовательское соглашение:\n\n"
                            "1. Сервис MavrikStars оказывает услуги по пополнению баланса Telegram Stars по указанному пользователем @username.\n"
                            "2. Пользователь обязан проверить правильность ввода @username получателя до совершения оплаты.\n"
                            "3. Цифровой товар (Telegram Stars) после успешного зачисления на указанный аккаунт возврату и обмену не подлежит.\n"
                            "4. В случае технического сбоя при автовыдаче средства возвращаются или заказ выполняется вручную через поддержку.\n"
                            f"5. Контакты службы поддержки (24/7): {SUPPORT_USER}"
                        ),
                        "reply_markup": get_main_menu()
                    })

                elif data == "menu_support":
                    api_call("sendMessage", {
                        "chat_id": chat_id,
                        "text": (
                            "💬 Контакты и служба поддержки MavrikStars:\n\n"
                            f"• Telegram поддержки: {SUPPORT_USER}\n"
                            "• Режим работы магазина: 24/7 (автоматически)\n"
                            "• Среднее время ответа оператора: до 30 минут"
                        ),
                        "reply_markup": get_main_menu()
                    })

                api_call("answerCallbackQuery", {"callback_query_id": cb.get("id")})

    except Exception as e:
        print("Ошибка:", e)
        time.sleep(2)