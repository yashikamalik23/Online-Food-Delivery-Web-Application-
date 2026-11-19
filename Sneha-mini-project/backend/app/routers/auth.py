from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..deps import get_current_user
from ..models import User
from ..schemas import PasswordChange, Token, UserCreate, UserLogin, UserOut, UserUpdate
from ..services.auth import (
    authenticate_user,
    create_access_token,
    get_password_hash,
    verify_password,
)

router = APIRouter()


@router.get("/me", response_model=UserOut)
async def get_current_user_profile(current_user: User = Depends(get_current_user)) -> User:
    return current_user


@router.patch("/me", response_model=UserOut)
async def update_current_user_profile(
    payload: UserUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> User:
    if payload.name is not None:
        current_user.name = payload.name
    if payload.phone is not None:
        current_user.phone = payload.phone
    if payload.address is not None:
        current_user.address = payload.address
    if payload.profile_image_url is not None:
        current_user.profile_image_url = payload.profile_image_url
    if payload.date_of_birth is not None:
        current_user.date_of_birth = payload.date_of_birth
    await db.commit()
    await db.refresh(current_user)
    return current_user


# Bcrypt accepts max 72 bytes; ensure we never pass more (avoids ValueError if old code runs)
def _safe_password(s: str, max_bytes: int = 72) -> str:
    b = s.encode("utf-8")
    return b[:max_bytes].decode("utf-8", errors="ignore") if len(b) > max_bytes else s


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def register_user(payload: UserCreate, db: AsyncSession = Depends(get_db)) -> UserOut:
    existing = await db.execute(select(User).where(User.email == payload.email))
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered",
        )

    safe_password = _safe_password(payload.password)
    user = User(
        email=payload.email,
        password_hash=get_password_hash(safe_password),
        name=payload.name,
        phone=payload.phone,
        address=payload.address,
        profile_image_url=payload.profile_image_url,
        date_of_birth=payload.date_of_birth,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


@router.post("/login", response_model=Token)
async def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db),
) -> Token:
    user = await authenticate_user(db, email=form_data.username, password=form_data.password)
    access_token = create_access_token(user.id)
    return Token(access_token=access_token, role=user.role)


@router.post("/change-password", status_code=status.HTTP_204_NO_CONTENT)
async def change_password(
    payload: PasswordChange,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    if not verify_password(payload.current_password, current_user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect",
        )
    current_user.password_hash = get_password_hash(_safe_password(payload.new_password))
    await db.commit()
    return None

