import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.main import app, get_db
from app.schemas import UserCreate
from app.models import User
from app.security import get_password_hash

SQLALCHEMY_DATABASE_URL = "sqlite:///./test.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

app.dependency_overrides[get_db] = lambda: TestingSessionLocal()

client = TestClient(app)

def test_register_user():
    user_data = {
        "email": "test@example.com",
        "username": "testuser",
        "phone_number": "1234567890",
        "password": "testpassword"
    }
    response = client.post("/users/register", json=user_data)
    assert response.status_code == 200
    assert "id" in response.json()
    assert response.json()["email"] == user_data["email"]
    assert response.json()["username"] == user_data["username"]
    assert response.json()["phone_number"] == user_data["phone_number"]
    print("User registered successfully:", response.json())

def test_login_user():
    user_data = {
        "email": "test@example.com",
        "password": "testpassword"
    }
    response = client.post("/users/login", json=user_data)
    assert response.status_code == 200
    assert "access_token" in response.json()
    assert "token_type" in response.json()
    print("User logged in successfully:", response.json())
