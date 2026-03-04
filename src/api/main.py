# Third Party Dependencies
import uvicorn
from fastapi import FastAPI, responses

# Baku Dependencies
from api.routers import (
    audit_logs,
    automation_scripts,
    dwh_permissions_management,
    health_check,
    management,
    metabase_permissions_management,
    salesforce,
)

description = """
Baku API helps you create, update and also trigger Baku pipelines.

If you have a question about a Baku API, the best place to ask is on
[#data-dwh-public](https://chat.google.com/room/AAAA14n6rC0?cls=7)
"""

default_tag_description = {
    "name": "Default",
}

tags_metadata = [
    automation_scripts.tag_description,
    management.tag_description,
    health_check.tag_description,
    default_tag_description,
]


app = FastAPI(
    title="[N26] Baku API 🚀",
    version="2.0",
    description=description,
    openapi_tags=tags_metadata,
)
app.include_router(automation_scripts.router, prefix="/automation")
app.include_router(audit_logs.router, prefix="/automation/v2")
app.include_router(management.router, prefix="/management")
app.include_router(dwh_permissions_management.router, prefix="/dwh_permissions_management")
app.include_router(metabase_permissions_management.router, prefix="/metabase_permissions_management")
app.include_router(health_check.router, prefix="/management")
app.include_router(salesforce.router, prefix="/automation/v2")


@app.get("/site_map", tags=[default_tag_description["name"]])
async def site_map():
    return [[route.path, route.name] for route in app.routes]


@app.get("/", response_class=responses.RedirectResponse, status_code=302, tags=[default_tag_description["name"]])
async def home():
    return "/docs"


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
