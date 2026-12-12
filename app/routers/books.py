from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Book, Review, ApiKey
from app.schemas import (
    BookCreate,
    BookUpdate,
    BookResponse,
    ReviewCreate,
    ReviewResponse,
    BookStatus,
)
from app.security import verify_api_key
from app.external_client import search_openlibrary_books, fetch_book_details_by_key

router = APIRouter(
    tags=["Books & Reviews (Книги та відгуки)"],
    dependencies=[Depends(verify_api_key)],)


@router.get("/external/search", summary="Пошук книг у зовнішньому OpenLibrary API")
async def search_external(
    q: str = Query(..., min_length=2, description="Назва книги або автор"),
    limit: int = Query(5, ge=1, le=20),
):
    return await search_openlibrary_books(query=q, limit=limit)


@router.post("/books", response_model=BookResponse, status_code=status.HTTP_201_CREATED, summary="Додати нову книгу")
async def create_book(book_in: BookCreate, db: Session = Depends(get_db)):
    author = book_in.author
    description = book_in.description
    cover_url = book_in.cover_url
    publish_year = book_in.publish_year
    ol_key = book_in.openlibrary_key

    if ol_key:
        details = await fetch_book_details_by_key(ol_key)
        if details:
            description = description or details.get("description")
            cover_url = cover_url or details.get("cover_url")
    elif not author or not cover_url:
        # Якщо ключ не передано, пробуємо знайти книгу за назвою
        search_res = await search_openlibrary_books(query=book_in.title, limit=1)
        if search_res["results"]:
            top_match = search_res["results"][0]
            author = author or top_match.get("author")
            publish_year = publish_year or top_match.get("publish_year")
            cover_url = cover_url or top_match.get("cover_url")
            ol_key = top_match.get("openlibrary_key")

    new_book = Book(
        title=book_in.title,
        author=author or "Невідомий автор",
        publish_year=publish_year,
        openlibrary_key=ol_key,
        cover_url=cover_url,
        description=description,
        status=book_in.status,
        rating=book_in.rating,
    )
    db.add(new_book)
    db.commit()
    db.refresh(new_book)
    return new_book


@router.get("/books", response_model=list[BookResponse], summary="Отримати список книг із фільтрами")
def list_books(
    status_filter: BookStatus | None = Query(None, alias="status", description="Фільтр за статусом"),
    author: str | None = Query(None, description="Пошук за автором"),
    min_rating: float | None = Query(None, ge=1.0, le=10.0, description="Мінімальна оцінка"),
    db: Session = Depends(get_db),
):
    query = db.query(Book)
    if status_filter:
        query = query.filter(Book.status == status_filter)
    if author:
        query = query.filter(Book.author.ilike(f"%{author}%"))
    if min_rating is not None:
        query = query.filter(Book.rating >= min_rating)

    return query.order_by(Book.created_at.desc()).all()


@router.get("/books/{book_id}", response_model=BookResponse, summary="Отримати деталі книги за ID")
def get_book(book_id: int, db: Session = Depends(get_db)):
    book = db.query(Book).filter(Book.id == book_id).first()
    if not book:
        raise HTTPException(status_code=404, detail="Книгу не знайдено")
    return book


@router.patch("/books/{book_id}", response_model=BookResponse, summary="Оновити статус, оцінку або дані книги")
def update_book(book_id: int, book_in: BookUpdate, db: Session = Depends(get_db)):
    book = db.query(Book).filter(Book.id == book_id).first()
    if not book:
        raise HTTPException(status_code=404, detail="Книгу не знайдено")

    update_data = book_in.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(book, field, value)

    db.commit()
    db.refresh(book)
    return book


@router.delete("/books/{book_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Видалити книгу")
def delete_book(book_id: int, db: Session = Depends(get_db)):
    book = db.query(Book).filter(Book.id == book_id).first()
    if not book:
        raise HTTPException(status_code=404, detail="Книгу не знайдено")

    db.delete(book)
    db.commit()
    return None


@router.post("/books/{book_id}/reviews", response_model=ReviewResponse, status_code=status.HTTP_201_CREATED, summary="Додати відгук або цитату")
def add_review(book_id: int, review_in: ReviewCreate, db: Session = Depends(get_db)):
    book = db.query(Book).filter(Book.id == book_id).first()
    if not book:
        raise HTTPException(status_code=404, detail="Книгу не знайдено")

    review = Review(
        book_id=book_id,
        content=review_in.content,
        quote=review_in.quote,
    )
    db.add(review)
    db.commit()
    db.refresh(review)
    return review


@router.get("/books/{book_id}/reviews", response_model=list[ReviewResponse], summary="Отримати всі відгуки до книги")
def get_book_reviews(book_id: int, db: Session = Depends(get_db)):
    book = db.query(Book).filter(Book.id == book_id).first()
    if not book:
        raise HTTPException(status_code=404, detail="Книгу не знайдено")
    return book.reviews