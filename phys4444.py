import asyncio
import json
import os
from pathlib import Path

from aiogram import Bot, Dispatcher, F, Router
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()

# Путь к JSON-файлу на жёстком диске (рядом со скриптом)
DATA_FILE = BASE_DIR / "user_data.json"

router = Router()


class ProfileForm(StatesGroup):
    name = State()
    color = State()
    direction = State()
    car = State()
    animal = State()


def load_data() -> dict:
    """Загружает данные из JSON-файла на диске."""
    if not DATA_FILE.exists():
        return {}
    try:
        with DATA_FILE.open("r", encoding="utf-8") as f:
            content = f.read().strip()
            return json.loads(content) if content else {}
    except (json.JSONDecodeError, OSError):
        return {}


def save_data(data: dict) -> None:
    """Атомарно сохраняет словарь в JSON-файл на диске."""
    temp_file = DATA_FILE.with_suffix(".json.tmp")
    with temp_file.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=4)
    # Заменяем файл атомарно, чтобы не повредить данные при сбое или перезапуске
    os.replace(temp_file, DATA_FILE)


def format_profile(profile: dict) -> str:
    return (
        "📋 **Твоя сохранённая анкета:**\n\n"
        f"• **Имя:** {profile.get('name', '—')}\n"
        f"• **Любимый цвет:** {profile.get('color', '—')}\n"
        f"• **Мое направление:** {profile.get('direction', '—')}\n"
        f"• **Любимая машина:** {profile.get('car', '—')}\n"
        f"• **Любимое животное:** {profile.get('animal', '—')}\n"
    )


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext) -> None:
    await state.clear()
    data = load_data()
    user_id = str(message.from_user.id)

    if user_id in data:
        text = (
            "Привет! Я уже нашёл твои данные в JSON на диске:\n\n"
            f"{format_profile(data[user_id])}\n\n"
            "Чтобы заполнить заново — напиши /fill\n"
            "Чтобы посмотреть анкету — напиши /profile"
        )
        await message.answer(text, parse_mode="Markdown")
    else:
        await message.answer("Привет! Как тебя зовут?")
        await state.set_state(ProfileForm.name)


@router.message(Command("fill"))
async def cmd_fill(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("Начнём заново. Как тебя зовут?")
    await state.set_state(ProfileForm.name)


@router.message(Command("profile"))
async def cmd_profile(message: Message) -> None:
    data = load_data()
    user_id = str(message.from_user.id)

    if user_id not in data:
        await message.answer("У тебя ещё нет сохранённых данных. Напиши /fill или /start.")
        return

    await message.answer(format_profile(data[user_id]), parse_mode="Markdown")


@router.message(ProfileForm.name, F.text)
async def process_name(message: Message, state: FSMContext) -> None:
    await state.update_data(name=message.text.strip())
    await message.answer("Отлично! Какой у тебя любимый цвет?")
    await state.set_state(ProfileForm.color)


@router.message(ProfileForm.color, F.text)
async def process_color(message: Message, state: FSMContext) -> None:
    await state.update_data(color=message.text.strip())
    await message.answer("Какая твоя любимая машина?")
    await state.set_state(ProfileForm.car)


@router.message(ProfileForm.car, F.text)
async def process_car(message: Message, state: FSMContext) -> None:
    await state.update_data(car=message.text.strip())
    await message.answer("Какое твоё направление, на котором ты сейчас учишься?")
    await state.set_state(ProfileForm.direction)


@router.message(ProfileForm.direction, F.text)
async def process_direction(message: Message, state: FSMContext) -> None:
    await state.update_data(direction=message.text.strip())
    await message.answer("И последнее: какое твоё любимое животное?")
    await state.set_state(ProfileForm.animal)


@router.message(ProfileForm.animal, F.text)
async def process_animal(message: Message, state: FSMContext) -> None:
    form_data = await state.get_data()
    user_id = str(message.from_user.id)

    profile = {
        "name": form_data.get("name", ""),
        "color": form_data.get("color", ""),
        "direction": form_data.get("direction", ""),
        "car": form_data.get("car", ""),
        "animal": message.text.strip(),
    }

    all_data = load_data()
    all_data[user_id] = profile
    save_data(all_data)

    await state.clear()
    await message.answer(
        f"✅ Готово! Данные сохранены в `{DATA_FILE.name}` на диске.\n\n"
        f"{format_profile(profile)}",
        parse_mode="Markdown",
    )


async def main() -> None:
    if not BOT_TOKEN:
        raise ValueError("Не найден BOT_TOKEN. Добавь BOT_TOKEN=... в файл .env рядом со скриптом.")

    proxy = os.getenv("http_proxy") or (
        "http://proxy.server:3128" if os.getenv("PYTHONANYWHERE_DOMAIN") else None
    )
    session = AiohttpSession(proxy=proxy) if proxy else None
    bot = Bot(token=BOT_TOKEN, session=session)
    dp = Dispatcher()
    dp.include_router(router)

    print(f"Бот запущен. Файл данных: {DATA_FILE}")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())