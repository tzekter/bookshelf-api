from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Book, Collection
from app.schemas import CollectionCreate, CollectionResponse, BookResponse
from app.security import verify_api_key

router = APIRouter(
    prefix="/collections",
    tags=["Collections (Тематичні підбірки)"],
    dependencies=[Depends(verify_api_key)],
)


@router.post("", response_model=CollectionResponse, status_code=status.HTTP_201_CREATED, summary="Створити нову підбірку")
def create_collection(col_in: CollectionCreate, db: Session = Depends(get_db)):
    existing = db.query(Collection).filter(Collection.name == col_in.name).first()
    if existing:
        raise HTTPException(status_code=400, detail="Підбірка з такою назвою вже існує")

    new_col = Collection(name=col_in.name, description=col_in.description)
    db.add(new_col)
    db.commit()
    db.refresh(new_col)
    return CollectionResponse(
        id=new_col.id,
        name=new_col.name,
        description=new_col.description,
        books_count=0,
        created_at=new_col.created_at,
    )


@router.get("", response_model=list[CollectionResponse], summary="Список усіх підбірок")
def list_collections(db: Session = Depends(get_db)):
    collections = db.query(Collection).order_by(Collection.created_at.desc()).all()
    return [
        CollectionResponse(
            id=c.id,
            name=c.name,
            description=c.description,
            books_count=len(c.books),
            created_at=c.created_at,
        )
        for c in collections
    ]


@router.get("/{collection_id}/books", response_model=list[BookResponse], summary="Отримати всі книги з підбірки")
def get_collection_books(collection_id: int, db: Session = Depends(get_db)):
    col = db.query(Collection).filter(Collection.id == collection_id).first()
    if not col:
        raise HTTPException(status_code=404, detail="Підбірку не знайдено")
    return col.books


@router.post("/{collection_id}/books/{book_id}", status_code=status.HTTP_200_OK, summary="Додати книгу в підбірку")
def add_book_to_collection(collection_id: int, book_id: int, db: Session = Depends(get_db)):
    col = db.query(Collection).filter(Collection.id == collection_id).first()
    if not col:
        raise HTTPException(status_code=404, detail="Підбірку не знайдено")

    book = db.query(Book).filter(Book.id == book_id).first()
    if not book:
        raise HTTPException(status_code=404, detail="Книгу не знайдено")

    if book not in col.books:
        col.books.append(book)
        db.commit()

    return {"message": f"Книгу '{book.title}' додано до підбірки '{col.name}'"}


@router.delete("/{collection_id}/books/{book_id}", status_code=status.HTTP_200_OK, summary="Прибрати книгу з підбірки")
def remove_book_from_collection(collection_id: int, book_id: int, db: Session = Depends(get_db)):
    col = db.query(Collection).filter(Collection.id == collection_id).first()
    if not col:
        raise HTTPException(status_code=404, detail="Підбірку не знайдено")

    book = db.query(Book).filter(Book.id == book_id).first()
    if not book or book not in col.books:
        raise HTTPException(status_code=404, detail="Книгу не знайдено в цій підбірці")

    col.books.remove(book)
    db.commit()
    return {"message": f"Книгу '{book.title}' видалено з підбірки '{col.name}'"}