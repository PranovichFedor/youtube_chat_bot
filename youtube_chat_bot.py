import time
import random as rnd
import requests

from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

# ================== НАСТРОЙКИ ==================

SCOPES = ["https://www.googleapis.com/auth/youtube.force-ssl"]
CLIENT_SECRET_FILE = "client_secret.json"

CHECK_INTERVAL = 40
WAIT_FOR_STREAM = 30

WEATHER_API_KEY = "181614982e7f109180419f2766108acf"  # Вставь сюда ключ OpenWeather

# ================== СООБЩЕНИЯ ==================

THANKS_MESSAGES = [
    "❤️ Спасибо за лайк и подписку!❤️\nюмани-карта 2204120100371554",
    "🔥 Поддержи стрим лайком!🔥",
    "🔔 Подписывайся, чтобы не пропускать стримы!🔔\nюмани-карта 2204120100371554",
    "💬 Нравится стрим? Поддержи лайком!💬",
]

JOKES = [
    "Гостю почет — хозяину честь.",
    "Милости просим к нашему хлебу и соли.",
    "Гость в дом — радость в дом.",
    "Добро пожаловать, милости просим.",
    "Без гостей дом — что колодец без воды.",
    "Гость на порог — счастье в дом.",
    "Кто с добром приходит — тому рады.",
    "С добрым словом и гость дорог.",
    "Где рады гостям — там и счастье живет.",
    "Хлеб-соль ешь, а правду режь.",
]

# ================== ГОРОДА ==================

CITIES = [
    "Moscow", "Saint Petersburg", "Novosibirsk", "Yekaterinburg",
    "Warsaw", "Krakow", "Gdansk", "Wroclaw", "Poznan",
    "Berlin", "Munich", "Hamburg", "Frankfurt",
    "Paris", "Lyon", "Marseille",
    "Rome", "Milan", "Naples",
    "Madrid", "Barcelona", "Valencia",
    "London", "Manchester", "Birmingham",
    "Amsterdam", "Rotterdam",
    "Stockholm", "Oslo", "Helsinki",
    "Prague", "Vienna", "Budapest",
    "Seoul", "Busan", "Incheon", "Daegu", "Daejeon",
    "Tokyo", "Osaka", "Kyoto", "Yokohama", "Nagoya", "Sapporo", "Fukuoka",
    "New York", "Los Angeles", "Chicago", "Toronto", "Sydney", "Dubai"
]

WEATHER_INTERVAL = 300  # каждые 5 минут

# Список городов для проверки запросов пользователей
VALID_CITIES = set(CITIES + [
    "Kyiv", "Odessa", "Lviv", "Minsk", "Riga", "Tallinn", "Vilnius"
])

# ================== ФУНКЦИИ ==================

def get_youtube_client():
    flow = InstalledAppFlow.from_client_secrets_file(
        CLIENT_SECRET_FILE, SCOPES
    )
    credentials = flow.run_local_server(port=0)
    youtube = build("youtube", "v3", credentials=credentials)
    return youtube

def get_live_chat_id(youtube):
    response = youtube.liveBroadcasts().list(
        part="snippet",
        broadcastStatus="active"
    ).execute()
    if not response["items"]:
        return None
    return response["items"][0]["snippet"]["liveChatId"]

def send_message(youtube, live_chat_id, text):
    try:
        youtube.liveChatMessages().insert(
            part="snippet",
            body={
                "snippet": {
                    "liveChatId": live_chat_id,
                    "type": "textMessageEvent",
                    "textMessageDetails": {"messageText": text}
                }
            }
        ).execute()
    except Exception:
        pass

# ====== ПОГОДА ======
def get_weather(city):
    try:
        city_query = city.strip()
        url = f"https://api.openweathermap.org/data/2.5/weather?q={city_query}&appid={WEATHER_API_KEY}&units=metric&lang=ru"
        response = requests.get(url).json()

        if response.get("cod") != 200:
            return None  # город не найден

        temp = response["main"]["temp"]
        feels = response["main"]["feels_like"]
        desc = response["weather"][0]["description"]
        humidity = response["main"]["humidity"]
        wind_speed = response["wind"]["speed"]

        # эмодзи для погоды
        weather_emoji = "🌤"
        desc_lower = desc.lower()
        if "дождь" in desc_lower: weather_emoji = "🌧"
        elif "снег" in desc_lower: weather_emoji = "❄️"
        elif "облачно" in desc_lower: weather_emoji = "☁️"
        elif "ясно" in desc_lower: weather_emoji = "☀️"
        elif "туман" in desc_lower: weather_emoji = "🌫"

        return (
            f"{weather_emoji} {city_query}\n"
            f"🌡 Темп: {temp}°C (ощущается как {feels}°C)\n"
            f"💨 Ветер: {wind_speed} м/с | 💧 Влажность: {humidity}%\n"
            f"📖 {desc.capitalize()}"
        )

    except Exception:
        return None

# ====== СТРАНА КАНАЛА ======
def get_channel_country(youtube, channel_id):
    try:
        response = youtube.channels().list(
            part="snippet",
            id=channel_id
        ).execute()
        items = response.get("items", [])
        if not items:
            return None
        return items[0]["snippet"].get("country")
    except Exception:
        return None

# ====== ЧТЕНИЕ ЧАТА ======
def listen_chat(youtube, live_chat_id, bot_channel_id):
    next_page_token = None
    processed_ids = set()
    new_user = set()
    thanks_count = 1
    thanks_index = 0
    joke_count = 1
    joke_index = 3
    last_weather_count = 0
    city_index = 0
    channel_country_cache = {}

    # Пропускаем старые сообщения
    initial_response = youtube.liveChatMessages().list(
        liveChatId=live_chat_id,
        part="id",
        maxResults=200
    ).execute()
    for item in initial_response["items"]:
        processed_ids.add(item["id"])

    while True:
        try:
            response = youtube.liveChatMessages().list(
                liveChatId=live_chat_id,
                part="snippet,authorDetails",
                pageToken=next_page_token
            ).execute()
        except Exception:
            continue

        # ====== ШУТКИ ======
        if joke_count == 4:
            send_message(youtube, live_chat_id, JOKES[joke_index])
            joke_count = 0
            joke_index = (joke_index + 1) % len(JOKES)
        joke_count += 1

        # ====== БЛАГОДАРНОСТИ ======
        if thanks_count == 2:
            send_message(youtube, live_chat_id, THANKS_MESSAGES[thanks_index])
            thanks_count = 0
            thanks_index = (thanks_index + 1) % len(THANKS_MESSAGES)
        thanks_count += 1

        # ====== ПЕРИОДИЧЕСКАЯ ПОГОДА ======
        if last_weather_count == 3:
            city = CITIES[city_index]
            weather = get_weather(city)
            if weather:
                send_message(youtube, live_chat_id, weather)
            city_index = (city_index + 1) % len(CITIES)
            last_weather_count = 0
        last_weather_count += 1

        # ====== ОБРАБОТКА НОВЫХ ПОЛЬЗОВАТЕЛЕЙ И ПОГОДЫ ПО ЗАПРОСУ ======
        for item in response["items"]:
            msg_id = item["id"]
            author_id = item["authorDetails"]["channelId"]

            if msg_id in processed_ids or author_id == bot_channel_id:
                continue

            processed_ids.add(msg_id)

            user = item["authorDetails"]["displayName"]
            message = item["snippet"]["displayMessage"].strip()

            # Страна пользователя
            if author_id in channel_country_cache:
                country = channel_country_cache[author_id]
            else:
                country = get_channel_country(youtube, author_id)
                channel_country_cache[author_id] = country

            print(f"{user} [{country if country else '??'}]: {message}")

            # Приветствие
            if user not in new_user:
                greeting = "Привет"
                if country == "KR": greeting = "안녕하세요"
                elif country == "JP": greeting = "こんにちは"
                elif country == "US": greeting = "Hi"
                send_message(youtube, live_chat_id, f"{greeting}, {user}! 👋")
                new_user.add(user)

            # ====== ПОГОДА ПО ЗАПРОСУ (ТОЛЬКО ДЛЯ ИЗВЕСТНЫХ ГОРОДОВ) ======
            city_request = message.strip()
            if city_request:
                weather_info = get_weather(city_request)
                if weather_info:
                    send_message(
                        youtube,
                        live_chat_id,
                        f"🌍 Погода для {city_request}:\n{weather_info}"
                    )

        next_page_token = response.get("nextPageToken")
        time.sleep(CHECK_INTERVAL)

# ================== ТОЧКА ВХОДА ==================

def main():
    youtube = get_youtube_client()
    bot_channel_id = youtube.channels().list(part="id", mine=True).execute()["items"][0]["id"]

    print("🤖 Бот запущен. Ожидание стрима...")

    while True:
        try:
            chat_id = get_live_chat_id(youtube)
            if chat_id:
                print("✅ Стрим обнаружен. Подключаемся к чату...")
                listen_chat(youtube, chat_id, bot_channel_id)
            else:
                print("⏳ Стрим не запущен. Ждем...")
                time.sleep(WAIT_FOR_STREAM)
        except Exception as e:
            print("⚠ Ошибка:", e)
            time.sleep(10)

if __name__ == "__main__":
    main()