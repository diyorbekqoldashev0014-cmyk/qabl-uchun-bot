import asyncio
import logging
import os
from datetime import datetime
from aiohttp import web
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import CommandStart, Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import (
    InlineKeyboardMarkup, InlineKeyboardButton,
    ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove
)

logging.basicConfig(level=logging.INFO)

BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_IDS = {a.strip() for a in os.getenv("ADMIN_CHAT_ID", "").split(",") if a.strip()}
PORT = int(os.getenv("PORT", 8080))


def is_admin(user_id: int) -> bool:
    return str(user_id) in ADMIN_IDS


bot = Bot(token=BOT_TOKEN)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)

arizalar: dict[str, dict] = {}
ariza_counter = 0

# ==================================================
# MAKTAB MA'LUMOTI
# ==================================================
MAKTAB_MALUMOT = (
    "🏫 Bizning Maktab Haqida\n\n"
    "💫 Yaypandagi eng sifatli ta'lim maskani!\n\n"
    "📚 Ixtisoslashgan yo'nalishlar (yuqori sinflar):\n"
    "🩺 Tibbiyot\n"
    "⚖️ Yurisprudensiya\n"
    "💰 Iqtisod\n"
    "💻 IT (Axborot texnologiyalari)\n\n"
    "📞 Aloqa uchun: +998 77 141 20 25"
)

# ==================================================
# STATES
# ==================================================
class Royxat(StatesGroup):
    ism_familiya = State()
    sinf = State()
    yonalish = State()
    manzil = State()
    telefon = State()

# ==================================================
# KLAVIATURALAR
# ==================================================
def asosiy_menyu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🏫 Maktab haqida ma'lumot", callback_data="maktab_malumot")],
        [InlineKeyboardButton(text="📝 Ro'yxatdan o'tish", callback_data="royxat_boshlash")]
    ])


def sinf_klaviatura() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔒 Boshlang'ich ta'lim", callback_data="sinf_boshlangich")],
        [
            InlineKeyboardButton(text="1-sinf", callback_data="sinf_1"),
            InlineKeyboardButton(text="2-sinf", callback_data="sinf_2"),
            InlineKeyboardButton(text="3-sinf", callback_data="sinf_3"),
        ],
        [
            InlineKeyboardButton(text="4-sinf", callback_data="sinf_4"),
            InlineKeyboardButton(text="5-sinf", callback_data="sinf_5"),
            InlineKeyboardButton(text="6-sinf", callback_data="sinf_6"),
        ],
        [
            InlineKeyboardButton(text="7-sinf", callback_data="sinf_7"),
            InlineKeyboardButton(text="8-sinf", callback_data="sinf_8"),
            InlineKeyboardButton(text="9-sinf", callback_data="sinf_9"),
        ],
        [
            InlineKeyboardButton(text="10-sinf", callback_data="sinf_10"),
            InlineKeyboardButton(text="11-sinf", callback_data="sinf_11"),
        ],
    ])


def yonalish_klaviatura() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🩺 Tibbiyot", callback_data="yon_tibbiyot")],
        [InlineKeyboardButton(text="⚖️ Yurisprudensiya (Huquqshunoslik)", callback_data="yon_huquq")],
        [InlineKeyboardButton(text="💰 Iqtisod", callback_data="yon_iqtisod")],
        [InlineKeyboardButton(text="💻 IT (Axborot texnologiyalari)", callback_data="yon_it")],
        [InlineKeyboardButton(text="📚 Maxsus tayyorgarlik", callback_data="yon_maxsus")],
    ])


def admin_menyu(ariza_id: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="✔️ Qabul qilish", callback_data=f"tasdiq_{ariza_id}"),
        InlineKeyboardButton(text="❌ Rad etish", callback_data=f"rad_{ariza_id}"),
    ]])

# ==================================================
# WEB SERVER (24/7 uchun)
# ==================================================
async def health(request: web.Request) -> web.Response:
    return web.Response(text="Bot ishlayapti!", status=200)


async def start_web() -> None:
    app = web.Application()
    app.router.add_get("/", health)
    app.router.add_get("/health", health)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", PORT)
    await site.start()
    logging.info(f"Web server port {PORT} da ishga tushdi")

# ==================================================
# KOMANDALAR
# ==================================================
@dp.message(CommandStart())
async def start(message: types.Message, state: FSMContext) -> None:
    await state.clear()
    ism = message.from_user.first_name or "Foydalanuvchi"
    await message.answer(
        f"👋🏻 Assalomu alaykum, {ism}!\n\n"
        f"Xush kelibsiz! Quyidagi bo'limlardan birini tanlang:",
        reply_markup=asosiy_menyu()
    )


@dp.message(Command("bekor"))
async def bekor(message: types.Message, state: FSMContext) -> None:
    holat = await state.get_state()
    if holat:
        await state.clear()
        await message.answer(
            "❌ Ro'yxatdan o'tish bekor qilindi.\n\n🏠 /start",
            reply_markup=ReplyKeyboardRemove()
        )
    else:
        await message.answer("⚠️ Hozir aktiv jarayon yo'q. /start bosing.")


@dp.message(Command("statistika"))
async def statistika(message: types.Message) -> None:
    if not is_admin(message.from_user.id):
        return
    jami = len(arizalar)
    qabul = sum(1 for a in arizalar.values() if a.get("holat") == "qabul")
    rad = sum(1 for a in arizalar.values() if a.get("holat") == "rad")
    kutilmoqda = sum(1 for a in arizalar.values() if a.get("holat") == "kutilmoqda")
    await message.answer(
        f"📊 Statistika:\n\n"
        f"🗒️ Jami arizalar: {jami}\n"
        f"✔️ Qabul qilingan: {qabul}\n"
        f"❌ Rad etilgan: {rad}\n"
        f"⌛ Kutilmoqda: {kutilmoqda}"
    )

# ==================================================
# MAKTAB MA'LUMOTI & RO'YXAT BOSHLASH
# ==================================================
@dp.callback_query(F.data == "maktab_malumot")
async def maktab_info(callback: types.CallbackQuery) -> None:
    await callback.message.answer(MAKTAB_MALUMOT)
    await callback.answer()


@dp.callback_query(F.data == "royxat_boshlash")
async def royxat_boshlash(callback: types.CallbackQuery, state: FSMContext) -> None:
    await state.set_state(Royxat.ism_familiya)
    await callback.message.answer(
        "📝 Ro'yxatdan o'tish boshlandi!\n\n"
        "Bekor qilish uchun /bekor\n\n"
        "🖋️ Ism va familiyangizni kiriting:\n"
        "(Masalan: Aliyev Sardor)",
        reply_markup=ReplyKeyboardRemove()
    )
    await callback.answer()

# ==================================================
# BOSQICHLAR
# ==================================================
@dp.message(Royxat.ism_familiya)
async def ism_olish(message: types.Message, state: FSMContext) -> None:
    ism_familiya = (message.text or "").strip()
    if len(ism_familiya) < 3:
        await message.answer("⚠️ Iltimos, to'liq ism va familiyangizni kiriting.")
        return
    await state.update_data(ism_familiya=ism_familiya)
    await message.answer(
        f"🧑🏻‍✈️ Ism: {ism_familiya}\n\nQaysi sinfda o'qiyapsiz?",
        reply_markup=sinf_klaviatura()
    )
    await state.set_state(Royxat.sinf)


@dp.callback_query(Royxat.sinf, F.data.startswith("sinf_"))
async def sinf_olish(callback: types.CallbackQuery, state: FSMContext) -> None:
    sinf_map = {
        "sinf_boshlangich": "Boshlang'ich ta'lim",
        "sinf_1": "1-sinf", "sinf_2": "2-sinf", "sinf_3": "3-sinf",
        "sinf_4": "4-sinf", "sinf_5": "5-sinf", "sinf_6": "6-sinf",
        "sinf_7": "7-sinf", "sinf_8": "8-sinf", "sinf_9": "9-sinf",
        "sinf_10": "10-sinf", "sinf_11": "11-sinf",
    }
    sinf = sinf_map.get(callback.data, callback.data)
    await state.update_data(sinf=sinf)
    await callback.message.edit_text(
        f"🎓 Sinf: {sinf}\n\nYo'nalishni tanlang:",
        reply_markup=yonalish_klaviatura()
    )
    await state.set_state(Royxat.yonalish)
    await callback.answer()


@dp.callback_query(Royxat.yonalish, F.data.startswith("yon_"))
async def yonalish_olish(callback: types.CallbackQuery, state: FSMContext) -> None:
    yon_map = {
        "yon_tibbiyot": "🩺 Tibbiyot",
        "yon_huquq": "⚖️ Yurisprudensiya (Huquqshunoslik)",
        "yon_iqtisod": "💰 Iqtisod",
        "yon_it": "💻 IT (Axborot texnologiyalari)",
        "yon_maxsus": "📚 Maxsus tayyorgarlik",
    }
    yonalish = yon_map.get(callback.data, callback.data)
    await state.update_data(yonalish=yonalish)
    await callback.message.edit_text(
        f"📌 Yo'nalish: {yonalish}\n\n"
        f"Yashash manzilingizni kiriting:\n"
        f"(Masalan: Farg'ona vil., Yaypan tumani)"
    )
    await state.set_state(Royxat.manzil)
    await callback.answer()


@dp.message(Royxat.manzil)
async def manzil_olish(message: types.Message, state: FSMContext) -> None:
    manzil = (message.text or "").strip()
    await state.update_data(manzil=manzil)
    keyboard = ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="📱 Telefon raqamini yuborish", request_contact=True)]],
        resize_keyboard=True,
        one_time_keyboard=True
    )
    await message.answer(
        f"🎈 Manzil: {manzil}\n\n"
        f"Siz bilan bog'lanishimiz uchun telefon raqamingizni yuboring:",
        reply_markup=keyboard
    )
    await state.set_state(Royxat.telefon)


@dp.message(Royxat.telefon)
async def telefon_olish(message: types.Message, state: FSMContext) -> None:
    global ariza_counter
    telefon = message.contact.phone_number if message.contact else (message.text or "").strip()
    await state.update_data(telefon=telefon)
    data = await state.get_data()

    user_id = message.from_user.id
    username = message.from_user.username or ""
    ariza_counter += 1
    now = datetime.now()
    ariza_id = f"{user_id}_{int(now.timestamp())}"

    arizalar[ariza_id] = {
        "raqam": ariza_counter,
        "user_id": user_id,
        "username": username,
        "holat": "kutilmoqda",
        "sana": now.strftime("%d.%m.%Y %H:%M"),
        **data
    }

    await message.answer(
        f"✔️ Arizangiz qabul qilindi!\n\n"
        f"🗒️ Ariza #{ariza_counter}\n\n"
        f"🧑🏻‍✈️ Ism: {data.get('ism_familiya')}\n"
        f"🎓 Sinf: {data.get('sinf')}\n"
        f"📌 Yo'nalish: {data.get('yonalish')}\n"
        f"🎈 Manzil: {data.get('manzil')}\n"
        f"📞 Telefon: {telefon}\n\n"
        f"⌛ Arizangiz ko'rib chiqilmoqda.\n"
        f"E'tiboringiz uchun rahmat! 🙏\n\n"
        f"🏠 Bosh menyu: /start",
        reply_markup=ReplyKeyboardRemove()
    )

    admin_xabar = (
        f"🔔 YANGI ARIZA #{ariza_counter}\n"
        f"📅 {now.strftime('%d.%m.%Y %H:%M')}\n\n"
        f"🧑🏻‍✈️ Ism: {data.get('ism_familiya')}\n"
        f"🎓 Sinf: {data.get('sinf')}\n"
        f"📌 Yo'nalish: {data.get('yonalish')}\n"
        f"🎈 Manzil: {data.get('manzil')}\n"
        f"📞 Telefon: {telefon}\n"
        f"🆔 Telegram ID: {user_id}\n"
        f"🧑🏻‍✈️ Username: @{username or 'yoq'}"
    )
    for admin_id in ADMIN_IDS:
        try:
            await bot.send_message(
                chat_id=admin_id,
                text=admin_xabar,
                reply_markup=admin_menyu(ariza_id)
            )
        except Exception as e:
            logging.error(f"Admin xabar xato: {e}")

    await state.clear()

# ==================================================
# ADMIN QARORLARI
# ==================================================
async def _ariza_qaror(callback: types.CallbackQuery, holat: str) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("⛔ Ruxsat yo'q!", show_alert=True)
        return

    prefix = "tasdiq_" if holat == "qabul" else "rad_"
    ariza_id = callback.data.removeprefix(prefix)
    ariza = arizalar.get(ariza_id)
    if not ariza:
        await callback.answer("⚠️ Ariza topilmadi!", show_alert=True)
        return
    if ariza["holat"] != "kutilmoqda":
        await callback.answer("⚠️ Bu ariza allaqachon ko'rib chiqilgan!", show_alert=True)
        return

    ariza["holat"] = holat
    user_id = ariza["user_id"]

    if holat == "qabul":
        belgi = "\n\n✔️ QABUL QILINDI"
        xabar = (
            "🎉 Tabriklaymiz!\n\n"
            "✔️ Arizangiz qabul qilindi!\n"
            "Tez orada siz bilan bog'lanamiz.\n\n"
            "📞 +998 77 141 20 25"
        )
        toast = "✔️ Qabul qilindi!"
    else:
        belgi = "\n\n❌ RAD ETILDI"
        xabar = (
            "ℹ️ Afsuski, arizangiz hozircha rad etildi.\n"
            "Savollar bo'lsa bog'laning: +998 77 141 20 25"
        )
        toast = "❌ Rad etildi!"

    await callback.message.edit_text((callback.message.text or "") + belgi)
    try:
        await bot.send_message(chat_id=user_id, text=xabar)
    except Exception as e:
        logging.error(f"Foydalanuvchiga xabar xato: {e}")
    await callback.answer(toast)


@dp.callback_query(F.data.startswith("tasdiq_"))
async def tasdiqlash(callback: types.CallbackQuery) -> None:
    await _ariza_qaror(callback, "qabul")


@dp.callback_query(F.data.startswith("rad_"))
async def rad_etish(callback: types.CallbackQuery) -> None:
    await _ariza_qaror(callback, "rad")


async def main() -> None:
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN muhit o'zgaruvchisi topilmadi!")
    await start_web()
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
