import sqlite3
from aiogram import F, Router
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    BufferedInputFile,
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

from bot.db import (
    create_device,
    get_device_by_code,
    list_devices,
    list_employees,
    update_location,
device_exists_by_serial,
)
from bot.qr import make_qr_png

router = Router()

class AddDevice(StatesGroup):
    name = State()
    model = State()
    serial = State()
    location = State()
    responsible = State()

class EditLocation(StatesGroup):
    waiting_text = State()

def device_card_text(row) -> str:
    return (
        f"<b>Инвентарный номер:</b> {row['inv_code']}\n"
        f"<b>Название:</b> {row['name']}\n"
        f"<b>Модель:</b> {row['model']}\n"
        f"<b>Серийный номер:</b> {row['serial_number']}\n"
        f"<b>Местоположение:</b> {row['location']}\n"
        f"<b>Ответственный:</b> {row['responsible_name'] or 'не назначен'}\n"
        f"<b>Обновлено:</b> {row['updated_at']}"
    )

def device_kb(inv_code: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Изменить местоположение", callback_data=f"editloc:{inv_code}")],
            [InlineKeyboardButton(text="Получить QR-код", callback_data=f"getqr:{inv_code}")],
        ]
    )

@router.message(CommandStart())
async def cmd_start(message: Message, command: CommandObject, db_path: str):
    args = (command.args or "").strip()
    if args.startswith("inv_"):
        inv_code = args.removeprefix("inv_")
        row = get_device_by_code(db_path, inv_code)
        if not row:
            await message.answer(f"Устройство {inv_code} не найдено.")
            return
        await message.answer(device_card_text(row), parse_mode="HTML", reply_markup=device_kb(inv_code))
        return
    await message.answer(
        "Бот инвентаризации оборудования.\n"
        "/add — зарегистрировать устройство\n"
        "/list — список всей техники\n"
        "Или отсканируйте QR-код на устройстве."
    )

@router.message(Command("add"))
async def cmd_add(message: Message, state: FSMContext):
    await state.set_state(AddDevice.name)
    await message.answer("Введите название устройства (например, Ноутбук):")

@router.message(AddDevice.name)
async def add_name(message: Message, state: FSMContext):
    await state.update_data(name=message.text.strip())
    await state.set_state(AddDevice.model)
    await message.answer("Введите модель:")

@router.message(AddDevice.model)
async def add_model(message: Message, state: FSMContext):
    await state.update_data(model=message.text.strip())
    await state.set_state(AddDevice.serial)
    await message.answer("Введите серийный номер:")

@router.message(AddDevice.serial)
async def add_serial(message: Message, state: FSMContext, db_path: str):
    serial = (message.text or "").strip()
    if not serial:
        await message.answer(
            "⚠️ <b>Пустой серийный номер</b>\n"
            "Введи серийный номер ещё раз или отправь <code>/cancel</code>.",
            parse_mode="HTML",
        )
        return

    if device_exists_by_serial(db_path, serial):
        await message.answer(
            "⚠️ <b>Такое устройство уже есть в базе</b>\n"
            f"Серийный номер <code>{serial}</code> уже зарегистрирован.\n"
            "Проверь наклейку и введи другой серийный номер (или <code>/cancel</code>).",
            parse_mode="HTML",
        )
        return

    await state.update_data(serial=serial)
    await state.set_state(AddDevice.location)
    await message.answer("Введите местоположение (например, Кабинет 204):")

@router.message(AddDevice.location)
async def add_location(message: Message, state: FSMContext, db_path: str):
    await state.update_data(location=message.text.strip())
    employees = list_employees(db_path)
    buttons = [
        [InlineKeyboardButton(text=f"{e['full_name']} ({e['role']})", callback_data=f"resp:{e['id']}")]
        for e in employees
    ]
    await state.set_state(AddDevice.responsible)
    await message.answer("Выберите ответственного сотрудника:", reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons))

@router.callback_query(AddDevice.responsible, F.data.startswith("resp:"))
async def add_responsible(callback: CallbackQuery, state: FSMContext, db_path: str, bot_username: str):
    resp_id = int(callback.data.split(":")[1])
    data = await state.get_data()
    await state.clear()
    try:
        inv_code = create_device(
            db_path=db_path,
            name=data["name"],
            model=data["model"],
            serial=data["serial"],
            location=data["location"],
            responsible_id=resp_id,
        )
    except sqlite3.IntegrityError:
        await callback.message.answer(
            "⚠️ <b>Такое устройство уже есть в базе</b>\n"
            "Устройство с таким серийным номером уже зарегистрировано. "
            "Начни добавление заново и укажи другой серийный номер.",
            parse_mode="HTML",
        )
        await callback.answer()
        return
    except Exception as exc:
        await callback.message.answer(f"Ошибка сохранения: {exc}")
        await callback.answer()
        return

    link = f"https://t.me/{bot_username}?start=inv_{inv_code}"
    png = make_qr_png(link)
    row = get_device_by_code(db_path, inv_code)

    await callback.message.answer_photo(
        BufferedInputFile(png, filename=f"{inv_code}.png"),
        caption=f"Устройство зарегистрировано: {inv_code}\nСсылка: {link}",
    )
    await callback.message.answer(device_card_text(row), parse_mode="HTML", reply_markup=device_kb(inv_code))
    await callback.answer()

@router.message(Command("list"))
async def cmd_list(message: Message, db_path: str):
    rows = list_devices(db_path)
    if not rows:
        await message.answer("Список техники пока пуст. Используйте /add.")
        return
    lines = [
        f"• <b>{r['inv_code']}</b> — {r['name']} {r['model']} ({r['location']}, {r['responsible_name']})"
        for r in rows
    ]
    await message.answer("\n".join(lines), parse_mode="HTML")

@router.callback_query(F.data.startswith("getqr:"))
async def cb_get_qr(callback: CallbackQuery, bot_username: str):
    inv_code = callback.data.split(":")[1]
    link = f"https://t.me/{bot_username}?start=inv_{inv_code}"
    png = make_qr_png(link)
    await callback.message.answer_photo(
        BufferedInputFile(png, filename=f"{inv_code}.png"),
        caption=f"QR-код для {inv_code}\n{link}",
    )
    await callback.answer()

@router.callback_query(F.data.startswith("editloc:"))
async def cb_edit_loc(callback: CallbackQuery, state: FSMContext):
    inv_code = callback.data.split(":")[1]
    await state.set_state(EditLocation.waiting_text)
    await state.update_data(inv_code=inv_code)
    await callback.message.answer(f"Введите новое местоположение для {inv_code}:")
    await callback.answer()

@router.message(EditLocation.waiting_text)
async def save_new_loc(message: Message, state: FSMContext, db_path: str):
    data = await state.get_data()
    inv_code = data["inv_code"]
    new_loc = message.text.strip()
    await state.clear()
    update_location(db_path, inv_code, new_loc)
    row = get_device_by_code(db_path, inv_code)
    await message.answer(
        "Местоположение обновлено.\n\n" + device_card_text(row),
        parse_mode="HTML",
        reply_markup=device_kb(inv_code),
    )

