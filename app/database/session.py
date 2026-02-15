from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from app.config import config

DATABASE_URL = (
    f"postgresql+asyncpg://"
    f"{config.DB_USER}:{config.DB_PASS}"
    f"@{config.DB_HOST}:{config.DB_PORT}/"
    f"{config.DB_NAME}"
)

engine = create_async_engine(DATABASE_URL, echo=True)

async_session = async_sessionmaker(
    engine,
    expire_on_commit=False
)