from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field

BookStatus = Literal["planned", "reading", "completed", "dropped"]


# --- Відгуки ---
class ReviewCreate(BaseModel):
    content: str = Field(..., min_length=2, max_length=2000, description="Текст відгуку або нотатки")
    quote: str | None = Field(None, max_length=1000, description="Улюблена цитата з книги")


class ReviewResponse(BaseModel):
    id: int
    book_id: int
    content: str
    quote: str | None
    created_at: datetime

    class Config:
        from_attributes = True


# --- Книги ---
class BookCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    author: str | None = Field(None, max_length=255, description="Якщо не вказано, підтягнеться з OpenLibrary")
    publish_year: int | None = Field(None, ge=1000, le=2100)
    openlibrary_key: str | None = Field(None, description="Ключ книги з OpenLibrary (наприклад, OL45804W)")
    cover_url: str | None = None
    description: str | None = None
    status: BookStatus = "planned"
    rating: float | None = Field(None, ge=1.0, le=10.0)


class BookUpdate(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=255)
    author: str | None = Field(None, max_length=255)
    publish_year: int | None = Field(None, ge=1000, le=2100)
    status: BookStatus | None = None
    rating: float | None = Field(None, ge=1.0, le=10.0)
    description: str | None = None


class BookResponse(BaseModel):
    id: int
    title: str
    author: str
    publish_year: int | None
    openlibrary_key: str | None
    cover_url: str | None
    description: str | None
    status: str
    rating: float | None
    created_at: datetime
    reviews: list[ReviewResponse] = []

    class Config:
        from_attributes = True


# --- Підбірки ---
class CollectionCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=150)
    description: str | None = Field(None, max_length=500)


class CollectionResponse(BaseModel):
    id: int
    name: str
    description: str | None
    books_count: int = 0
    created_at: datetime

    class Config:
        from_attributes = True