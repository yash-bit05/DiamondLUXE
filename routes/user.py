from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from database import get_connection, get_dict_cursor
import hashlib
import secrets

router = APIRouter(prefix="/user", tags=["User"])


def hash_password(password: str):
    salt = secrets.token_hex(16)
    hashed = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 100000).hex()
    return f"{salt}${hashed}"


def verify_password(password: str, stored_password: str):
    try:
        salt, old_hash = stored_password.split("$")
        new_hash = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 100000).hex()
        return secrets.compare_digest(new_hash, old_hash)
    except ValueError:
        return False


@router.post("/register")
async def register(request: Request):
    data = await request.form()
    full_name = data.get("full_name", "").strip()
    email = data.get("email", "").strip().lower()
    mobile = data.get("mobile", "").strip()
    password = data.get("password", "")

    if not all([full_name, email, password]):
        return JSONResponse({"message": "Please fill all required fields."}, status_code=400)
    if len(password) < 8:
        return JSONResponse({"message": "Password must be at least 8 characters."}, status_code=400)

    db = get_connection()
    if not db:
        return JSONResponse({"message": "Database connection failed."}, status_code=500)
    cursor = db.cursor()

    try:
        cursor.execute("SELECT user_id FROM users WHERE email = %s", (email,))
        if cursor.fetchone():
            return JSONResponse({"message": "Email already registered."}, status_code=409)

        hashed_password = hash_password(password)
        cursor.execute(
            "INSERT INTO users (full_name, email, password, mobile) VALUES (%s, %s, %s, %s)",
            (full_name, email, hashed_password, mobile)
        )
        db.commit()
        return {"message": "Registration successful! Redirecting to login..."}
    except Exception as e:
        db.rollback()
        return JSONResponse({"message": str(e)}, status_code=500)
    finally:
        cursor.close()
        db.close()


@router.post("/login")
async def login(request: Request):
    data = await request.form()
    email = data.get("email", "").strip().lower()
    password = data.get("password", "")

    db = get_connection()
    if not db:
        return JSONResponse({"message": "Database connection failed."}, status_code=500)
    cursor = get_dict_cursor(db)

    try:
        cursor.execute("SELECT * FROM users WHERE email = %s", (email,))
        user = cursor.fetchone()
        if not user or not verify_password(password, user["password"]):
            return JSONResponse({"message": "Invalid email or password."}, status_code=401)

        request.session["user_id"] = user["user_id"]
        request.session["full_name"] = user["full_name"]
        request.session["email"] = user["email"]
        return {"message": "Login successful!", "full_name": user["full_name"]}
    finally:
        cursor.close()
        db.close()


@router.post("/forgot-password")
async def forgot_password(request: Request):
    data = await request.form()
    email = data.get("email", "").strip().lower()

    db = get_connection()
    if not db:
        return JSONResponse({"message": "Database connection failed."}, status_code=500)
    cursor = get_dict_cursor(db)

    try:
        cursor.execute("SELECT user_id FROM users WHERE email = %s", (email,))
        user = cursor.fetchone()
        if not user:
            return JSONResponse({"message": "No account found with this email."}, status_code=404)

        reset_code = str(secrets.randbelow(900000) + 100000)
        cursor.execute("UPDATE users SET reset_token = %s WHERE email = %s", (reset_code, email))
        db.commit()

        return {
            "message": "Reset code generated! Use this code to reset your password.",
            "reset_code": reset_code
        }
    finally:
        cursor.close()
        db.close()


@router.post("/reset-password")
async def reset_password(request: Request):
    data = await request.form()
    email = data.get("email", "").strip().lower()
    reset_code = data.get("reset_code", "").strip()
    new_password = data.get("new_password", "")

    if len(new_password) < 8:
        return JSONResponse({"message": "New password must be at least 8 characters."}, status_code=400)

    db = get_connection()
    if not db:
        return JSONResponse({"message": "Database connection failed."}, status_code=500)
    cursor = get_dict_cursor(db)

    try:
        cursor.execute("SELECT user_id, reset_token FROM users WHERE email = %s", (email,))
        user = cursor.fetchone()
        if not user or user["reset_token"] != reset_code:
            return JSONResponse({"message": "Invalid email or reset code."}, status_code=400)

        new_hashed = hash_password(new_password)
        cursor.execute(
            "UPDATE users SET password = %s, reset_token = NULL WHERE email = %s",
            (new_hashed, email)
        )
        db.commit()
        return {"message": "Password reset successful! You can now login."}
    finally:
        cursor.close()
        db.close()


@router.get("/me")
def current_user(request: Request):
    if "user_id" not in request.session:
        return JSONResponse({"logged_in": False}, status_code=401)
    return {
        "logged_in": True,
        "user_id": request.session.get("user_id"),
        "full_name": request.session.get("full_name")
    }


@router.post("/logout")
def logout(request: Request):
    request.session.clear()
    return {"message": "Logged out successfully!"}