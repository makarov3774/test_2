"""Idempotent demo data seed for StayHub (see docs/DATA_MODEL.md §7).

Run with::

    python -m app.seed
"""

from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from .models import (
    Amenity,
    Booking,
    Favorite,
    Hotel,
    HotelPhoto,
    PromoCode,
    Review,
    RoomType,
    SeasonalPrice,
    User,
)
from .security import hash_password
from .services.pricing_service import build_daily_prices, calculate_pricing, money

AMENITIES: list[tuple[str, str, str]] = [
    ("wifi", "Wi-Fi", "Wifi"),
    ("breakfast", "Завтрак", "Coffee"),
    ("parking", "Парковка", "Car"),
    ("pool", "Бассейн", "Waves"),
    ("spa", "Спа-центр", "Sparkles"),
    ("gym", "Тренажёрный зал", "Dumbbell"),
    ("air_conditioning", "Кондиционер", "Wind"),
    ("restaurant", "Ресторан", "Utensils"),
    ("bar", "Бар", "Wine"),
    ("pet_friendly", "Можно с питомцами", "PawPrint"),
    ("airport_shuttle", "Трансфер из аэропорта", "Plane"),
    ("family_rooms", "Семейные номера", "Users"),
    ("workspace", "Рабочее место", "Laptop"),
    ("laundry", "Прачечная", "WashingMachine"),
]

USERS: list[dict[str, str | None]] = [
    {
        "email": "guest@stayhub.ru",
        "password": "Guest123!",
        "full_name": "Иван Петров",
        "phone": "+7 900 123-45-67",
        "role": "guest",
    },
    {
        "email": "anna@stayhub.ru",
        "password": "Guest123!",
        "full_name": "Анна Смирнова",
        "phone": "+7 900 765-43-21",
        "role": "guest",
    },
    {
        "email": "owner@stayhub.ru",
        "password": "Owner123!",
        "full_name": "Сергей Волков",
        "phone": "+7 900 555-11-22",
        "role": "owner",
    },
    {
        "email": "owner2@stayhub.ru",
        "password": "Owner123!",
        "full_name": "Елена Морозова",
        "phone": "+7 900 555-33-44",
        "role": "owner",
    },
]

UNSPLASH_BASE = "https://images.unsplash.com/"
UNSPLASH_PARAMS = "?auto=format&fit=crop&w=1200&q=80"


def _photo_url(photo_id: str) -> str:
    return f"{UNSPLASH_BASE}{photo_id}{UNSPLASH_PARAMS}"


HOTELS: list[dict[str, object]] = [
    {
        "name": "Гранд Аврора Москва",
        "city": "Москва",
        "address": "ул. Тверская, 12",
        "stars": 5,
        "owner": "owner@stayhub.ru",
        "description": (
            "Пятизвёздочный отель в центре Москвы с панорамным видом на Тверскую улицу, "
            "спа-центром и рестораном авторской кухни."
        ),
        "amenities": [
            "wifi",
            "breakfast",
            "parking",
            "spa",
            "gym",
            "air_conditioning",
            "restaurant",
            "bar",
            "airport_shuttle",
            "workspace",
        ],
        "photos": [
            ("photo-1566073771259-6a8506099945", "фасад"),
            ("photo-1551882547-ff40c63fe5fa", "номер"),
            ("photo-1582719478250-c89cae4dc85b", "интерьер"),
        ],
    },
    {
        "name": "Сити Лофт Хотел",
        "city": "Москва",
        "address": "ул. Лесная, 45",
        "stars": 4,
        "owner": "owner@stayhub.ru",
        "description": (
            "Современный лофт-отель рядом с метро «Белорусская»: просторные номера, "
            "коворкинг и завтраки с собой."
        ),
        "amenities": [
            "wifi",
            "breakfast",
            "parking",
            "air_conditioning",
            "workspace",
            "laundry",
            "restaurant",
            "pet_friendly",
        ],
        "photos": [
            ("photo-1590490360182-c33d57733427", "фасад"),
            ("photo-1571896349842-33c89424de2d", "номер"),
        ],
    },
    {
        "name": "Балтика Палас",
        "city": "Санкт-Петербург",
        "address": "Невский проспект, 88",
        "stars": 5,
        "owner": "owner@stayhub.ru",
        "description": (
            "Классический пятизвёздочный отель на Невском проспекте с видом на канал "
            "и рестораном русской кухни."
        ),
        "amenities": [
            "wifi",
            "breakfast",
            "parking",
            "spa",
            "gym",
            "air_conditioning",
            "restaurant",
            "bar",
            "airport_shuttle",
            "laundry",
        ],
        "photos": [
            ("photo-1564501049412-61c2a3083791", "фасад"),
            ("photo-1520250497591-112f2f40a3f4", "номер"),
            ("photo-1542314831-068cd1dbfeeb", "интерьер"),
        ],
    },
    {
        "name": "Сочи Ривьера Резорт",
        "city": "Сочи",
        "address": "ул. Приморская, 10",
        "stars": 5,
        "owner": "owner@stayhub.ru",
        "description": (
            "Курортный отель первой линии в Сочи: собственный пляж, открытый бассейн, "
            "спа и семейные программы."
        ),
        "amenities": [
            "wifi",
            "breakfast",
            "parking",
            "pool",
            "spa",
            "gym",
            "air_conditioning",
            "restaurant",
            "bar",
            "pet_friendly",
            "airport_shuttle",
            "family_rooms",
        ],
        "photos": [
            ("photo-1578683010236-d716f9a3f461", "фасад"),
            ("photo-1445019980597-93fa8acb246c", "территория"),
            ("photo-1611892440504-42a792e24d32", "номер"),
        ],
    },
    {
        "name": "Казань Кремль Отель",
        "city": "Казань",
        "address": "ул. Баумана, 25",
        "stars": 4,
        "owner": "owner2@stayhub.ru",
        "description": (
            "Уютный отель в историческом центре Казани в пяти минутах от Казанского Кремля, "
            "с рестораном национальной кухни."
        ),
        "amenities": [
            "wifi",
            "breakfast",
            "parking",
            "air_conditioning",
            "restaurant",
            "bar",
            "family_rooms",
            "workspace",
        ],
        "photos": [
            ("photo-1584132967334-10e028bd69f7", "фасад"),
            ("photo-1560448204-e02f11c3d0e2", "номер"),
        ],
    },
    {
        "name": "Невский Буттик",
        "city": "Санкт-Петербург",
        "address": "ул. Рубинштейна, 7",
        "stars": 3,
        "owner": "owner2@stayhub.ru",
        "description": (
            "Небольшой бутик-отель на тихой улице Рубинштейна с авторским дизайном номеров "
            "и домашними завтраками."
        ),
        "amenities": ["wifi", "breakfast", "air_conditioning", "laundry", "pet_friendly"],
        "photos": [
            ("photo-1595576508898-0ad5c879a061", "фасад"),
            ("photo-1631049307264-da0ec9d70304", "номер"),
        ],
    },
]

# (hotel name, room name, capacity, beds, size_m2, price, total_units, amenities, description)
ROOM_TYPES: list[tuple[str, str, int, str, str, str, int, list[str], str]] = [
    (
        "Гранд Аврора Москва",
        "Стандарт",
        2,
        "1 двуспальная кровать",
        "24.0",
        "12500.00",
        8,
        ["wifi", "air_conditioning"],
        "Уютный номер с двуспальной кроватью и видом во двор.",
    ),
    (
        "Гранд Аврора Москва",
        "Делюкс",
        2,
        "1 кровать king-size",
        "32.0",
        "16800.00",
        5,
        ["wifi", "air_conditioning", "workspace"],
        "Просторный номер с рабочей зоной и панорамным окном.",
    ),
    (
        "Гранд Аврора Москва",
        "Люкс",
        3,
        "1 кровать king-size и диван",
        "48.0",
        "24000.00",
        3,
        ["wifi", "air_conditioning", "workspace", "laundry"],
        "Люкс с гостиной зоной и дополнительным спальным местом.",
    ),
    (
        "Гранд Аврора Москва",
        "Президентский люкс",
        4,
        "2 кровати king-size",
        "85.0",
        "45000.00",
        1,
        ["wifi", "air_conditioning", "workspace", "family_rooms"],
        "Двухкомнатный люкс с панорамным видом на центр Москвы.",
    ),
    (
        "Сити Лофт Хотел",
        "Стандарт",
        2,
        "1 двуспальная кровать",
        "20.0",
        "6200.00",
        12,
        ["wifi", "air_conditioning"],
        "Компактный номер в современном лофт-стиле.",
    ),
    (
        "Сити Лофт Хотел",
        "Лофт",
        2,
        "1 кровать king-size",
        "30.0",
        "8900.00",
        6,
        ["wifi", "air_conditioning", "workspace"],
        "Просторный лофт с высокими потолками и рабочей зоной.",
    ),
    (
        "Сити Лофт Хотел",
        "Студия",
        3,
        "1 двуспальная кровать и диван",
        "38.0",
        "11500.00",
        4,
        ["wifi", "air_conditioning", "workspace", "laundry"],
        "Студия с мини-кухней и зоной отдыха.",
    ),
    (
        "Балтика Палас",
        "Классик",
        2,
        "1 двуспальная кровать",
        "22.0",
        "7800.00",
        10,
        ["wifi", "air_conditioning"],
        "Классический номер с видом во внутренний двор.",
    ),
    (
        "Балтика Палас",
        "Панорамный",
        2,
        "1 кровать king-size",
        "30.0",
        "11900.00",
        6,
        ["wifi", "air_conditioning", "workspace"],
        "Номер с панорамными окнами на Невский проспект.",
    ),
    (
        "Балтика Палас",
        "Делюкс Нева",
        3,
        "1 кровать king-size и диван",
        "42.0",
        "16500.00",
        4,
        ["wifi", "air_conditioning", "workspace", "laundry"],
        "Просторный делюкс с видом на канал.",
    ),
    (
        "Балтика Палас",
        "Империал",
        4,
        "2 кровати king-size",
        "70.0",
        "22000.00",
        2,
        ["wifi", "air_conditioning", "workspace", "family_rooms"],
        "Императорский люкс с отдельной гостиной.",
    ),
    (
        "Сочи Ривьера Резорт",
        "Стандарт",
        2,
        "1 двуспальная кровать",
        "26.0",
        "9500.00",
        14,
        ["wifi", "air_conditioning"],
        "Номер с балконом и видом на сад.",
    ),
    (
        "Сочи Ривьера Резорт",
        "Семейный",
        4,
        "1 двуспальная и 2 односпальные кровати",
        "45.0",
        "14500.00",
        8,
        ["wifi", "air_conditioning", "family_rooms"],
        "Семейный номер с двумя спальными зонами.",
    ),
    (
        "Сочи Ривьера Резорт",
        "Бунгало с видом на море",
        3,
        "1 кровать king-size и диван",
        "55.0",
        "21000.00",
        4,
        ["wifi", "air_conditioning", "workspace"],
        "Отдельное бунгало в нескольких шагах от моря.",
    ),
    (
        "Сочи Ривьера Резорт",
        "Президентская вилла",
        6,
        "3 спальни, 3 кровати king-size",
        "120.0",
        "28000.00",
        1,
        ["wifi", "air_conditioning", "family_rooms", "laundry"],
        "Двухэтажная вилла с террасой и собственным выходом к пляжу.",
    ),
    (
        "Казань Кремль Отель",
        "Стандарт",
        2,
        "1 двуспальная кровать",
        "21.0",
        "5400.00",
        10,
        ["wifi", "air_conditioning"],
        "Уютный номер в историческом центре Казани.",
    ),
    (
        "Казань Кремль Отель",
        "Комфорт",
        2,
        "1 кровать king-size",
        "28.0",
        "7400.00",
        6,
        ["wifi", "air_conditioning", "workspace"],
        "Номер повышенной комфортности с рабочей зоной.",
    ),
    (
        "Казань Кремль Отель",
        "Семейный",
        4,
        "1 двуспальная и 2 односпальные кровати",
        "40.0",
        "9800.00",
        3,
        ["wifi", "air_conditioning", "family_rooms"],
        "Семейный номер с местами для четырёх гостей.",
    ),
    (
        "Невский Буттик",
        "Стандарт",
        2,
        "1 двуспальная кровать",
        "18.0",
        "4300.00",
        8,
        ["wifi", "air_conditioning"],
        "Небольшой уютный номер с авторским декором.",
    ),
    (
        "Невский Буттик",
        "Улучшенный",
        2,
        "1 кровать queen-size",
        "24.0",
        "5900.00",
        5,
        ["wifi", "air_conditioning"],
        "Улучшенный номер с более просторной спальней.",
    ),
    (
        "Невский Буттик",
        "Мансарда",
        3,
        "1 двуспальная кровать и диван",
        "32.0",
        "7900.00",
        2,
        ["wifi", "air_conditioning"],
        "Романтичный номер на верхнем этаже с окнами в крыше.",
    ),
]

# (code, guest email, hotel name, room name, check_in offset, check_out offset, status, review rating)
BOOKINGS: list[tuple[str, str, str, str, int, int, str, int | None]] = [
    ("SH-SEED-B001", "guest@stayhub.ru", "Гранд Аврора Москва", "Стандарт", -40, -37, "confirmed", 10),
    ("SH-SEED-B002", "anna@stayhub.ru", "Гранд Аврора Москва", "Люкс", -25, -22, "confirmed", 9),
    ("SH-SEED-B003", "guest@stayhub.ru", "Гранд Аврора Москва", "Делюкс", -15, -12, "confirmed", 9),
    ("SH-SEED-B004", "anna@stayhub.ru", "Сити Лофт Хотел", "Стандарт", -30, -27, "confirmed", 9),
    ("SH-SEED-B005", "guest@stayhub.ru", "Сити Лофт Хотел", "Лофт", -20, -18, "confirmed", 9),
    ("SH-SEED-B006", "anna@stayhub.ru", "Сити Лофт Хотел", "Студия", -10, -8, "confirmed", 8),
    ("SH-SEED-B007", "guest@stayhub.ru", "Сити Лофт Хотел", "Стандарт", -5, -3, "confirmed", None),
    ("SH-SEED-B008", "guest@stayhub.ru", "Балтика Палас", "Классик", -45, -42, "confirmed", 10),
    ("SH-SEED-B009", "anna@stayhub.ru", "Балтика Палас", "Панорамный", -28, -25, "confirmed", 9),
    ("SH-SEED-B010", "guest@stayhub.ru", "Балтика Палас", "Делюкс Нева", -18, -15, "confirmed", 9),
    ("SH-SEED-B011", "anna@stayhub.ru", "Балтика Палас", "Классик", -9, -6, "confirmed", 8),
    ("SH-SEED-B012", "guest@stayhub.ru", "Балтика Палас", "Панорамный", -4, -2, "confirmed", None),
    ("SH-SEED-B013", "guest@stayhub.ru", "Сочи Ривьера Резорт", "Стандарт", -35, -32, "confirmed", 10),
    ("SH-SEED-B014", "anna@stayhub.ru", "Сочи Ривьера Резорт", "Семейный", -22, -18, "confirmed", 10),
    ("SH-SEED-B015", "guest@stayhub.ru", "Сочи Ривьера Резорт", "Бунгало с видом на море", -14, -11, "confirmed", 9),
    ("SH-SEED-B016", "anna@stayhub.ru", "Сочи Ривьера Резорт", "Стандарт", -7, -4, "confirmed", 9),
    ("SH-SEED-B017", "guest@stayhub.ru", "Сочи Ривьера Резорт", "Стандарт", 10, 14, "confirmed", None),
    ("SH-SEED-B018", "guest@stayhub.ru", "Казань Кремль Отель", "Стандарт", -38, -35, "confirmed", 9),
    ("SH-SEED-B019", "anna@stayhub.ru", "Казань Кремль Отель", "Комфорт", -16, -13, "confirmed", 8),
    ("SH-SEED-B020", "guest@stayhub.ru", "Казань Кремль Отель", "Семейный", -8, -5, "confirmed", 8),
    ("SH-SEED-B021", "anna@stayhub.ru", "Казань Кремль Отель", "Стандарт", 7, 10, "confirmed", None),
    ("SH-SEED-B022", "guest@stayhub.ru", "Невский Буттик", "Стандарт", -26, -23, "confirmed", 8),
    ("SH-SEED-B023", "anna@stayhub.ru", "Невский Буттик", "Улучшенный", -12, -10, "confirmed", 8),
    ("SH-SEED-B024", "guest@stayhub.ru", "Невский Буттик", "Мансарда", 14, 16, "confirmed", None),
    ("SH-SEED-B025", "anna@stayhub.ru", "Гранд Аврора Москва", "Стандарт", -6, -4, "cancelled", None),
    ("SH-SEED-B026", "guest@stayhub.ru", "Сити Лофт Хотел", "Лофт", 5, 8, "cancelled", None),
    ("SH-SEED-B027", "guest@stayhub.ru", "Гранд Аврора Москва", "Стандарт", 5, 8, "confirmed", None),
    ("SH-SEED-B028", "anna@stayhub.ru", "Гранд Аврора Москва", "Люкс", 0, 0, "confirmed", None),
]

# (hotel name, room name, start_date, end_date, price_per_night, label)
SEASONAL_PRICES: list[tuple[str, str, str, str, str, str]] = [
    ("Гранд Аврора Москва", "Люкс", "2027-12-25", "2028-01-10", "29000.00", "Новогодние праздники"),
    ("Гранд Аврора Москва", "Стандарт", "2027-12-25", "2028-01-10", "15000.00", "Новогодние праздники"),
    ("Сочи Ривьера Резорт", "Стандарт", "2027-05-01", "2027-05-10", "11200.00", "Майские праздники"),
    ("Сочи Ривьера Резорт", "Семейный", "2027-07-01", "2027-08-31", "17500.00", "Высокий летний сезон"),
    ("Казань Кремль Отель", "Стандарт", "2027-07-01", "2027-08-31", "4800.00", "Летняя скидка"),
]

# (code, hotel name, discount_type, discount_value, valid_from, valid_until, max_uses)
PROMO_CODES: list[tuple[str, str, str, str, str, str, int | None]] = [
    ("NEWYEAR10", "Гранд Аврора Москва", "percent", "10.00", "2026-01-01", "2028-12-31", None),
    ("FIX1000", "Сочи Ривьера Резорт", "fixed", "1000.00", "2026-01-01", "2028-12-31", None),
    ("SUMMER5", "Казань Кремль Отель", "percent", "5.00", "2026-01-01", "2027-09-30", 2),
]

REVIEW_COMMENTS: dict[str, str] = {
    "SH-SEED-B001": "Великолепный отель в центре Москвы: безупречный сервис и шикарный вид из номера.",
    "SH-SEED-B002": "Просторный люкс и очень внимательный персонал. Завтраки разнообразные и вкусные.",
    "SH-SEED-B003": "Отличный отель, удобное расположение и внимательный персонал.",
    "SH-SEED-B004": "Стильный лофт рядом с метро, тихо и комфортно. Обязательно вернёмся.",
    "SH-SEED-B005": "Понравился номер с высокими потолками и рабочей зоной. Всё чисто и современно.",
    "SH-SEED-B006": "Удобная студия для поездки втроём, рядом кафе и магазины.",
    "SH-SEED-B008": "Классический отель на Невском: атмосферно, чисто, завтраки на высшем уровне.",
    "SH-SEED-B009": "Панорамный номер оправдал все ожидания, вид на проспект потрясающий.",
    "SH-SEED-B010": "Просторный номер, вежливый персонал, удобно добираться до достопримечательностей.",
    "SH-SEED-B011": "Оправдал ожидания: тихо, комфортно, рядом центр.",
    "SH-SEED-B013": "Чистый номер, вкусные завтраки, обязательно вернёмся!",
    "SH-SEED-B014": "Отличный семейный номер, детям понравился бассейн и пляж рядом.",
    "SH-SEED-B015": "Бунгало у моря — идеально для отдыха, закаты просто волшебные.",
    "SH-SEED-B016": "Курортный отель с хорошей территорией и приветливым персоналом.",
    "SH-SEED-B018": "Уютный отель в центре Казани, Кремль в шаговой доступности.",
    "SH-SEED-B019": "Комфортный номер и вкусный завтрак с национальными блюдами.",
    "SH-SEED-B020": "Большой семейный номер, всё необходимое для поездки с детьми.",
    "SH-SEED-B022": "Приятный бутик-отель с домашней атмосферой и отличным расположением.",
    "SH-SEED-B023": "Улучшенный номер очень удобный, тихая улица и вкусные завтраки.",
}

FAVORITES: list[tuple[str, str, int]] = [
    ("guest@stayhub.ru", "Гранд Аврора Москва", -4),
    ("anna@stayhub.ru", "Балтика Палас", -3),
    ("guest@stayhub.ru", "Сочи Ривьера Резорт", -2),
    ("anna@stayhub.ru", "Казань Кремль Отель", -1),
]


def _utc_datetime(day: date, hour: int = 12) -> datetime:
    return datetime.combine(day, time(hour, 0), tzinfo=UTC)


async def seed_data(session: AsyncSession, today: date | None = None) -> bool:
    """Populate demo data inside an existing session (does not commit).

    Returns True if data was created, False if the seed was skipped because the
    demo guest user already exists.
    """
    base_day = today or datetime.now(UTC).date()

    existing_guest = await session.execute(
        select(User).where(User.email == "guest@stayhub.ru")
    )
    if existing_guest.scalar_one_or_none() is not None:
        return False

    # Users
    users_by_email: dict[str, User] = {}
    for user_spec in USERS:
        assert user_spec["password"] is not None
        user = User(
            email=str(user_spec["email"]),
            password_hash=hash_password(str(user_spec["password"])),
            full_name=str(user_spec["full_name"]),
            phone=user_spec["phone"],
            role=str(user_spec["role"]),
        )
        session.add(user)
        users_by_email[user.email] = user
    await session.flush()

    # Amenities (upsert by code)
    existing_amenities_result = await session.execute(select(Amenity))
    amenities_by_code: dict[str, Amenity] = {
        amenity.code: amenity for amenity in existing_amenities_result.scalars().all()
    }
    for code, name, icon in AMENITIES:
        amenity = amenities_by_code.get(code)
        if amenity is None:
            amenity = Amenity(code=code, name=name, icon=icon)
            session.add(amenity)
            amenities_by_code[code] = amenity
        else:
            amenity.name = name
            amenity.icon = icon
    await session.flush()

    # Hotels (upsert by owner_id, name, city); canonical scalar fields updated
    hotels_by_name: dict[str, Hotel] = {}
    for hotel_spec in HOTELS:
        owner_email = str(hotel_spec["owner"])
        owner = users_by_email[owner_email]
        hotel_name = str(hotel_spec["name"])
        city = str(hotel_spec["city"])
        existing_result = await session.execute(
            select(Hotel).where(
                Hotel.owner_id == owner.id,
                Hotel.name == hotel_name,
                Hotel.city == city,
            )
        )
        hotel = existing_result.scalar_one_or_none()
        hotel_amenities = [
            amenities_by_code[str(amenity_code)]
            for amenity_code in hotel_spec["amenities"]  # type: ignore[union-attr]
        ]
        if hotel is None:
            hotel = Hotel(
                owner_id=owner.id,
                name=hotel_name,
                city=city,
                country="Россия",
                address=str(hotel_spec["address"]),
                stars=int(hotel_spec["stars"]),
                description=str(hotel_spec["description"]),
                amenities=hotel_amenities,
            )
            session.add(hotel)
        else:
            hotel.country = "Россия"
            hotel.address = str(hotel_spec["address"])
            hotel.stars = int(hotel_spec["stars"])
            hotel.description = str(hotel_spec["description"])
            for amenity in hotel_amenities:
                if amenity not in hotel.amenities:
                    hotel.amenities.append(amenity)
        await session.flush()
        hotels_by_name[hotel_name] = hotel
    await session.flush()

    # Hotel photos (keyed by hotel_id, position)
    existing_photos_result = await session.execute(select(HotelPhoto))
    photos_by_key: dict[tuple[int, int], HotelPhoto] = {
        (photo.hotel_id, photo.position): photo
        for photo in existing_photos_result.scalars().all()
    }
    for hotel_spec in HOTELS:
        hotel = hotels_by_name[str(hotel_spec["name"])]
        for position, (photo_id, caption) in enumerate(hotel_spec["photos"]):  # type: ignore[union-attr]
            key = (hotel.id, position)
            if key not in photos_by_key:
                photo = HotelPhoto(
                    hotel_id=hotel.id,
                    url=_photo_url(str(photo_id)),
                    alt=f"{hotel.name} — {caption}",
                    position=position,
                )
                session.add(photo)
                photos_by_key[key] = photo
    await session.flush()

    # Room types (keyed by hotel_id, name among active)
    existing_rooms_result = await session.execute(
        select(RoomType).where(RoomType.deleted_at.is_(None))
    )
    rooms_by_key: dict[tuple[int, str], RoomType] = {
        (room.hotel_id, room.name): room for room in existing_rooms_result.scalars().all()
    }
    for (
        hotel_name,
        room_name,
        capacity,
        beds,
        size_m2,
        price,
        total_units,
        amenity_codes,
        description,
    ) in ROOM_TYPES:
        hotel = hotels_by_name[hotel_name]
        key = (hotel.id, room_name)
        if key in rooms_by_key:
            continue
        room = RoomType(
            hotel_id=hotel.id,
            name=room_name,
            description=description,
            capacity=capacity,
            beds=beds,
            size_m2=Decimal(size_m2),
            price_per_night=Decimal(price),
            total_units=total_units,
            amenities=[amenities_by_code[code] for code in amenity_codes],
        )
        session.add(room)
        rooms_by_key[key] = room
    await session.flush()

    # Seasonal prices (keyed by room_type_id, start_date, end_date)
    existing_seasonals_result = await session.execute(select(SeasonalPrice))
    seasonals_by_key: dict[tuple[int, date, date], SeasonalPrice] = {
        (seasonal.room_type_id, seasonal.start_date, seasonal.end_date): seasonal
        for seasonal in existing_seasonals_result.scalars().all()
    }
    seasonals_by_room: dict[int, list[SeasonalPrice]] = {}
    for (
        hotel_name,
        room_name,
        start_raw,
        end_raw,
        price,
        label,
    ) in SEASONAL_PRICES:
        hotel = hotels_by_name[hotel_name]
        room = rooms_by_key[(hotel.id, room_name)]
        start_date = date.fromisoformat(start_raw)
        end_date = date.fromisoformat(end_raw)
        key = (room.id, start_date, end_date)
        seasonal = seasonals_by_key.get(key)
        if seasonal is None:
            seasonal = SeasonalPrice(
                room_type_id=room.id,
                start_date=start_date,
                end_date=end_date,
                price_per_night=Decimal(price),
                label=label,
            )
            session.add(seasonal)
            seasonals_by_key[key] = seasonal
        seasonals_by_room.setdefault(room.id, []).append(seasonal)
    await session.flush()

    # Promo codes (keyed globally by code)
    existing_promos_result = await session.execute(select(PromoCode))
    promos_by_code: dict[str, PromoCode] = {
        promo.code: promo for promo in existing_promos_result.scalars().all()
    }
    for (
        code,
        hotel_name,
        discount_type,
        discount_value,
        valid_from_raw,
        valid_until_raw,
        max_uses,
    ) in PROMO_CODES:
        if code in promos_by_code:
            continue
        hotel = hotels_by_name[hotel_name]
        promo = PromoCode(
            hotel_id=hotel.id,
            code=code,
            discount_type=discount_type,
            discount_value=Decimal(discount_value),
            valid_from=date.fromisoformat(valid_from_raw),
            valid_until=date.fromisoformat(valid_until_raw),
            max_uses=max_uses,
            used_count=0,
            is_active=True,
        )
        session.add(promo)
        promos_by_code[code] = promo
    await session.flush()

    # Bookings (keyed by code; existing bookings are kept untouched)
    existing_bookings_result = await session.execute(select(Booking))
    bookings_by_code: dict[str, Booking] = {
        booking.code: booking for booking in existing_bookings_result.scalars().all()
    }
    for index, (
        code,
        guest_email,
        hotel_name,
        room_name,
        in_offset,
        out_offset,
        status,
        _review_rating,
    ) in enumerate(BOOKINGS, start=1):
        if code in bookings_by_code:
            continue
        hotel = hotels_by_name[hotel_name]
        room = rooms_by_key[(hotel.id, room_name)]
        user = users_by_email[guest_email]
        if code == "SH-SEED-B028":
            check_in = date(2027, 12, 27)
            check_out = date(2027, 12, 30)
        else:
            check_in = base_day + timedelta(days=in_offset)
            check_out = base_day + timedelta(days=out_offset)
        nights = (check_out - check_in).days
        created_at = _utc_datetime(
            base_day - timedelta(days=60) + timedelta(days=index), hour=10
        )
        promo_code: str | None = None
        promo_code_id: int | None = None
        if code == "SH-SEED-B028":
            promo = promos_by_code["NEWYEAR10"]
            pricing = calculate_pricing(
                room,
                check_in,
                check_out,
                1,
                seasonals_by_room.get(room.id, []),
                promo,
            )
            base_subtotal = money(pricing["base_subtotal"])
            subtotal = money(pricing["subtotal"])
            discount_amount = money(pricing["discount_amount"])
            total_price = money(pricing["total_price"])
            price_per_night = money(subtotal / Decimal(nights))
            daily_prices = pricing["daily_prices"]
            promo_code = promo.code
            promo_code_id = promo.id
            if not (promo.valid_from <= created_at.date() <= promo.valid_until):
                created_at = _utc_datetime(date(2027, 12, 20), hour=10)
        else:
            price_per_night = Decimal(room.price_per_night).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            total_price = money(price_per_night * nights)
            base_subtotal = total_price
            subtotal = total_price
            discount_amount = Decimal("0.00")
            daily_prices = build_daily_prices(room, check_in, check_out, [])
        cancelled_at = created_at + timedelta(days=1) if status == "cancelled" else None
        booking = Booking(
            code=code,
            user_id=user.id,
            hotel_id=hotel.id,
            room_type_id=room.id,
            check_in=check_in,
            check_out=check_out,
            nights=nights,
            guests=room.capacity,
            rooms_count=1,
            price_per_night=price_per_night,
            base_subtotal=base_subtotal,
            subtotal=subtotal,
            discount_amount=discount_amount,
            total_price=total_price,
            promo_code_id=promo_code_id,
            promo_code=promo_code,
            daily_prices=daily_prices,
            status=status,
            created_at=created_at,
            updated_at=created_at,
            cancelled_at=cancelled_at,
        )
        session.add(booking)
        bookings_by_code[code] = booking
    await session.flush()

    # Reconcile promo usage with confirmed seed bookings.
    for promo in promos_by_code.values():
        promo.used_count = sum(
            1
            for booking in bookings_by_code.values()
            if booking.status == "confirmed" and booking.promo_code_id == promo.id
        )
    await session.flush()

    # Reviews (keyed by booking_id)
    existing_reviews_result = await session.execute(select(Review.booking_id))
    reviewed_booking_ids = set(existing_reviews_result.scalars().all())
    for code, _guest_email, _hotel_name, _room_name, _in_off, _out_off, _status, rating in BOOKINGS:
        if rating is None:
            continue
        booking = bookings_by_code[code]
        if booking.id in reviewed_booking_ids:
            continue
        review_created_at = _utc_datetime(booking.check_out + timedelta(days=1), hour=12)
        review = Review(
            booking_id=booking.id,
            user_id=booking.user_id,
            hotel_id=booking.hotel_id,
            rating=rating,
            comment=REVIEW_COMMENTS.get(
                code, "Отличный отель, удобное расположение и внимательный персонал."
            ),
            created_at=review_created_at,
            updated_at=review_created_at,
        )
        session.add(review)
        reviewed_booking_ids.add(booking.id)
    await session.flush()

    # Favorites (keyed by user_id, hotel_id)
    existing_favorites_result = await session.execute(select(Favorite))
    favorites_by_key: set[tuple[int, int]] = {
        (favorite.user_id, favorite.hotel_id)
        for favorite in existing_favorites_result.scalars().all()
    }
    for user_email, hotel_name, day_offset in FAVORITES:
        user = users_by_email[user_email]
        hotel = hotels_by_name[hotel_name]
        key = (user.id, hotel.id)
        if key in favorites_by_key:
            continue
        favorite = Favorite(
            user_id=user.id,
            hotel_id=hotel.id,
            created_at=_utc_datetime(base_day + timedelta(days=day_offset), hour=12),
        )
        session.add(favorite)
        favorites_by_key.add(key)
    await session.flush()

    # Recalculate hotel rating/reviews_count from reviews
    stats_result = await session.execute(
        select(
            Review.hotel_id,
            func.count(Review.id),
            func.avg(Review.rating),
        ).group_by(Review.hotel_id)
    )
    stats: dict[int, tuple[int, Decimal]] = {}
    for hotel_id, count, avg_rating in stats_result.all():
        rating_value = Decimal(str(avg_rating)).quantize(
            Decimal("0.1"), rounding=ROUND_HALF_UP
        )
        stats[int(hotel_id)] = (int(count), rating_value)

    for hotel in hotels_by_name.values():
        count, rating_value = stats.get(hotel.id, (0, Decimal("0.0")))
        hotel.reviews_count = count
        hotel.rating = rating_value

    await session.flush()
    return True


async def run_seed(
    target_engine: AsyncEngine | None = None,
    today: date | None = None,
) -> bool:
    """Run seed in a single transaction using the provided or default engine."""
    if target_engine is None:
        from .db import engine as default_engine

        target_engine = default_engine

    session_factory = async_sessionmaker(
        bind=target_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )
    async with session_factory() as session:
        try:
            created = await seed_data(session, today=today)
            await session.commit()
            return created
        except Exception:
            await session.rollback()
            raise


async def _main() -> None:
    from .db import engine

    try:
        await run_seed(engine)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(_main())
