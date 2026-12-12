import secrets
import sys
import os

# Додаємо корінь проєкту в шлях пошуку модулів
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SessionLocal, engine, Base
from app.models import ApiKey
from app.security import hash_api_key


def create_new_key(owner_name: str, rate_limit: int = 30):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        raw_key = f"bs_{secrets.token_urlsafe(24)}"
        new_key = ApiKey(
            key_hash=hash_api_key(raw_key),
            owner_name=owner_name,
            rate_limit_per_min=rate_limit,
        )
        db.add(new_key)
        db.commit()
        print("\n=== Новий API-ключ успішно створено ===")
        print(f"Власник:    {owner_name}")
        print(f"Ліміт:      {rate_limit} запитів/хв")
        print(f"API-Ключ:   {raw_key}")
        print("Збережіть його! У базі зберігається лише SHA-256 хеш.\n")
    finally:
        db.close()


if __name__ == "__main__":
    name = input("Введіть ім'я власника ключа (наприклад, Tetiana): ").strip() or "Admin"
    create_new_key(name)