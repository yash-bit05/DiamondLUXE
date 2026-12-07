import os
import shutil
import secrets
from typing import Optional
from fastapi import APIRouter, Request, UploadFile, File
from fastapi.responses import JSONResponse
from database import get_connection, get_dict_cursor
from routes.predict import run_ml_prediction
from utils.pdf_generator import USD_RATE

router = APIRouter(prefix="/diamond", tags=["Diamond Marketplace & Inventory"])

UPLOAD_DIR = "static/uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)


# 1. LIVE AI ESTIMATE FOR SELL PAGE (Before saving)
@router.post("/estimate")
async def estimate_for_sell(request: Request):
    if "user_id" not in request.session:
        return JSONResponse({"message": "Unauthorized"}, status_code=401)

    data = await request.form()
    try:
        _, price_inr = run_ml_prediction(data)
        return {
            "ai_price_inr": price_inr,
            "ai_price_usd": round(price_inr / USD_RATE, 2)
        }
    except Exception as e:
        return JSONResponse({"message": f"Invalid inputs: {e}"}, status_code=400)


# 2. SELL / ADD NEW DIAMOND (Photo Upload + AI Price + Custom Price)
@router.post("/sell")
async def sell_diamond(request: Request, image: Optional[UploadFile] = File(None)):
    user_id = request.session.get("user_id")
    if not user_id:
        return JSONResponse({"message": "Please login first."}, status_code=401)

    data = await request.form()
    try:
        features, ai_price = run_ml_prediction(data)
        title = data.get("title", "").strip() or f"{features['Carat']}ct {features['Shape']} Diamond"

        custom_price_raw = data.get("custom_price", "").strip()
        custom_price = float(custom_price_raw) if custom_price_raw else ai_price

        # Save Uploaded Image
        image_path = "/static/uploads/default_diamond.jpg"
        if image and image.filename:
            ext = os.path.splitext(image.filename)[1].lower()
            if ext not in [".jpg", ".jpeg", ".png", ".webp"]:
                return JSONResponse({"message": "Only JPG, PNG, WEBP images allowed."}, status_code=400)
            unique_name = f"diamond_{secrets.token_hex(8)}{ext}"
            file_location = os.path.join(UPLOAD_DIR, unique_name)
            with open(file_location, "wb") as buffer:
                shutil.copyfileobj(image.file, buffer)
            image_path = f"/static/uploads/{unique_name}"

        db = get_connection()
        if not db:
            return JSONResponse({"message": "Database connection failed."}, status_code=500)
        cursor = db.cursor()
        try:
            cursor.execute(
                """
                INSERT INTO diamonds
                (seller_id, title, image_path, Carat, Shape, Origin, Cut, Color, Clarity,
                 Polish, Symmetry, Fluorescence, Depth, "Table", Length_mm, Width_mm,
                 Height_mm, Length_to_width_Ratio, Girdle, Culet, Certification,
                 ai_predicted_price, custom_price, status)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'Available')
                """,
                (
                    user_id, title, image_path,
                    features["Carat"], features["Shape"], features["Origin"],
                    features["Cut"], features["Color"], features["Clarity"],
                    features["Polish"], features["Symmetry"], features["Fluorescence"],
                    features["Depth"], features["Table"], features["Length (mm)"],
                    features["Width (mm)"], features["Height (mm)"],
                    features["Length_to_width Ratio"], features["Girdle"],
                    features["Culet"], features["Certification"],
                    ai_price, custom_price
                )
            )
            db.commit()
            return {
                "message": "Diamond listed for sale successfully!",
                "ai_predicted_price": ai_price,
                "custom_price": custom_price
            }
        except Exception as e:
            db.rollback()
            return JSONResponse({"message": str(e)}, status_code=400)
        finally:
            cursor.close()
            db.close()

    except Exception as e:
        return JSONResponse({"message": str(e)}, status_code=400)


# 3. LIST / SEARCH / FILTER DIAMONDS (Buy Page & My Inventory Page)
@router.get("/list")
def list_diamonds(
    request: Request,
    q: Optional[str] = None,
    min_carat: Optional[float] = None,
    max_carat: Optional[float] = None,
    color: Optional[str] = None,
    clarity: Optional[str] = None,
    shape: Optional[str] = None,
    status: Optional[str] = None,
    mine_only: bool = False
):
    db = get_connection()
    if not db:
        return JSONResponse({"message": "Database connection failed."}, status_code=500)
    cursor = get_dict_cursor(db)
    try:
        query = """
            SELECT d.*, u.full_name AS seller_name
            FROM diamonds d
            JOIN users u ON d.seller_id = u.user_id
            WHERE 1=1
        """
        params = []

        if mine_only:
            user_id = request.session.get("user_id")
            if not user_id:
                return JSONResponse({"message": "Unauthorized"}, status_code=401)
            query += " AND d.seller_id = %s"
            params.append(user_id)

        if q:
            query += " AND (d.title LIKE %s OR d.Shape LIKE %s OR d.Certification LIKE %s)"
            like_q = f"%{q}%"
            params.extend([like_q, like_q, like_q])
        if min_carat is not None:
            query += " AND d.Carat >= %s"
            params.append(min_carat)
        if max_carat is not None:
            query += " AND d.Carat <= %s"
            params.append(max_carat)
        if color:
            query += " AND d.Color = %s"
            params.append(color)
        if clarity:
            query += " AND d.Clarity = %s"
            params.append(clarity)
        if shape:
            query += " AND d.Shape = %s"
            params.append(shape)
        if status:
            query += " AND d.status = %s"
            params.append(status)

        query += " ORDER BY d.created_at DESC"
        cursor.execute(query, tuple(params))
        rows = cursor.fetchall()

        for r in rows:
            r["created_at"] = str(r["created_at"])
            r["custom_price_usd"] = round(float(r["custom_price"]) / USD_RATE, 2)
            r["ai_price_usd"] = round(float(r["ai_predicted_price"]) / USD_RATE, 2)

        return {"diamonds": rows}
    finally:
        cursor.close()
        db.close()


# 4. BUY DIAMOND
@router.post("/buy/{diamond_id}")
def buy_diamond(diamond_id: int, request: Request):
    buyer_id = request.session.get("user_id")
    if not buyer_id:
        return JSONResponse({"message": "Please login to buy."}, status_code=401)

    db = get_connection()
    if not db:
        return JSONResponse({"message": "Database connection failed."}, status_code=500)
    cursor = get_dict_cursor(db)
    try:
        cursor.execute("SELECT * FROM diamonds WHERE diamond_id = %s", (diamond_id,))
        diamond = cursor.fetchone()
        if not diamond:
            return JSONResponse({"message": "Diamond not found."}, status_code=404)
        if diamond["status"] == "Sold":
            return JSONResponse({"message": "This diamond is already sold."}, status_code=400)

        cursor.execute("UPDATE diamonds SET status = 'Sold' WHERE diamond_id = %s", (diamond_id,))
        cursor.execute(
            """
            INSERT INTO sales (diamond_id, buyer_id, seller_id, sale_price)
            VALUES (%s, %s, %s, %s)
            """,
            (diamond_id, buyer_id, diamond["seller_id"], diamond["custom_price"])
        )
        db.commit()
        return {"message": f"Congratulations! You purchased '{diamond['title']}'."}
    except Exception as e:
        db.rollback()
        return JSONResponse({"message": str(e)}, status_code=500)
    finally:
        cursor.close()
        db.close()


# 5. UPDATE DIAMOND DETAILS (Only Owner Can Edit)
@router.put("/update/{diamond_id}")
async def update_diamond(diamond_id: int, request: Request):
    user_id = request.session.get("user_id")
    if not user_id:
        return JSONResponse({"message": "Unauthorized"}, status_code=401)

    data = await request.form()
    title = data.get("title")
    custom_price = data.get("custom_price")
    status = data.get("status")

    db = get_connection()
    if not db:
        return JSONResponse({"message": "Database connection failed."}, status_code=500)
    cursor = db.cursor()
    try:
        cursor.execute(
            """
            UPDATE diamonds
            SET title = %s, custom_price = %s, status = %s
            WHERE diamond_id = %s AND seller_id = %s
            """,
            (title, float(custom_price), status, diamond_id, user_id)
        )
        if cursor.rowcount == 0:
            db.rollback()
            return JSONResponse({"message": "You can only edit diamonds listed by you."}, status_code=403)
        db.commit()
        return {"message": "Diamond updated successfully!"}
    except Exception as e:
        db.rollback()
        return JSONResponse({"message": str(e)}, status_code=400)
    finally:
        cursor.close()
        db.close()


# 6. DELETE DIAMOND RECORD (Only Owner Can Delete)
@router.delete("/delete/{diamond_id}")
def delete_diamond(diamond_id: int, request: Request):
    user_id = request.session.get("user_id")
    if not user_id:
        return JSONResponse({"message": "Unauthorized"}, status_code=401)

    db = get_connection()
    if not db:
        return JSONResponse({"message": "Database connection failed."}, status_code=500)
    cursor = db.cursor()
    try:
        cursor.execute(
            "DELETE FROM diamonds WHERE diamond_id = %s AND seller_id = %s",
            (diamond_id, user_id)
        )
        if cursor.rowcount == 0:
            db.rollback()
            return JSONResponse({"message": "You can only delete diamonds listed by you."}, status_code=403)
        db.commit()
        return {"message": "Diamond record deleted successfully!"}
    except Exception as e:
        db.rollback()
        return JSONResponse({"message": str(e)}, status_code=500)
    finally:
        cursor.close()
        db.close()