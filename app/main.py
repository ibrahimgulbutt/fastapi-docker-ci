from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.database import Base, engine
from app.routers import auth, orders, users

DESCRIPTION = """
A production-shaped REST API: **JWT authentication**, a real **database schema**,
validated requests and these docs, generated from the code itself.

### How to try it right here

1. `POST /auth/register` to create an account.
2. `POST /auth/login`, then copy the `access_token` from the response.
3. Click the green **Authorize** button (top right) and paste it in.
4. Every 🔒 endpoint below now works.

### What's under the hood

* **Auth**: bcrypt password hashing, short-lived access tokens, refresh tokens, role checks.
* **Ownership**: every query is scoped to the caller. Your rows are yours.
* **Validation**: Pydantic rejects bad payloads with a 422 that names the exact field.
* **Pagination**: no endpoint can dump your whole table.
"""

TAGS = [
    {"name": "Authentication", "description": "Register, log in, refresh. Passwords never leave here in plain text."},
    {"name": "Users", "description": "Your own profile, plus an admin-only user list."},
    {"name": "Orders", "description": "Full CRUD, scoped to the logged-in user. Paginated and filterable."},
    {"name": "Health", "description": "Liveness probe for your load balancer or Kubernetes cluster."},
]


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title=settings.PROJECT_NAME,
    description=DESCRIPTION,
    version="1.0.0",
    openapi_tags=TAGS,
    contact={"name": "Ibrahim Gul Butt, Backend Engineer", "url": "https://www.fiverr.com/ibrahim_gulbutt"},
    license_info={"name": "Delivered to the client. You own 100% of this code."},
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(users.router)
app.include_router(orders.router)


@app.get("/health", tags=["Health"], summary="Health check")
def health() -> dict[str, str]:
    return {"status": "ok"}
