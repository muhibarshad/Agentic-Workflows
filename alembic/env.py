import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool
from sqlalchemy.ext.asyncio import async_engine_from_config

# =====================================================
# Import Base + ALL models so Alembic can "see" them
# =====================================================
# Agar yahan import nahi kiya to Base.metadata khaali rahega
# aur alembic ko pata hi nahi chalega ke konse tables banane hain.
# CRITICAL: Models MUST be imported here so they register with Base.metadata
#           YEH NA KARNE PAR ALEMBIC SAB TABLES DROP KARNE KI KOSHISH KAREGA!
from app.database import Base
from app.config import settings
import app.models  # noqa: F401  (registers every model on Base.metadata)
from app.models import Chat, Chunk, Page, User, Website, IngestionStatus, Workspace, BusinessProfile  # noqa: F401

# =====================================================
# ⚠️  LINTER PROTECTION — DO NOT REMOVE!
# =====================================================
# Yeh niche wali line LINTER ko samjhati hai ke upar ke models
# "unused" nahi hain — inka side effect (Base.metadata registration)
# ke liye inhe import kiya gaya hai.
# Is line ko hatane se ruff/black models ko remove kar dega!
assert all([Chat, Chunk, Page, User, Website, IngestionStatus, Workspace, BusinessProfile])

# Alembic Config object — yeh alembic.ini ki values ko access deta hai
config = context.config

# =====================================================
# Override sqlalchemy.url from .env (settings.DATABASE_URL)
# =====================================================
# Yeh zaroori hai taake alembic hamesha .env wali URL use kare,
# na ke alembic.ini mein hardcoded purani URL.
config.set_main_option("sqlalchemy.url", settings.database_url)

# Logging setup (alembic.ini mein [loggers] section se aata hai)
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# =====================================================
# Target Metadata
# =====================================================
# Yeh wo "blueprint" hai jise alembic current DB state se compare karega
# taake pata chale kya migrate karna hai (autogenerate ke liye zaroori)
target_metadata = Base.metadata


# =====================================================
# OFFLINE MIGRATIONS
# =====================================================
def run_migrations_offline() -> None:
    """
    DB se connect kiye bagair sirf SQL script generate karta hai.
    (Kam use hota hai, mostly production DBA workflows mein)
    """
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


# =====================================================
# ONLINE MIGRATIONS (async)
# =====================================================
def do_run_migrations(connection) -> None:
    """
    Sync function jo async connection ke andar chalti hai —
    alembic ka core migration engine sync hi hai, isliye
    isay async connection ke through 'run_sync' karna parta hai.
    """
    context.configure(connection=connection, target_metadata=target_metadata)

    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    """
    alembic.ini se config lekar async engine banata hai,
    phir connection khol kar migrations run karta hai.
    """
    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


def run_migrations_online() -> None:
    """
    Entry point — asyncio event loop start karke async migration chalata hai.
    """
    asyncio.run(run_async_migrations())


# =====================================================
# Decide: offline ya online?
# =====================================================
if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
