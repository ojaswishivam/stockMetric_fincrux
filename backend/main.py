from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from routes import analyze, screener

app = FastAPI(title="Stock Analysis API")

# Allow CORS for Next.js frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify domains
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(analyze.router, prefix="/api")
app.include_router(screener.router, prefix="/api")

@app.get("/")
def read_root():
    return {"status": "ok", "message": "Stock Analysis API is running."}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
