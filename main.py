import asyncio
import math
import random
import sqlite3
import time
from threading import Thread

from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import BotCommand, CallbackQuery, Message
from flask import Flask

from config import ADMIN_ID, BOT_TOKEN
from database import (
    clear_personal_results,
    get_personal_results,
    save_daily_result,
    save_personal_result,
    save_user,
)
from keyboards import main_menu, option_buttons

# ==================================================
# FLASK KEEP-ALIVE (RENDER UCHUN)
# ==================================================
app = Flask(__name__)


@app.route("/")
def home():
    return "🤖 Matematika bot ishlamoqda!"


@app.route("/health")
def health():
    return "Ok", 200


def run_flask() -> None:
    app.run(host="0.0.0.0", port=8080, use_reloader=False)


# ==================================================
# BOT SOZLAMALARI
# ==================================================
if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN topilmadi!")

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())
user_test_data: dict[int, dict] = {}


class RegisterState(StatesGroup):
    waiting_for_first_name = State()
    waiting_for_last_name = State()


def is_admin(user_id: int) -> bool:
    return user_id == ADMIN_ID


async def setup_admin_commands() -> None:
    commands = [
        BotCommand(command="users_count", description="🧑‍🤝‍🧑 Foydalanuvchilar soni"),
        BotCommand(command="boardcast", description="📢 Xabar tarqatish"),
        BotCommand(command="clear_daily", description="🗑️ Kunlik natijalarni tozalash"),
        BotCommand(command="get_stats", description="📈 Eng yaxshi natijalar"),
        BotCommand(command="export_users", description="📤 Foydalanuvchilarni eksport qilish"),
    ]
    await bot.set_my_commands(commands)


def _add_q(questions: list[dict], question: str, options: list, correct_val) -> None:
    unique_opts = list(dict.fromkeys(options))
    if correct_val not in unique_opts:
        unique_opts[0] = correct_val
    random.shuffle(unique_opts)
    questions.append({
        "question": question,
        "options": unique_opts,
        "correct": unique_opts.index(correct_val),
    })


def generate_standard_questions() -> list[dict]:
    questions: list[dict] = []

    # 1. Qo'shish
    a, b = random.randint(1, 100), random.randint(1, 100)
    correct = a + b
    _add_q(questions, f"{a} + {b} = ?", [correct, correct + 1, correct - 1, correct + 2], correct)

    # 2. Ayirish
    a, b = random.randint(20, 100), random.randint(1, 19)
    correct = a - b
    _add_q(questions, f"{a} - {b} = ?", [correct, correct + 1, correct - 1, correct + 2], correct)

    # 3. Ko'paytirish
    a, b = random.randint(2, 20), random.randint(2, 15)
    correct = a * b
    _add_q(questions, f"{a} × {b} = ?", [correct, correct + 2, correct - 2, correct + 5], correct)

    # 4. Bo'lish
    a, b = random.randint(10, 100), random.randint(2, 10)
    correct = round(a / b, 2)
    _add_q(
        questions,
        f"{a} ÷ {b} = ? (2 xonagacha)",
        [correct, round(correct + 0.5, 2), round(correct - 0.5, 2), round(correct + 1, 2)],
        correct,
    )

    # 5. Daraja
    x, y = random.randint(2, 10), random.randint(2, 5)
    correct = x**y
    _add_q(questions, f"{x}^{y} = ?", [correct, correct * 2, max(1, correct // 2), correct + 10], correct)

    # 6. Kvadrat ildiz
    y = random.randint(4, 100)
    correct = round(math.sqrt(y), 2)
    _add_q(
        questions,
        f"√{y} = ? (2 xonagacha)",
        [correct, round(correct + 1, 2), max(0.0, round(correct - 1, 2)), round(correct + 0.5, 2)],
        correct,
    )

    # 7. EKUK
    a, b = random.randint(2, 30), random.randint(2, 30)
    correct = math.lcm(a, b)
    _add_q(questions, f"{a} va {b} sonlarining EKUK = ?", [correct, correct * 2, max(1, correct // 2), correct + 5], correct)

    # 8. EKUB
    a, b = random.randint(2, 50), random.randint(2, 50)
    correct = math.gcd(a, b)
    _add_q(questions, f"{a} va {b} sonlarining EKUB = ?", [correct, correct * 2, correct + 1, correct + 3], correct)

    # 9. Murakkab daraja
    a, b, c = random.randint(2, 4), random.randint(2, 3), random.randint(2, 2)
    correct = (a**b) ** c
    _add_q(questions, f"({a}^{b})^{c} = ?", [correct, correct * 2, max(1, correct // 2), correct + 10], correct)

    # 10. Ildiz ostida yig'indi
    a, b = random.randint(1, 50), random.randint(1, 50)
    correct = round(math.sqrt(a + b), 2)
    _add_q(
        questions,
        f"√({a} + {b}) = ?",
        [correct, round(correct + 1, 2), max(0.0, round(correct - 1, 2)), round(correct + 0.5, 2)],
        correct,
    )

    # 11. Diskriminant
    a, b, c = random.randint(1, 5), random.randint(-10, 10), random.randint(-10, 10)
    correct = b**2 - 4 * a * c
    _add_q(questions, f"{a}x² + {b}x + {c} = 0 diskriminanti?", [correct, correct + 5, correct - 5, correct + 10], correct)

    # 12. Kvadrat tenglama ildizlari
    a, b, c = random.randint(1, 3), random.randint(-8, 8), random.randint(-8, 8)
    d = b**2 - 4 * a * c
    if d >= 0:
        x1 = round((-b + math.sqrt(d)) / (2 * a), 2)
        x2 = round((-b - math.sqrt(d)) / (2 * a), 2)
        correct = f"{x1} va {x2}"
    else:
        correct = "Haqiqiy ildiz yo'q"
    _add_q(questions, f"{a}x² + {b}x + {c} = 0 ildizlari?", [correct, "1 va 2", "-1 va -2", "Haqiqiy ildiz yo'q"], correct)

    # 13. Viyet teoremasi (ildizlar yig'indisi)
    a, b, c = random.randint(1, 5), random.randint(-10, 10), random.randint(-10, 10)
    correct = round(-b / a, 2)
    _add_q(
        questions,
        f"{a}x² + {b}x + {c} = 0 ildizlari yig'indisi?",
        [correct, round(correct + 1, 2), round(correct - 1, 2), round(correct + 2, 2)],
        correct,
    )

    # 14. Logarifm
    a = random.randint(2, 5)
    exp = random.randint(1, 3)
    b = a**exp
    _add_q(questions, f"log_{a}({b}) = ?", [exp, exp + 1, max(0, exp - 1), exp + 2], exp)

    # 15. Logarifm ko'paytmasi
    a = random.randint(2, 4)
    p, q = random.randint(1, 3), random.randint(1, 3)
    correct = p + q
    _add_q(questions, f"log_{a}({a**p}) + log_{a}({a**q}) = ?", [correct, correct + 1, max(0, correct - 1), correct + 2], correct)

    # 16. Logarifmik tenglama
    a, b = random.randint(2, 4), random.randint(1, 3)
    correct = a**b
    _add_q(questions, f"log_{a}(x) = {b} bo'lsa, x = ?", [correct, correct * 2, max(1, correct // 2), correct + 3], correct)

    # 17. Funksiya choraklari
    functions = [
        ("y = 2x + 1", "1, 2, 3"),
        ("y = -x + 5", "1, 2, 4"),
        ("y = x²", "1, 2"),
        ("y = 3/x", "1, 3"),
        ("y = -2/x", "2, 4"),
    ]
    func_name, correct_ch = random.choice(functions)
    _add_q(questions, f"{func_name} qaysi choraklardan o'tadi?", ["1, 2, 3", "1, 2, 4", "1, 2", "1, 3", "2, 4"], correct_ch)

    # 18. sin
    angle = random.choice([0, 30, 45, 60, 90])
    correct = round(math.sin(math.radians(angle)), 2)
    _add_q(
        questions,
        f"sin({angle}°) = ?",
        [correct, round(correct + 0.3, 2), max(0.0, round(correct - 0.3, 2)), round(1 - correct, 2)],
        correct,
    )

    # 19. tan
    angle = random.choice([0, 30, 45, 60])
    correct = round(math.tan(math.radians(angle)), 2)
    _add_q(questions, f"tan({angle}°) = ?", [correct, round(correct + 0.5, 2), max(0.0, round(correct - 0.5, 2)), 1.0], correct)

    # 20. Asosiy trigonometrik ayniyat
    angle = random.randint(0, 360)
    _add_q(questions, f"sin²({angle}°) + cos²({angle}°) = ?", [1, 0, -1, 2], 1)

    # 21. Arifmetik progressiya
    a1, d, n = random.randint(1, 10), random.randint(1, 5), random.randint(3, 10)
    correct = a1 + (n - 1) * d
    _add_q(questions, f"a₁={a1}, d={d}. a_{n} = ?", [correct, correct + d, correct - d, correct + 2 * d], correct)

    # 22. Geometrik progressiya
    b1, q, n = random.randint(1, 5), random.randint(2, 4), random.randint(3, 6)
    correct = b1 * (q ** (n - 1))
    _add_q(questions, f"b₁={b1}, q={q}. b_{n} = ?", [correct, correct * q, max(1, correct // q), correct + 5], correct)

    # 23-25. Hosila
    a, b = random.randint(2, 10), random.randint(1, 10)
    _add_q(questions, f"y = {a}x + {b} hosilasi?", [a, a + 1, a - 1, b], a)

    a, b = random.randint(2, 5), random.randint(2, 5)
    ans = f"{2*a}x + {b}"
    _add_q(questions, f"y = {a}x² + {b}x hosilasi?", [ans, f"{a}x + {b}", f"{2*a}x", f"{2*a}x + {b+1}"], ans)

    a, b = random.randint(1, 3), random.randint(1, 3)
    ans = f"{3*a}x² + {b}"
    _add_q(questions, f"y = {a}x³ + {b}x hosilasi?", [ans, f"{2*a}x + {b}", f"{3*a}x²", f"{a}x² + {b}"], ans)

    # 26-27. Integral
    a = random.randint(2, 5)
    ans = f"({a}/2)x² + C"
    _add_q(questions, f"∫{a}x dx = ?", [ans, f"{a}x + C", f"{a}x² + C", f"({a}/3)x³ + C"], ans)

    a, b = random.randint(2, 4), random.randint(1, 5)
    ans = f"({a}/3)x³ + {b}x + C"
    _add_q(questions, f"∫({a}x² + {b}) dx = ?", [ans, f"{a}x³ + {b}x + C", f"{a}x² + {b}x + C", f"({a}/2)x² + {b} + C"], ans)

    # 28. Pifagor
    a, b = random.randint(3, 10), random.randint(3, 10)
    correct = round(math.hypot(a, b), 2)
    _add_q(questions, f"Katetlari {a} va {b}. Gipotenuzasi?", [correct, round(correct + 1, 2), round(correct - 1, 2), round(correct + 0.5, 2)], correct)

    # 29. Faktorial
    n = random.randint(3, 7)
    correct = math.factorial(n)
    _add_q(questions, f"{n}! = ?", [correct, correct * 2, max(1, correct // 2), correct + 10], correct)

    # 30. Juft/Toq
    num = random.randint(10, 100)
    ans = "Juft" if num % 2 == 0 else "Toq"
    _add_q(questions, f"{num} soni qaysi turga kiradi?", ["Juft", "Toq", "Tub", "Murakkab"], ans)

    return questions


def analyze_answers(questions: list[dict], answers: list[dict]) -> list[dict]:
    wrongs = []
    for idx, ans in enumerate(answers, 1):
        if not ans["is_correct"]:
            q = questions[idx - 1]
            wrongs.append({
                "num": idx,
                "question": q["question"],
                "user_choice": ans["choice"],
                "correct": q["options"][q["correct"]],
            })
    return wrongs


async def send_question(message: Message, user_id: int) -> None:
    data = user_test_data.get(user_id)
    if not data:
        return

    q_index = data["current_q"]
    questions = data["questions"]

    if q_index >= len(questions):
        time_spent = int(time.time() - data["start_time"])
        correct_count = sum(1 for a in data["answers"] if a["is_correct"])
        wrong_answers = analyze_answers(questions, data["answers"])

        minutes, seconds = divmod(time_spent, 60)
        time_str = f"{minutes} daqiqa {seconds} soniya" if minutes > 0 else f"{seconds} soniya"
        pct = int(correct_count / len(questions) * 100)

        result_text = (
            "✔️ **Test tugadi!**\n\n"
            f"📊 **To'g'ri javob:** {correct_count}/{len(questions)}\n"
            f"🕘 **Umumiy vaqt:** {time_str}\n"
            f"📈 **Natija:** {pct}%\n\n"
        )
        if wrong_answers:
            result_text += f"❌ **Xato qilingan savollar ({len(wrong_answers)} ta):**\n\n"
            for wa in wrong_answers[:10]:
                result_text += (
                    f"**{wa['num']}.** {wa['question']}\n"
                    f"Siz: {wa['user_choice']} ❌ | ✔️ {wa['correct']}\n\n"
                )
            if len(wrong_answers) > 10:
                result_text += f"... va yana {len(wrong_answers) - 10} ta xato\n"

        await message.answer(result_text, parse_mode="Markdown")

        save_personal_result(user_id, data["test_name"], correct_count, time_spent)
        with sqlite3.connect("math_bot.db") as conn:
            row = conn.execute(
                "SELECT first_name, last_name FROM users WHERE user_id = ?",
                (user_id,),
            ).fetchone()
        if row:
            first_name, last_name = row
            save_daily_result(user_id, first_name, last_name, correct_count, time_spent)

        del user_test_data[user_id]
        await message.answer("📚 Yana test yechish uchun menyudan foydalaning.", reply_markup=main_menu())
        return

    q_data = questions[q_index]
    remaining = len(questions) - q_index
    text = (
        f"❔ **Savol {q_index + 1}/{len(questions)}**\n"
        f"🗒️ Qolgan savollar: {remaining}\n\n"
        f"{q_data['question']}"
    )
    msg = await message.answer(text, parse_mode="Markdown", reply_markup=option_buttons(q_data["options"]))
    data["message_id"] = msg.message_id


# ==================================================
# RO'YXATDAN O'TISH
# ==================================================
@dp.message(Command("start"))
async def cmd_start(message: Message, state: FSMContext) -> None:
    await state.set_state(RegisterState.waiting_for_first_name)
    await message.answer(
        "🤖 **Assalomu alaykum! Matematika botiga xush kelibsiz!**\n\n"
        "🗒️ Har bir test 30 ta savoldan iborat.\n"
        "📊 Test tugagach, natijalaringiz va xato savollaringiz ko'rsatiladi.\n\n"
        "📑 **Iltimos, ismingizni kiriting:**",
        parse_mode="Markdown",
    )


@dp.message(RegisterState.waiting_for_first_name)
async def get_first_name(message: Message, state: FSMContext) -> None:
    await state.update_data(first_name=(message.text or "").strip())
    await state.set_state(RegisterState.waiting_for_last_name)
    await message.answer("📝 **Endi familiyangizni kiriting:**", parse_mode="Markdown")


@dp.message(RegisterState.waiting_for_last_name)
async def get_last_name(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    first_name = data["first_name"]
    last_name = (message.text or "").strip()
    save_user(message.from_user.id, first_name, last_name)
    await state.clear()
    await message.answer(
        f"✔️ **Xush kelibsiz, {first_name} {last_name}!**",
        parse_mode="Markdown",
        reply_markup=main_menu(),
    )


# ==================================================
# TEST YECHISH
# ==================================================
@dp.message(lambda msg: msg.text == "📚 Testni boshlash")
async def start_test(message: Message) -> None:
    user_id = message.from_user.id
    questions = generate_standard_questions()
    user_test_data[user_id] = {
        "questions": questions,
        "answers": [],
        "start_time": time.time(),
        "current_q": 0,
        "message_id": None,
        "test_name": "Standart test",
    }
    await message.answer("🎯 **Test boshlandi!** Jami 30 ta savol. **Omad!** 🍀", parse_mode="Markdown")
    await send_question(message, user_id)


@dp.callback_query(lambda c: c.data and c.data.startswith("ans_"))
async def handle_answer(callback: CallbackQuery) -> None:
    user_id = callback.from_user.id
    data = user_test_data.get(user_id)
    if not data:
        await callback.answer("Test topilmadi! /start bilan qaytadan boshlang.", show_alert=True)
        return

    q_index = data["current_q"]
    questions = data["questions"]
    if q_index >= len(questions):
        await callback.answer("Test allaqachon tugagan!")
        return

    chosen_idx = int(callback.data.split("_")[1])
    options = questions[q_index]["options"]
    is_correct = chosen_idx == questions[q_index]["correct"]
    choice_text = options[chosen_idx] if 0 <= chosen_idx < len(options) else "?"

    data["answers"].append({"is_correct": is_correct, "choice": choice_text})
    data["current_q"] += 1

    await callback.answer("✔️ To'g'ri!" if is_correct else "❌ Xato!")
    try:
        await callback.message.delete()
    except Exception:
        pass
    await send_question(callback.message, user_id)


# ==================================================
# SHAXSIY NATIJALAR
# ==================================================
@dp.message(lambda msg: msg.text == "📊 Shaxsiy natijalar")
async def show_personal_results(message: Message) -> None:
    results = get_personal_results(message.from_user.id)
    if not results:
        await message.answer("❌ **Siz hali test yechmagansiz!**", parse_mode="Markdown")
        return

    text = "📊 **SIZNING SHAXSIY NATIJALARINGIZ**\n\n"
    for i, (test_name, correct, time_spent, date) in enumerate(results, 1):
        minutes, seconds = divmod(time_spent, 60)
        time_str = f"{minutes} daqiqa {seconds} soniya" if minutes > 0 else f"{seconds} soniya"
        text += (
            f"**{i}.** 📆 {str(date)[:10]}\n"
            f"📚 {test_name} | ✔️ {correct} ta | 🕘 {time_str}\n\n"
        )
    text += "🗑️ Tozalash uchun `/clear_results` yuboring."
    await message.answer(text, parse_mode="Markdown")


@dp.message(Command("clear_results"))
async def clear_results(message: Message) -> None:
    clear_personal_results(message.from_user.id)
    await message.answer("✔️ **Barcha shaxsiy natijalaringiz tozalandi.**", parse_mode="Markdown")


async def main() -> None:
    Thread(target=run_flask, daemon=True).start()
    await setup_admin_commands()
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
