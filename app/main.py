import os
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from api.routes import router

app = FastAPI(
    title="Resolve AI Advanced RAG API",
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

app.include_router(router)

@app.get("/", summary="Serve Web UI")
def serve_frontend():
    """Serves the index.html file when the root URL is accessed."""
    base_dir = os.path.dirname(os.path.abspath(__file__))
    html_file = os.path.join(base_dir, "ui", "index.html")
    
    if os.path.exists(html_file):
        return FileResponse(html_file)
    
    return {"status": "Active", "message": "Server is running, but ui/index.html is missing."}

if __name__ == "__main__":
    import uvicorn
    # Remember: reload=False is required to prevent Qdrant database lock errors
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=False)