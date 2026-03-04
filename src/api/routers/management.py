# Python Standard Library
import pathlib
import tempfile
from traceback import format_exception
from typing import Annotated

# Third Party Dependencies
from fastapi import APIRouter, Depends, Form, HTTPException, Query, status
from fastapi.responses import JSONResponse

# Baku Dependencies
from api import tasks
from api.logger import get_logger
from api.routers.utils.dependencies import get_requester_email
from api.tasks import is_path_excluded

logger = get_logger("api")

tag_description = {
    "name": "Management",
}

router = APIRouter(tags=[tag_description["name"]])


@router.get("/fetch_table_dependencies", status_code=status.HTTP_200_OK)
async def fetch_table_dependencies(
    schema: Annotated[str, Query(pattern="^[0-9a-z_#]+$")],
    table: Annotated[str, Query(pattern="^[0-9a-z_#]+$")],
):
    """
    This method allows to check if there are any dependencies between provided table and
    other objects like tables, views, triggers, baku1 pipeliens, metabase dashboards and files in GitHup repo.
    """

    table_dependencies = tasks.fetch_table_dependencies(schema, table)
    return JSONResponse(status_code=200, content=table_dependencies)


@router.post("/schedule_pipeline", status_code=status.HTTP_201_CREATED)
async def schedule_pipeline(
    requester_email: str = Depends(get_requester_email),
    pipeline_name: str = Form(
        ...,
        description="Baku pipeline name (e.g. **MyFavoriteBakuPipeline**)",
    ),
    run_after_in_minutes: int | None = Form(
        default=0,
        description=(
            "This parameter allows you to postpone the pipeline "
            "launch for a specified period of time (in minutes e.g. 30)"
        ),
        le=48 * 60,  # 2 days max
    ),
):
    """
    This method allows to trigger Baku pipeline manually
    """

    try:
        logger.info(f"Trigger request for {pipeline_name} has been sent by {requester_email}")
        pipeline_path = tasks.get_pipeline_path_by_name(pipeline_name)
    except FileNotFoundError:
        # update git repo and search again once
        try:
            with tempfile.TemporaryDirectory(prefix="api_temp_") as repo_dir:
                github_creds = tasks.get_github_credentials()
                tasks.clone_github_repo("baku", github_creds, repo_dir)
                pipeline_path = tasks.get_pipeline_path_by_name(
                    pipeline_name,
                    pipelines_location=[
                        str(p) for p in pathlib.Path(repo_dir).glob("**/pipelines") if "tests" not in str(p)
                    ][0],
                )
        except FileNotFoundError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=f"Error: pipeline '{pipeline_name}' not found"
            ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=format_exception(Exception, exc, exc.__traceback__),
        ) from exc

    if is_path_excluded(pipeline_path, current_user=requester_email):
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content=f"Action denied for {requester_email}. Please contact DWH team for more information",
        )

    tasks.add_pipeline_to_execution_queue(
        pipeline_path=pipeline_path,
        created_by=requester_email,
        run_after_in_minutes=run_after_in_minutes,
    )

    return JSONResponse(
        status_code=status.HTTP_201_CREATED,
        content=(
            f"{pipeline_name} is added to the execution queue."
            + (f" Pipeline run will take place in {run_after_in_minutes} minutes" if run_after_in_minutes else "")
        ),
    )
