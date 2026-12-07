import os
import joblib
import pandas as pd
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response
from database import get_connection, get_dict_cursor
from utils.pdf_generator import generate_quotation_pdf, USD_RATE

router = APIRouter(prefix="/predict", tags=["Prediction"])

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL_PATH = os.path.join(BASE_DIR, "final_model_diamond.pkl")
model = joblib.load(MODEL_PATH)

COLUMNS = [
    "Carat", "Shape", "Origin", "Cut", "Color", "Clarity",
    "Polish", "Symmetry", "Fluorescence", "Depth", "Table",
    "Length (mm)", "Width (mm)", "Height (mm)",
    "Length_to_width Ratio", "Girdle", "Culet", "Certification"
]

NUMERIC_FEATURES = [
    "Carat", "Depth", "Table",
    "Length (mm)", "Width (mm)", "Height (mm)", "Length_to_width Ratio"
]


def _normalize_row(r: dict) -> dict:
    low = {k.lower(): v for k, v in r.items()}
    price_inr = float(low.get("predicted_price") or 0)
    return {
        "prediction_id": low.get("prediction_id"),
        "user_id": low.get("user_id"),
        "Carat": low.get("carat"),
        "Shape": low.get("shape"),
        "Origin": low.get("origin"),
        "Cut": low.get("cut"),
        "Color": low.get("color"),
        "Clarity": low.get("clarity"),
        "Polish": low.get("polish"),
        "Symmetry": low.get("symmetry"),
        "Fluorescence": low.get("fluorescence"),
        "Depth": low.get("depth"),
        "Table": low.get("table"),
        "Length_mm": low.get("length_mm"),
        "Width_mm": low.get("width_mm"),
        "Height_mm": low.get("height_mm"),
        "Length_to_width_Ratio": low.get("length_to_width_ratio"),
        "Girdle": low.get("girdle"),
        "Culet": low.get("culet"),
        "Certification": low.get("certification"),
        "Predicted_Price": price_inr,
        "predicted_price_usd": round(price_inr / USD_RATE, 2),
        "created_at": str(low.get("created_at", ""))
    }


def run_ml_prediction(data) -> tuple[dict, float]:
    features = {}
    for col in COLUMNS:
        val = data.get(col)
        if col in NUMERIC_FEATURES:
            features[col] = float(val)
        else:
            features[col] = str(val)

    input_df = pd.DataFrame([[features[col] for col in COLUMNS]], columns=COLUMNS)
    prediction = float(model.predict(input_df)[0])
    return features, round(prediction, 2)


# 1. PREDICT & SAVE HISTORY
@router.post("/")
async def predict_price(request: Request):
    user_id = request.session.get("user_id")
    if not user_id:
        return JSONResponse({"message": "Please login before predicting."}, status_code=401)

    data = await request.form()
    try:
        features, price_inr = run_ml_prediction(data)
        price_usd = round(price_inr / USD_RATE, 2)

        db = get_connection()
        if not db:
            return JSONResponse({"message": "Database connection failed."}, status_code=500)
        cursor = get_dict_cursor(db)

        try:
            cursor.execute(
                """
                INSERT INTO prediction_history
                (user_id, Carat, Shape, Origin, Cut, Color, Clarity, Polish, Symmetry,
                 Fluorescence, Depth, "Table", Length_mm, Width_mm, Height_mm,
                 Length_to_width_Ratio, Girdle, Culet, Certification, Predicted_Price)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                RETURNING prediction_id
                """,
                (
                    user_id, features["Carat"], features["Shape"], features["Origin"],
                    features["Cut"], features["Color"], features["Clarity"],
                    features["Polish"], features["Symmetry"], features["Fluorescence"],
                    features["Depth"], features["Table"], features["Length (mm)"],
                    features["Width (mm)"], features["Height (mm)"],
                    features["Length_to_width Ratio"], features["Girdle"],
                    features["Culet"], features["Certification"], price_inr
                )
            )
            row = cursor.fetchone()
            prediction_id = row["prediction_id"] if row else None
            db.commit()
        except Exception as e:
            db.rollback()
            raise e
        finally:
            cursor.close()
            db.close()

        return {
            "message": "Prediction successful!",
            "prediction_id": prediction_id,
            "predicted_price_inr": price_inr,
            "predicted_price_usd": price_usd
        }

    except (ValueError, TypeError):
        return JSONResponse({"message": "Please enter valid numeric values."}, status_code=400)
    except Exception as e:
        return JSONResponse({"message": str(e)}, status_code=500)


# 2. GET PREDICTION HISTORY
@router.get("/history")
def get_history(request: Request):
    user_id = request.session.get("user_id")
    if not user_id:
        return JSONResponse({"message": "Unauthorized"}, status_code=401)

    db = get_connection()
    if not db:
        return JSONResponse({"message": "Database connection failed."}, status_code=500)
    cursor = get_dict_cursor(db)
    try:
        cursor.execute(
            """
            SELECT * FROM prediction_history
            WHERE user_id = %s
            ORDER BY created_at DESC LIMIT 50
            """,
            (user_id,)
        )
        rows = [_normalize_row(r) for r in cursor.fetchall()]
        return {"history": rows}
    finally:
        cursor.close()
        db.close()


# 3. COMPARE TWO PREDICTIONS
@router.get("/compare")
def compare_predictions(request: Request, id1: int, id2: int):
    user_id = request.session.get("user_id")
    if not user_id:
        return JSONResponse({"message": "Unauthorized"}, status_code=401)

    db = get_connection()
    if not db:
        return JSONResponse({"message": "Database connection failed."}, status_code=500)
    cursor = get_dict_cursor(db)
    try:
        cursor.execute(
            "SELECT * FROM prediction_history WHERE prediction_id IN (%s, %s) AND user_id = %s",
            (id1, id2, user_id)
        )
        rows = [_normalize_row(r) for r in cursor.fetchall()]
        return {"compared": rows}
    finally:
        cursor.close()
        db.close()


# 4. DOWNLOAD PDF QUOTATION
@router.get("/quotation/{prediction_id}")
def download_quotation(prediction_id: int, request: Request):
    user_id = request.session.get("user_id")
    full_name = request.session.get("full_name", "Valued Customer")
    if not user_id:
        return JSONResponse({"message": "Unauthorized"}, status_code=401)

    db = get_connection()
    if not db:
        return JSONResponse({"message": "Database connection failed."}, status_code=500)
    cursor = get_dict_cursor(db)
    try:
        cursor.execute(
            "SELECT * FROM prediction_history WHERE prediction_id = %s AND user_id = %s",
            (prediction_id, user_id)
        )
        record = cursor.fetchone()
        if not record:
            return JSONResponse({"message": "Prediction record not found."}, status_code=404)

        norm_record = _normalize_row(record)
        pdf_bytes = generate_quotation_pdf(norm_record, full_name)
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f"attachment; filename=Diamond_Quotation_{prediction_id}.pdf"}
        )
    finally:
        cursor.close()
        db.close()