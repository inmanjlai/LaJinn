from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker

# For SQLite with async support
DATABASE_URL = "sqlite+aiosqlite:///./yugioh.db"

engine = create_async_engine(DATABASE_URL, echo=False)
AsyncSessionLocal = sessionmaker(
    engine, 
    class_=AsyncSession, 
    expire_on_commit=False
)

async def get_db_connection():
    async with AsyncSessionLocal() as session:
        yield session