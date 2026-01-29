import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from books import app, get_db, Book
import models

# Create a test database
SQLALCHEMY_TEST_DATABASE_URL = "sqlite:///./test.db"

engine = create_engine(
    SQLALCHEMY_TEST_DATABASE_URL, connect_args={"check_same_thread": False}
)

TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

models.Base.metadata.create_all(bind=engine)


def override_get_db():
    try:
        db = TestingSessionLocal()
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db

client = TestClient(app)


@pytest.fixture(autouse=True)
def setup_and_teardown():
    """Clear the database before and after each test"""
    models.Base.metadata.create_all(bind=engine)
    yield
    models.Base.metadata.drop_all(bind=engine)


class TestCreateBook:
    """Test cases for creating books"""

    def test_create_book_success(self):
        """Test creating a book with valid data"""
        book_data = {
            "title": "The Great Gatsby",
            "author": "F. Scott Fitzgerald",
            "description": "A classic American novel",
            "rating": 85
        }
        response = client.post("/", json=book_data)
        assert response.status_code == 200
        assert response.json()["title"] == "The Great Gatsby"
        assert response.json()["author"] == "F. Scott Fitzgerald"

    def test_create_book_with_zero_rating(self):
        """Test creating a book with zero rating"""
        book_data = {
            "title": "Test Book",
            "author": "Author",
            "description": "Description",
            "rating": 0
        }
        response = client.post("/", json=book_data)
        assert response.status_code == 200
        assert response.json()["rating"] == 0

    def test_create_book_with_max_rating(self):
        """Test creating a book with max rating (100)"""
        book_data = {
            "title": "Perfect Book",
            "author": "Author",
            "description": "Description",
            "rating": 100
        }
        response = client.post("/", json=book_data)
        assert response.status_code == 200
        assert response.json()["rating"] == 100

    def test_create_book_missing_title(self):
        """Test creating a book without title"""
        book_data = {
            "author": "Author",
            "description": "Description",
            "rating": 50
        }
        response = client.post("/", json=book_data)
        assert response.status_code == 422

    def test_create_book_empty_title(self):
        """Test creating a book with empty title"""
        book_data = {
            "title": "",
            "author": "Author",
            "description": "Description",
            "rating": 50
        }
        response = client.post("/", json=book_data)
        assert response.status_code == 422

    def test_create_book_missing_author(self):
        """Test creating a book without author"""
        book_data = {
            "title": "Title",
            "description": "Description",
            "rating": 50
        }
        response = client.post("/", json=book_data)
        assert response.status_code == 422

    def test_create_book_author_too_long(self):
        """Test creating a book with author name exceeding max length"""
        book_data = {
            "title": "Title",
            "author": "A" * 101,  # Exceeds max_length of 100
            "description": "Description",
            "rating": 50
        }
        response = client.post("/", json=book_data)
        assert response.status_code == 422

    def test_create_book_rating_below_zero(self):
        """Test creating a book with rating below 0"""
        book_data = {
            "title": "Title",
            "author": "Author",
            "description": "Description",
            "rating": -1
        }
        response = client.post("/", json=book_data)
        assert response.status_code == 422

    def test_create_book_rating_above_100(self):
        """Test creating a book with rating above 100"""
        book_data = {
            "title": "Title",
            "author": "Author",
            "description": "Description",
            "rating": 101
        }
        response = client.post("/", json=book_data)
        assert response.status_code == 422

    def test_create_multiple_books(self):
        """Test creating multiple books"""
        books = [
            {
                "title": "Book 1",
                "author": "Author 1",
                "description": "Description 1",
                "rating": 50
            },
            {
                "title": "Book 2",
                "author": "Author 2",
                "description": "Description 2",
                "rating": 75
            }
        ]
        for book in books:
            response = client.post("/", json=book)
            assert response.status_code == 200

        # Verify both books exist
        response = client.get("/")
        assert len(response.json()) == 2


class TestReadBooks:
    """Test cases for reading books"""

    def test_read_empty_books(self):
        """Test reading books when database is empty"""
        response = client.get("/")
        assert response.status_code == 200
        assert response.json() == []

    def test_read_books_with_data(self):
        """Test reading books with data in database"""
        # Create a book first
        book_data = {
            "title": "Test Book",
            "author": "Test Author",
            "description": "Test Description",
            "rating": 80
        }
        client.post("/", json=book_data)

        # Read books
        response = client.get("/")
        assert response.status_code == 200
        assert len(response.json()) == 1
        assert response.json()[0]["title"] == "Test Book"


class TestUpdateBook:
    """Test cases for updating books"""

    def test_update_book_success(self):
        """Test updating a book with valid data"""
        # Create a book first
        book_data = {
            "title": "Original Title",
            "author": "Original Author",
            "description": "Original Description",
            "rating": 50
        }
        client.post("/", json=book_data)

        # Update the book
        updated_data = {
            "title": "Updated Title",
            "author": "Updated Author",
            "description": "Updated Description",
            "rating": 90
        }
        response = client.put("/1", json=updated_data)
        assert response.status_code == 200
        assert response.json()["title"] == "Updated Title"
        assert response.json()["rating"] == 90

    def test_update_nonexistent_book(self):
        """Test updating a book that doesn't exist"""
        updated_data = {
            "title": "Updated Title",
            "author": "Updated Author",
            "description": "Updated Description",
            "rating": 90
        }
        response = client.put("/999", json=updated_data)
        assert response.status_code == 404
        assert "Does not exist" in response.json()["detail"]

    def test_update_book_with_invalid_rating(self):
        """Test updating a book with invalid rating"""
        # Create a book first
        book_data = {
            "title": "Title",
            "author": "Author",
            "description": "Description",
            "rating": 50
        }
        client.post("/", json=book_data)

        # Try to update with invalid rating
        updated_data = {
            "title": "Title",
            "author": "Author",
            "description": "Description",
            "rating": 150
        }
        response = client.put("/1", json=updated_data)
        assert response.status_code == 422

    def test_update_book_partial_fields(self):
        """Test updating specific fields in a book"""
        # Create a book first
        book_data = {
            "title": "Original Title",
            "author": "Original Author",
            "description": "Original Description",
            "rating": 50
        }
        client.post("/", json=book_data)

        # Update only some fields
        updated_data = {
            "title": "Original Title",
            "author": "New Author",
            "description": "Original Description",
            "rating": 50
        }
        response = client.put("/1", json=updated_data)
        assert response.status_code == 200
        assert response.json()["author"] == "New Author"


class TestDeleteBook:
    """Test cases for deleting books"""

    def test_delete_book_success(self):
        """Test deleting an existing book"""
        # Create a book first
        book_data = {
            "title": "Book to Delete",
            "author": "Author",
            "description": "Description",
            "rating": 50
        }
        client.post("/", json=book_data)

        # Delete the book
        response = client.delete("/1")
        assert response.status_code == 200

        # Verify book is deleted
        response = client.get("/")
        assert len(response.json()) == 0

    def test_delete_nonexistent_book(self):
        """Test deleting a book that doesn't exist"""
        response = client.delete("/999")
        assert response.status_code == 404
        assert "Does not exist" in response.json()["detail"]

    def test_delete_book_multiple_times(self):
        """Test deleting a book multiple times"""
        # Create a book
        book_data = {
            "title": "Title",
            "author": "Author",
            "description": "Description",
            "rating": 50
        }
        client.post("/", json=book_data)

        # Delete once (should succeed)
        response = client.delete("/1")
        assert response.status_code == 200

        # Delete again (should fail)
        response = client.delete("/1")
        assert response.status_code == 404


class TestIntegration:
    """Integration test cases"""

    def test_full_crud_flow(self):
        """Test complete CRUD operations in sequence"""
        # Create
        book_data = {
            "title": "Integration Test Book",
            "author": "Test Author",
            "description": "Test Description",
            "rating": 75
        }
        create_response = client.post("/", json=book_data)
        assert create_response.status_code == 200

        # Read
        read_response = client.get("/")
        assert len(read_response.json()) == 1

        # Update
        updated_data = {
            "title": "Updated Integration Test Book",
            "author": "Updated Author",
            "description": "Updated Description",
            "rating": 85
        }
        update_response = client.put("/1", json=updated_data)
        assert update_response.status_code == 200

        # Delete
        delete_response = client.delete("/1")
        assert delete_response.status_code == 200

        # Verify deletion
        final_read = client.get("/")
        assert len(final_read.json()) == 0

    def test_multiple_books_operations(self):
        """Test operations with multiple books"""
        # Create 3 books
        for i in range(1, 4):
            book_data = {
                "title": f"Book {i}",
                "author": f"Author {i}",
                "description": f"Description {i}",
                "rating": i * 25
            }
            response = client.post("/", json=book_data)
            assert response.status_code == 200

        # Verify all 3 exist
        response = client.get("/")
        assert len(response.json()) == 3

        # Delete middle book
        response = client.delete("/2")
        assert response.status_code == 200

        # Verify 2 remain
        response = client.get("/")
        assert len(response.json()) == 2
