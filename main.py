from fastapi import FastAPI
from starlette.responses import FileResponse
from starlette.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware

from routers import cards

app = FastAPI(title="Yu-Gi-Oh Search API")
app.mount("/static", StaticFiles(directory="static"), name="static")

origins = [
    "http://localhost:5173",  # Vite default
    "https://manjlai.dev",  # Your production domain
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],  # Specify methods you use
    allow_headers=["*"],
)
# Register routers
app.include_router(cards.router)

@app.get("/")
def root():
    return {"message": "LaJinn API 2.0"}

@app.get("/favicon.ico", include_in_schema=False)
async def favicon():
    return FileResponse("static/favicon.png")
