from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from database import get_connection, get_dict_cursor

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


def _low(row: dict) -> dict:
    return {k.lower(): v for k, v in row.items()}


@router.get("/stats")
def get_dashboard_stats(request: Request):
    if "user_id" not in request.session:
        return JSONResponse({"message": "Unauthorized"}, status_code=401)

    db = get_connection()
    if not db:
        return JSONResponse({"message": "Database connection failed."}, status_code=500)
    cursor = get_dict_cursor(db)

    try:
        # 1. KPI Cards
        cursor.execute("SELECT COUNT(*) AS cnt, COALESCE(SUM(custom_price), 0) AS total_val FROM diamonds")
        d_stats = _low(cursor.fetchone() or {})

        cursor.execute("SELECT COUNT(*) AS cnt FROM prediction_history")
        pred_row = _low(cursor.fetchone() or {})

        cursor.execute("SELECT COUNT(*) AS cnt FROM sales")
        sales_row = _low(cursor.fetchone() or {})

        cursor.execute("SELECT COUNT(*) AS cnt FROM users")
        cust_row = _low(cursor.fetchone() or {})

        # 2. Inventory Overview (Available vs Sold)
        cursor.execute("""
            SELECT status, COUNT(*) AS count, COALESCE(SUM(custom_price), 0) AS value
            FROM diamonds GROUP BY status
        """)
        inv_overview = []
        for raw in cursor.fetchall():
            r = _low(raw)
            inv_overview.append({
                "status": r.get("status"),
                "count": int(r.get("count") or 0),
                "value": float(r.get("value") or 0)
            })

        # 3. Recent Predictions (Last 5) - Normalized keys for dashboard.html
        cursor.execute("""
            SELECT p.prediction_id, u.full_name, p.Carat, p.Shape, p.Color, p.Clarity,
                   p.Predicted_Price, p.created_at
            FROM prediction_history p
            JOIN users u ON p.user_id = u.user_id
            ORDER BY p.created_at DESC LIMIT 5
        """)
        recent_predictions = []
        for raw in cursor.fetchall():
            r = _low(raw)
            recent_predictions.append({
                "prediction_id": r.get("prediction_id"),
                "full_name": r.get("full_name"),
                "Carat": r.get("carat"),
                "Shape": r.get("shape"),
                "Color": r.get("color"),
                "Clarity": r.get("clarity"),
                "Predicted_Price": float(r.get("predicted_price") or 0),
                "created_at": str(r.get("created_at", ""))
            })

        # 4. Recent Sales (Last 5)
        cursor.execute("""
            SELECT s.sale_id, d.title, u.full_name AS buyer_name, s.sale_price, s.sale_date
            FROM sales s
            JOIN diamonds d ON s.diamond_id = d.diamond_id
            JOIN users u ON s.buyer_id = u.user_id
            ORDER BY s.sale_date DESC LIMIT 5
        """)
        recent_sales = []
        for raw in cursor.fetchall():
            r = _low(raw)
            recent_sales.append({
                "sale_id": r.get("sale_id"),
                "title": r.get("title"),
                "buyer_name": r.get("buyer_name"),
                "sale_price": float(r.get("sale_price") or 0),
                "sale_date": str(r.get("sale_date", ""))
            })

        # 5. Monthly Sales Chart (PostgreSQL TO_CHAR)
        cursor.execute("""
            SELECT TO_CHAR(sale_date, 'Mon YYYY') AS month,
                   SUM(sale_price) AS revenue,
                   COUNT(*) AS orders
            FROM sales
            GROUP BY TO_CHAR(sale_date, 'YYYY-MM'), TO_CHAR(sale_date, 'Mon YYYY')
            ORDER BY TO_CHAR(sale_date, 'YYYY-MM') ASC
            LIMIT 12
        """)
        monthly_sales = []
        for raw in cursor.fetchall():
            r = _low(raw)
            monthly_sales.append({
                "month": r.get("month"),
                "revenue": float(r.get("revenue") or 0),
                "orders": int(r.get("orders") or 0)
            })

        return {
            "kpis": {
                "total_diamonds": int(d_stats.get("cnt") or 0),
                "total_inventory_value": round(float(d_stats.get("total_val") or 0), 2),
                "total_predictions": int(pred_row.get("cnt") or 0),
                "total_sales": int(sales_row.get("cnt") or 0),
                "total_customers": int(cust_row.get("cnt") or 0)
            },
            "inventory_overview": inv_overview,
            "recent_predictions": recent_predictions,
            "recent_sales": recent_sales,
            "monthly_sales": monthly_sales
        }
    except Exception as e:
        return JSONResponse({"message": str(e)}, status_code=500)
    finally:
        cursor.close()
        db.close()