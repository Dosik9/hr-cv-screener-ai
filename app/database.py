from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import DeclarativeBase
from app.config import settings

# Создаем асинхронный движок
engine = create_async_engine(settings.DATABASE_URL, echo=False)

# Создаем фабрику асинхронных сессий
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False
)

# Базовый класс для моделей
class Base(DeclarativeBase):
    pass

# Фабрика (генератор) сессий для FastAPI эндпоинт
async def get_db():
    async with AsyncSessionLocal() as session:
        yield session