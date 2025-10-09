from fastapi import FastAPI
from starlette.responses import FileResponse
from starlette.staticfiles import StaticFiles

from routers import cards

app = FastAPI(title="Yu-Gi-Oh Search API")
app.mount("/static", StaticFiles(directory="static"), name="static")

# Register routers
app.include_router(cards.router)

@app.get("/")
def root():
    return {"message": "LaJinn API 2.0"}

@app.get("/favicon.ico", include_in_schema=False)
async def favicon():
    return FileResponse("static/favicon.png")
