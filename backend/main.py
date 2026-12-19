
import os

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from backend.db_manager import get_all_observations


# --------------------------------------------------
# Configuration
# --------------------------------------------------

AI_SERVICE_URL = os.getenv(
    "AI_SERVICE_URL",
    "http://localhost:8001"
)


# --------------------------------------------------
# FastAPI application
# --------------------------------------------------

app = FastAPI(
    title="CatalystCoders Backend API",
    description="Backend API for Ooty Hacks 2026",
    version="1.0.0"
)


# --------------------------------------------------
# CORS configuration
# --------------------------------------------------

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --------------------------------------------------
# Health check
# --------------------------------------------------

@app.get("/health")
def health_check():
    return {
        "status": "ok",
        "service": "backend"
    }


# --------------------------------------------------
# Observation history
# --------------------------------------------------

@app.get("/api/observations")
def get_observations():

    try:
        observations = get_all_observations()

        return {
            "ok": True,
            "data": observations,
            "meta": {
                "count": len(observations)
            }
        }

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to retrieve observations: {str(error)}"
        )


# --------------------------------------------------
# Application entry point
# --------------------------------------------------

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "backend.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True
    )
