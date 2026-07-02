from datetime import datetime, timezone
from typing import Any

from bson import ObjectId
from pymongo.errors import PyMongoError

from database.collections import jobs_collection


class JobServiceError(Exception):
    pass


class JobService:
    def create_job(
        self,
        parsed_jd: dict[str, Any],
        company_id: str,
        source_filename: str | None = None,
    ) -> dict[str, Any]:
        document = {
            **parsed_jd,
            "company_id": company_id,
            "candidates_count": 0,
            "source_filename": source_filename,
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc),
        }

        try:
            insert_result = jobs_collection.insert_one(document)
        except PyMongoError as exc:
            raise JobServiceError(f"MongoDB failed to save job: {exc}") from exc

        document["_id"] = insert_result.inserted_id
        return serialize_job(document)


def serialize_job(job: dict[str, Any]) -> dict[str, Any]:
    serialized = dict(job)

    if isinstance(serialized.get("_id"), ObjectId):
        serialized["_id"] = str(serialized["_id"])

    for field in ("created_at", "updated_at"):
        value = serialized.get(field)
        if isinstance(value, datetime):
            serialized[field] = value.isoformat()

    return serialized
