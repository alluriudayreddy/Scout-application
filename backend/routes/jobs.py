"""Routes for Job Description parsing (Agent 1)."""

import logging
import os
from pathlib import Path
from uuid import uuid4

from flask import Blueprint, jsonify, request
from werkzeug.utils import secure_filename

from agents.jd_parser import JDParser
from config import Config
from database.collections import jobs_collection
from services.job_service import JobService, JobServiceError
from utils.document_extractor import (
    DocumentExtractionError,
    SUPPORTED_DOCUMENT_EXTENSIONS,
    extract_text_from_file,
    normalize_raw_text,
)

logger = logging.getLogger(__name__)
jobs_bp = Blueprint("jobs", __name__)


@jobs_bp.route("/api/jobs", methods=["POST"])
@jobs_bp.route("/parse-jd", methods=["POST"])
def create_job_from_jd():
    """Parse a JD (file upload or raw text) and create a job record."""
    payload = _get_json_payload()
    company_id = _get_company_id(payload)
    if not company_id:
        return jsonify({"success": False, "error": "company_id is required"}), 400

    try:
        jd_text, source_filename = _get_jd_text(payload)
    except DocumentExtractionError as exc:
        return jsonify({"success": False, "error": str(exc)}), 400

    result = JDParser().parse(jd_text)
    if not result.get("success"):
        return jsonify(result), 502

    try:
        job = JobService().create_job(
            parsed_jd=result["data"],
            company_id=company_id,
            source_filename=source_filename,
        )
    except JobServiceError as exc:
        return jsonify({"success": False, "error": str(exc)}), 503

    return jsonify({"success": True, "data": job}), 201


@jobs_bp.route("/api/jobs", methods=["GET"])
def list_jobs():
    """List all jobs, optionally filtered by company_id."""
    company_id = request.args.get("company_id")
    query = {"company_id": company_id} if company_id else {}
    jobs = list(jobs_collection.find(query).sort("created_at", -1).limit(50))
    for job in jobs:
        job["_id"] = str(job["_id"])
    return jsonify({"success": True, "data": jobs})


@jobs_bp.route("/api/jobs/<job_id>", methods=["GET"])
def get_job(job_id):
    """Get a single job by ID."""
    from bson import ObjectId
    job = jobs_collection.find_one({"_id": ObjectId(job_id)})
    if not job:
        return jsonify({"success": False, "error": "Job not found"}), 404
    job["_id"] = str(job["_id"])
    return jsonify({"success": True, "data": job})


# ── Helpers ──────────────────────────────────────────────────────────────────

def _get_json_payload() -> dict:
    if not request.is_json:
        return {}
    try:
        payload = request.get_json(silent=True)
    except Exception:
        return {}
    return payload if isinstance(payload, dict) else {}


def _get_company_id(payload: dict) -> str:
    value = (
        request.headers.get("X-Company-Id")
        or request.form.get("company_id")
        or payload.get("company_id")
    )
    return str(value).strip() if value else ""


def _get_jd_text(payload: dict) -> tuple[str, str | None]:
    uploaded = request.files.get("file")
    if uploaded:
        return _extract_uploaded(uploaded)
    raw_text = request.form.get("jd_text") or payload.get("jd_text")
    return normalize_raw_text(raw_text), None


def _extract_uploaded(uploaded) -> tuple[str, str]:
    filename = secure_filename(uploaded.filename or "")
    if not filename:
        raise DocumentExtractionError("Uploaded file must have a filename")
    ext = Path(filename).suffix.lower()
    if ext not in SUPPORTED_DOCUMENT_EXTENSIONS:
        raise DocumentExtractionError("Unsupported format. Upload PDF, DOCX, or TXT.")
    upload_folder = Path(Config.UPLOAD_FOLDER)
    upload_folder.mkdir(parents=True, exist_ok=True)
    stored = upload_folder / f"{uuid4().hex}_{filename}"
    uploaded.save(stored)
    return extract_text_from_file(str(stored)), filename
