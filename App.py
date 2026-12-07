import os
from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import RedirectResponse
from starlette.middleware.sessions import SessionMiddleware

from routes.user import router as user_router
from routes.predict import router as predict_router
from routes.diamond import router as diamond_router
from routes.dashboard import router as dashboard_router

load_dotenv()

app = FastAPI(title="Diamond Luxe - Full Stack Platform")

# Ensure uploads directory exists
os.makedirs("static/uploads", exist_ok=True)

app.add_middleware(
    SessionMiddleware,
    secret_key=os.getenv("SESSION_SECRET_KEY", "CHANGE_THIS_TO_A_LONG_RANDOM_SECRET_KEY")
)

app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

# Include all API Routers
app.include_router(user_router)
app.include_router(predict_router)
app.include_router(diamond_router)
app.include_router(dashboard_router)


# ================= PAGE ROUTES =================

@app.get("/")
def home_page(request: Request):
    return templates.TemplateResponse(request=request, name="home.html")

@app.get("/login")
def login_page(request: Request):
    return templates.TemplateResponse(request=request, name="login.html")

@app.get("/register")
def register_page(request: Request):
    return templates.TemplateResponse(request=request, name="register.html")

@app.get("/forgot-password")
def forgot_password_page(request: Request):
    return templates.TemplateResponse(request=request, name="forgot_password.html")

@app.get("/dashboard")
def dashboard_page(request: Request):
    if "user_id" not in request.session:
        return RedirectResponse("/login", status_code=302)
    return templates.TemplateResponse(request=request, name="dashboard.html")

@app.get("/predict")
def predict_page(request: Request):
    if "user_id" not in request.session:
        return RedirectResponse("/login", status_code=302)
    return templates.TemplateResponse(request=request, name="predict.html")

@app.get("/buy")
def buy_page(request: Request):
    if "user_id" not in request.session:
        return RedirectResponse("/login", status_code=302)
    return templates.TemplateResponse(request=request, name="buy_diamonds.html")

@app.get("/sell")
def sell_page(request: Request):
    if "user_id" not in request.session:
        return RedirectResponse("/login", status_code=302)
    return templates.TemplateResponse(request=request, name="sell_diamond.html")

@app.get("/inventory")
def inventory_page(request: Request):
    if "user_id" not in request.session:
        return RedirectResponse("/login", status_code=302)
    return templates.TemplateResponse(request=request, name="inventory.html")