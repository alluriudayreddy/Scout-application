"""Routes for Resume Screening (Agent 2) and candidate management."""

import logging
import os
from pathlib import Path
from uuid import uuid4

from bson import ObjectId
from flask import Blueprint, jsonify, request
from werkzeug.utils import secure_filename

from agents.resume_screener import ResumeScreener
from config import Config
from database.collections import candidates_collection, jobs_collection

logger = logging.getLogger(__name__)
candidates_bp = Blueprint("candidates", __name__)


@candidates_bp.route("/api/candidates/screen/<job_id>", methods=["POST"])
@candidates_bp.route("/screen-resume/<job_id>", methods=["POST"])
def screen_resume(job_id: str):
    """Screen a resume against a job. Accepts file upload."""
    if "file" not in request.files:
        return jsonify({"success": False, "error": "No resume file uploaded"}), 400

    uploaded = request.files["file"]
    filename = secure_filename(uploaded.filename or "")
    if not filename:
        return jsonify({"success": False, "error": "File must have a name"}), 400

    # Save the resume
    upload_folder = Path(Config.UPLOAD_FOLDER)
    upload_folder.mkdir(parents=True, exist_ok=True)
    stored_path = upload_folder / f"{uuid4().hex}_{filename}"
    uploaded.save(stored_path)

    # Get the job data
    job = jobs_collection.find_one({"_id": ObjectId(job_id)})
    if not job:
        return jsonify({"success": False, "error": "Job not found"}), 404
    job["_id"] = str(job["_id"])

    # Screen the resume
    result = ResumeScreener().screen(str(stored_path), job)
    if not result.get("success"):
        return jsonify(result), 502

    # Store candidate in MongoDB
    candidate_doc = {
        **result["data"],
        "job_id": job_id,
        "company_id": job.get("company_id", ""),
        "resume_path": str(stored_path),
        "status": "screened",
    }
    insert = candidates_collection.insert_one(candidate_doc)
    candidate_doc["_id"] = str(insert.inserted_id)

    return jsonify({"success": True, "data": candidate_doc}), 201


@candidates_bp.route("/api/candidates", methods=["GET"])
def list_candidates():
    """List candidates, optionally by job_id."""
    job_id = request.args.get("job_id")
    query = {"job_id": job_id} if job_id else {}
    candidates = list(candidates_collection.find(query).sort("match_score", -1).limit(100))
    for c in candidates:
        c["_id"] = str(c["_id"])
    return jsonify({"success": True, "data": candidates})


@candidates_bp.route("/api/candidates/<candidate_id>", methods=["GET"])
def get_candidate(candidate_id: str):
    """Get a single candidate by ID."""
    candidate = candidates_collection.find_one({"_id": ObjectId(candidate_id)})
    if not candidate:
        return jsonify({"success": False, "error": "Candidate not found"}), 404
    candidate["_id"] = str(candidate["_id"])
    return jsonify({"success": True, "data": candidate})