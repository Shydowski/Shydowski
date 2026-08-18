import asyncio
import re
from aiogram import Bot, Dispatcher, types
from aiogram.filters import ChatMemberUpdatedFilter
from aiogram.types import ChatMemberUpdated
from openai import OpenAI

# ==================== НАСТРОЙКИ КЛЮЧЕЙ ====================
TELEGRAM_TOKEN = "8835962122:AAERTkzHSOU_MmkV2L-YXi_Wngf0gU93tns"
ONLYSQ_API_KEY = "sq-y0oRoQWskHhRbdDtPEAAGiaRl3KAXfwF"
# ==========================================================

# Официальная инициализация клиента OpenAI-совместимого API по документации OnlySQ
ai_client = OpenAI(
    api_key=ONLYSQ_API_KEY,
    base_url="https://api.onlysq.me/ai/openai",
)
# Идентификатор модели в системе OnlySQ
MODEL_NAME = "deepseek-v4-flash"

bot = Bot(token=TELEGRAM_TOKEN)
dp = Dispatcher()

# Регулярное выражение для поиска пустых ботов формата "Имя Фамилия" при входе
NAME_SURNAME_PATTERN = re.compile(r'^[А-ЯЁA-Z][а-яёa-z]+ [А-ЯЁA-Z][а-яёa-z]+$')


# 1. АВТО-БАН ПОДОЗРИТЕЛЬНЫХ ИМЕН ПРИ ВХОДЕ В ЧАТ
@dp.chat_member(ChatMemberUpdatedFilter(member_status_changed=True))
async def check_new_member(event: ChatMemberUpdated):
    if event.new_chat_member.status == "member" and event.old_chat_member.status in ["left", "kicked", None]:
        user = event.new_chat_member.user
        full_name = user.full_name.strip()
        
        # Если имя подходит под формат "Имя Фамилия" И нет юзернейма @username — баним нарушителя
        if bool(NAME_SURNAME_PATTERN.match(full_name)) and user.username is None:
            try:
                await bot.ban_chat_member(chat_id=event.chat.id, user_id=user.id)
                await bot.unban_chat_member(chat_id=event.chat.id, user_id=user.id)
                print(f"[ФИЛЬТР ИМЕН] Выкинули подозрительного бота: {full_name} (ID: {user.id})")
            except Exception as e:
                print(f"Ошибка бана по имени: {e}")


# 2. ПРОВЕРКА ТЕКСТА СООБЩЕНИЙ ЧЕРЕЗ DEEPSEEK-V4-FLASH
@dp.message()
async def check_message_with_ai(message: types.Message):
    if not message.from_user or not message.text:
        return
        
    # Игнорируем создателя чата и администраторов
    chat_member = await message.chat.get_member(user_id=message.from_user.id)
    if chat_member.status in ["administrator", "creator"]:
        return

    # Системная инструкция для нейросети
    system_prompt = (
        "Ты — жесткий модератор Telegram-чата. Твоя цель — моментально находить спам, рекламу и предложения о работе. "
        "Особенно внимательно ищи сообщения про: подработку, заработок, вакансии, удаленку, легкий доход, инвестиции, "
        "крипту, трейдинг, схемы, а также предложения написать в ЛС/личку ради выгоды. "
        "Анализируй текст. Если это спам/реклама/подработка — ответь строго одним словом: СПАМ. "
        "Если это обычное человеческое сообщение — ответь строго одним словом: ОК. "
        "Никаких других слов, знаков препинания или пояснений в твоем ответе быть не должно!"
    )

    try:
        # Отправка запроса к API OnlySQ с использованием SDK
        response = ai_client.chat.completions.create(
            model=MODEL_NAME,  
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": message.text}
            ],
            temperature=0.0
        )
        
        ai_decision = response.choices[0].message.content.strip().upper()
        
        if "СПАМ" in ai_decision:
            await message.delete()
            await bot.ban_chat_member(chat_id=message.chat.id, user_id=message.from_user.id)
            print(f"[DeepSeek БАН] Забанен: {message.from_user.full_name}. Текст: {message.text[:40]}...")
            
    except Exception as e:
        print(f"Ошибка при работе с OnlySQ API: {e}")


async def main():
    print("Бот-модератор успешно запущен и защищает чат через DeepSeek V4 (OnlySQ)...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
