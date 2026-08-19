import os
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from api.routes import router
from db.database import engine, Base

if engine and Base:
    try:
        Base.metadata.create_all(bind=engine)
    except Exception:
        pass

app = FastAPI(
    title="Nexus AI Advanced RAG API",
    description="Enterprise AI Chatbot Backend",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], 
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

base_dir = os.path.dirname(os.path.abspath(__file__))
ui_dir = os.path.join(base_dir, "ui")
app.mount("/static", StaticFiles(directory=ui_dir), name="static")

app.include_router(router)

@app.get("/", summary="Serve Web UI")
def serve_frontend():
    """
    Serves the static index.html client interface when the root URL is requested.
    Returns status confirmation when the UI markup artifact is unavailable.
    """
    html_file = os.path.join(ui_dir, "index.html")
    if os.path.exists(html_file):
        return FileResponse(html_file)
    return {"status": "Active", "message": "Server is running, but ui/index.html is missing."}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8899, reload=False)