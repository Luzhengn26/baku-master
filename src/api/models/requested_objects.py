# Python Standard Library
import re

# Third Party Dependencies
from pydantic import BaseModel, field_validator


class RequestedObjects(BaseModel):
    requested_objects: list[str] = ["etl_reporting.your_requested_object"]

    @field_validator("requested_objects", mode="before")
    @classmethod
    def ensure_list(cls, requested_objects: list[str]) -> list[str]:
        try:
            pattern = r"^[a-zA-Z][a-zA-Z0-9_]{0,126}\.[a-zA-Z][a-zA-Z0-9_]{0,126}$"  # i.e. schema_name.table_name
            object_names = [
                object_name.strip()
                for requested_object in requested_objects
                for object_name in re.split(r"[,\n]", requested_object)
                if object_name
            ]
            for object_name in object_names:
                if not re.match(pattern, object_name):
                    raise ValueError(
                        f"{requested_objects} does not follow the conventions for objects in redshift,"
                        " i.e. schema.object.\nIf you have given in input a list of objects,"
                        " make sure that they are comma or new line separated!"
                    )
            return object_names
        except Exception as ex:
            raise ValueError(
                f"{requested_objects} does not follow the conventions for objects in redshift, "
                "i.e. schema.object.\nIf you have given in input a list of objects, "
                "make sure that they are comma or new line separated!"
            ) from ex
