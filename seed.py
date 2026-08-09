"""Fill the database with believable demo data so the docs aren't empty."""

import random
from datetime import datetime, timedelta, timezone

from app.core.database import Base, SessionLocal, engine
from app.core.security import hash_password
from app.models import Order, OrderStatus, Role, User

ITEMS = [
    ("Mechanical keyboard", 2, "249.98"),
    ("27\" 4K monitor", 1, "419.00"),
    ("USB-C dock", 1, "129.50"),
    ("Noise-cancelling headphones", 1, "299.00"),
    ("Standing desk", 1, "540.00"),
    ("Ergonomic chair", 1, "389.99"),
    ("Webcam 1080p", 3, "134.97"),
    ("External SSD 2TB", 2, "318.00"),
]

Base.metadata.drop_all(bind=engine)
Base.metadata.create_all(bind=engine)

db = SessionLocal()

admin = User(
    email="admin@example.com",
    full_name="Admin",
    password_hash=hash_password("correct-horse-9"),
    role=Role.admin,
)
sara = User(
    email="sara@example.com",
    full_name="Sara Ahmed",
    password_hash=hash_password("correct-horse-9"),
)
omar = User(
    email="omar@example.com",
    full_name="Omar Khan",
    password_hash=hash_password("correct-horse-9"),
)
db.add_all([admin, sara, omar])
db.flush()

now = datetime.now(timezone.utc)
for i, (name, qty, total) in enumerate(ITEMS):
    db.add(
        Order(
            user_id=random.choice([sara.id, omar.id]),
            item_name=name,
            quantity=qty,
            total=total,
            status=random.choice(list(OrderStatus)),
            created_at=now - timedelta(hours=i * 7),
        )
    )

db.commit()
db.close()
print(f"Seeded 3 users and {len(ITEMS)} orders.")
