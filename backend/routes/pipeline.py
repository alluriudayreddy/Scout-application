"""Routes for Question Generation (Agent 3), Interviews (Agent 6), Evaluations (Agent 5), 
Email (Agent 4), and Scheduling (Agent 7)."""

import json
import logging
from datetime import datetime, timezone

from bson import ObjectId
from flask import Blueprint, jsonify, request

from agents.question_generator import QuestionGenerator
from agents.email_sender import EmailSender
from agents.answer_evaluator import AnswerEvaluator
from agents.ai_interview import AIInterviewer
from agents.scheduler import Scheduler
from database.collections import (
    candidates_collection,
    emails_collection,
    evaluations_collection,
    interviews_collection,
    jobs_collection,
    questions_collection,
    logs_collection,
)

logger = logging.getLogger(__name__)
pipeline_bp = Blueprint("pipeline", __name__)


# ── Agent 3: Question Generator ─────────────────────────────────────────────

@pipeline_bp.route("/api/questions/generate/<candidate_id>", methods=["POST"])
@pipeline_bp.route("/generate-questions/<candidate_id>", methods=["POST"])
def generate_questions(candidate_id: str):
    """Generate interview questions for a candidate."""
    candidate = candidates_collection.find_one({"_id": ObjectId(candidate_id)})
    if not candidate:
        return jsonify({"success": False, "error": "Candidate not found"}), 404

    job = jobs_collection.find_one({"_id": ObjectId(candidate["job_id"])})
    if not job:
        return jsonify({"success": False, "error": "Job not found"}), 404

    candidate["_id"] = str(candidate["_id"])
    job["_id"] = str(job["_id"])

    result = QuestionGenerator().generate(job_data=job, candidate_data=candidate)
    if not result.get("success"):
        return jsonify(result), 502

    # Store questions in MongoDB
    question_doc = {
        "candidate_id": candidate_id,
        "job_id": candidate["job_id"],
        "questions": result["data"],
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    insert = questions_collection.insert_one(question_doc)
    question_doc["_id"] = str(insert.inserted_id)

    return jsonify({"success": True, "data": question_doc}), 201


@pipeline_bp.route("/api/questions/<candidate_id>", methods=["GET"])
def get_questions(candidate_id: str):
    """Get generated questions for a candidate."""
    doc = questions_collection.find_one(
        {"candidate_id": candidate_id},
        sort=[("created_at", -1)],
    )
    if not doc:
        return jsonify({"success": False, "error": "No questions found"}), 404
    doc["_id"] = str(doc["_id"])
    return jsonify({"success": True, "data": doc})


# ── Agent 4: Email Sender ───────────────────────────────────────────────────

@pipeline_bp.route("/api/emails/send", methods=["POST"])
def send_email():
    """Generate and send a professional email."""
    data = request.get_json()
    if not data:
        return jsonify({"success": False, "error": "JSON body required"}), 400

    required = ["email_type", "to_email", "candidate_id", "job_id"]
    for field in required:
        if not data.get(field):
            return jsonify({"success": False, "error": f"{field} is required"}), 400

    candidate = candidates_collection.find_one({"_id": ObjectId(data["candidate_id"])})
    if not candidate:
        return jsonify({"success": False, "error": "Candidate not found"}), 404

    job = jobs_collection.find_one({"_id": ObjectId(data["job_id"])})
    if not job:
        return jsonify({"success": False, "error": "Job not found"}), 404

    candidate["_id"] = str(candidate["_id"])
    job["_id"] = str(job["_id"])

    result = EmailSender().generate_and_send(
        email_type=data["email_type"],
        to_email=data["to_email"],
        candidate_data=candidate,
        job_data=job,
        context=data.get("context", ""),
    )
    if not result.get("success"):
        return jsonify(result), 502

    # Store email record
    email_doc = {
        **result["data"],
        "candidate_id": data["candidate_id"],
        "job_id": data["job_id"],
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    insert = emails_collection.insert_one(email_doc)
    email_doc["_id"] = str(insert.inserted_id)

    return jsonify({"success": True, "data": email_doc}), 201


# ── Agent 5: Answer Evaluator ───────────────────────────────────────────────

@pipeline_bp.route("/api/evaluations/evaluate", methods=["POST"])
def evaluate_answers():
    """Evaluate interview answers and provide hiring recommendation."""
    data = request.get_json()
    if not data:
        return jsonify({"success": False, "error": "JSON body required"}), 400

    candidate_id = data.get("candidate_id")
    job_id = data.get("job_id")
    questions = data.get("questions", [])
    answers = data.get("answers", [])

    if not candidate_id or not job_id:
        return jsonify({"success": False, "error": "candidate_id and job_id required"}), 400
    if not questions or not answers:
        return jsonify({"success": False, "error": "questions and answers are required"}), 400

    candidate = candidates_collection.find_one({"_id": ObjectId(candidate_id)})
    if not candidate:
        return jsonify({"success": False, "error": "Candidate not found"}), 404

    job = jobs_collection.find_one({"_id": ObjectId(job_id)})
    if not job:
        return jsonify({"success": False, "error": "Job not found"}), 404

    candidate["_id"] = str(candidate["_id"])
    job["_id"] = str(job["_id"])

    result = AnswerEvaluator().evaluate(
        questions=questions,
        answers=answers,
        job_data=job,
        candidate_data=candidate,
    )
    if not result.get("success"):
        return jsonify(result), 502

    # Store evaluation
    eval_doc = {
        "candidate_id": candidate_id,
        "job_id": job_id,
        "evaluation": result["data"],
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    insert = evaluations_collection.insert_one(eval_doc)
    eval_doc["_id"] = str(insert.inserted_id)

    return jsonify({"success": True, "data": eval_doc}), 201


@pipeline_bp.route("/api/evaluations/<candidate_id>", methods=["GET"])
def get_evaluation(candidate_id: str):
    """Get evaluation for a candidate."""
    doc = evaluations_collection.find_one(
        {"candidate_id": candidate_id},
        sort=[("created_at", -1)],
    )
    if not doc:
        return jsonify({"success": False, "error": "No evaluation found"}), 404
    doc["_id"] = str(doc["_id"])
    return jsonify({"success": True, "data": doc})


# ── Agent 6: AI Interviewer ─────────────────────────────────────────────────

@pipeline_bp.route("/api/interviews/start", methods=["POST"])
def start_interview():
    """Start a new AI interview session."""
    data = request.get_json()
    if not data:
        return jsonify({"success": False, "error": "JSON body required"}), 400

    candidate_id = data.get("candidate_id")
    job_id = data.get("job_id")
    if not candidate_id or not job_id:
        return jsonify({"success": False, "error": "candidate_id and job_id required"}), 400

    candidate = candidates_collection.find_one({"_id": ObjectId(candidate_id)})
    if not candidate:
        return jsonify({"success": False, "error": "Candidate not found"}), 404

    job = jobs_collection.find_one({"_id": ObjectId(job_id)})
    if not job:
        return jsonify({"success": False, "error": "Job not found"}), 404

    # Get questions for this candidate
    q_doc = questions_collection.find_one(
        {"candidate_id": candidate_id},
        sort=[("created_at", -1)],
    )
    if not q_doc:
        return jsonify({"success": False, "error": "Generate questions first"}), 400

    # Flatten questions list
    q_data = q_doc.get("questions", {})
    all_questions = (
        q_data.get("technical", [])
        + q_data.get("problem_solving", [])
        + q_data.get("behavioral", [])
        + q_data.get("project", [])
    )
    if not all_questions:
        return jsonify({"success": False, "error": "No questions available"}), 400

    candidate["_id"] = str(candidate["_id"])
    job["_id"] = str(job["_id"])

    result = AIInterviewer().start_interview(
        candidate_data=candidate,
        job_data=job,
        questions=all_questions,
    )
    if not result.get("success"):
        return jsonify(result), 502

    # Store interview session in MongoDB
    interview_doc = {
        "session_id": result["data"]["session_id"],
        "candidate_id": candidate_id,
        "job_id": job_id,
        "questions": all_questions,
        "status": "in_progress",
        "started_at": datetime.now(timezone.utc).isoformat(),
    }
    insert = interviews_collection.insert_one(interview_doc)
    interview_doc["_id"] = str(insert.inserted_id)

    return jsonify({"success": True, "data": result["data"]}), 201


@pipeline_bp.route("/api/interviews/<session_id>/answer", methods=["POST"])
def submit_answer(session_id: str):
    """Submit an answer in an ongoing interview."""
    data = request.get_json()
    if not data or not data.get("answer"):
        return jsonify({"success": False, "error": "answer is required"}), 400

    result = AIInterviewer().process_answer(session_id, data["answer"])
    if not result.get("success"):
        return jsonify(result), 502

    # Update interview doc if complete
    if result["data"].get("interview_complete"):
        interviews_collection.update_one(
            {"session_id": session_id},
            {"$set": {
                "status": "completed",
                "completed_at": datetime.now(timezone.utc).isoformat(),
            }},
        )

    return jsonify(result)


@pipeline_bp.route("/api/interviews/<session_id>/transcript", methods=["GET"])
def get_transcript(session_id: str):
    """Get full interview transcript."""
    result = AIInterviewer().get_transcript(session_id)
    return jsonify(result)


# ── Agent 7: Scheduler ──────────────────────────────────────────────────────

@pipeline_bp.route("/api/scheduler/decide/<candidate_id>", methods=["POST"])
def schedule_decision(candidate_id: str):
    """Make a hiring decision for a candidate."""
    candidate = candidates_collection.find_one({"_id": ObjectId(candidate_id)})
    if not candidate:
        return jsonify({"success": False, "error": "Candidate not found"}), 404

    job = jobs_collection.find_one({"_id": ObjectId(candidate["job_id"])})
    if not job:
        return jsonify({"success": False, "error": "Job not found"}), 404

    eval_doc = evaluations_collection.find_one(
        {"candidate_id": candidate_id},
        sort=[("created_at", -1)],
    )
    if not eval_doc:
        return jsonify({"success": False, "error": "No evaluation found. Evaluate first."}), 400

    candidate["_id"] = str(candidate["_id"])
    job["_id"] = str(job["_id"])
    eval_doc["_id"] = str(eval_doc["_id"])

    result = Scheduler().decide(
        job_data=job,
        candidate_data=candidate,
        evaluation_data=eval_doc.get("evaluation", {}),
    )
    if not result.get("success"):
        return jsonify(result), 502

    # Update candidate status
    decision = result["data"]["decision"]
    candidates_collection.update_one(
        {"_id": ObjectId(candidate_id)},
        {"$set": {
            "status": decision,
            "scheduling_decision": result["data"],
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }},
    )

    # Log the decision
    logs_collection.insert_one({
        "action": "scheduling_decision",
        "agent": "scheduler",
        "candidate_id": candidate_id,
        "decision": decision,
        "details": result["data"],
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })

    # Auto-send notification email based on decision
    email_type_map = {
        "reject": "rejection",
        "hr_round": "hr_round",
        "technical_round": "technical_round",
    }
    email_type = email_type_map.get(decision)
    email_result = None
    if email_type and candidate.get("email"):
        try:
            email_result = EmailSender().generate_and_send(
                email_type=email_type,
                to_email=candidate["email"],
                candidate_data=candidate,
                job_data=job,
                context=f"Decision: {decision}. Reason: {result['data'].get('reason', '')}",
            )
            if email_result.get("success"):
                emails_collection.insert_one({
                    **email_result["data"],
                    "candidate_id": candidate_id,
                    "job_id": candidate["job_id"],
                    "created_at": datetime.now(timezone.utc).isoformat(),
                })
        except Exception as exc:
            logger.error("Auto-email after scheduling failed: %s", exc)

    return jsonify({
        "success": True,
        "data": {
            "decision": result["data"],
            "email_sent": email_result.get("success", False) if email_result else False,
        },
    })