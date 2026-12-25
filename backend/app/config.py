import os

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./twiggy.db")
# Postgres URLs from Neon/Supabase often start with postgres:// or postgresql://
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql+psycopg://", 1)
elif DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+psycopg://", 1)

CONFIRM_TTL_SECONDS = int(os.getenv("CONFIRM_TTL_SECONDS", "300"))
HIGH_VALUE_THRESHOLD = float(os.getenv("HIGH_VALUE_THRESHOLD", "2000"))
DELIVERY_FEE = float(os.getenv("DELIVERY_FEE", "0"))
# 1 real second == SIM_SPEED/60 simulated minutes. Default: 1 real second = 1 simulated minute.
SIM_SPEED = float(os.getenv("SIM_SPEED", "60"))
# The graders need POST /api/eval/token; keep it on, but switchable.
ENABLE_EVAL_TOKEN = os.getenv("ENABLE_EVAL_TOKEN", "1") == "1"
TRAVEL_BASE_MIN = float(os.getenv("TRAVEL_BASE_MIN", "5"))
TRAVEL_MIN_PER_KM = float(os.getenv("TRAVEL_MIN_PER_KM", "4"))
