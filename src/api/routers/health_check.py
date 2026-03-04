# Third Party Dependencies
from fastapi import APIRouter
from fastapi.responses import JSONResponse

# Baku Dependencies
from api.logger import get_logger

logger = get_logger("api")

tag_description = {
    "name": "Health check",
}

router = APIRouter(tags=[tag_description["name"]])


@router.get("/health")
async def health():
    """Simple health check."""
    return JSONResponse(status_code=200, content={"status": "OK"})
