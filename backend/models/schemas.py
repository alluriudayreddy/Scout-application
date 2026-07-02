"""Pydantic schemas for all HireFlow AI agents and data models."""

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


# ── Agent 1: JD Parser ──────────────────────────────────────────────────────

class JDParserOutput(BaseModel):
    job_title: str = Field(description="The job title or role name")
    company: str = Field(description="Hiring company name, or Unknown if missing")
    experience_required: str = Field(description="Required experience range")
    education: str = Field(description="Education requirement, or Not specified")
    required_skills: list[str] = Field(description="Required technical and role skills")
    responsibilities: list[str] = Field(description="Main job responsibilities")
    role_level: str = Field(description="junior, mid, senior, lead, or not_specified")


# ── Agent 2: Resume Screener ────────────────────────────────────────────────

class ResumeScreenerOutput(BaseModel):
    candidate_name: str = Field(description="Full name of the candidate")
    email: str = Field(default="", description="Candidate email if found in resume")
    match_score: int = Field(ge=0, le=100, description="Match percentage 0-100")
    matched_skills: list[str] = Field(description="Skills that match the JD")
    missing_skills: list[str] = Field(description="Required skills missing from resume")
    recommendation: str = Field(description="Hire recommendation: strong_yes, yes, maybe, no")


# ── Agent 3: Question Generator ─────────────────────────────────────────────

class QuestionGeneratorOutput(BaseModel):
    technical: list[str] = Field(min_length=3, max_length=3, description="3 technical questions")
    problem_solving: list[str] = Field(min_length=2, max_length=2, description="2 problem solving questions")
    behavioral: list[str] = Field(min_length=2, max_length=2, description="2 behavioral questions")
    project: list[str] = Field(min_length=1, max_length=1, description="1 project discussion question")


# ── Agent 4: Email Sender ───────────────────────────────────────────────────

class EmailGeneratorOutput(BaseModel):
    subject: str = Field(description="Professional email subject line")
    html_body: str = Field(description="Complete HTML email body with inline styles")


# ── Agent 5: Answer Evaluator ───────────────────────────────────────────────

class QuestionScore(BaseModel):
    question: str = Field(description="The interview question")
    answer_summary: str = Field(description="Brief summary of the answer")
    score: int = Field(ge=0, le=10, description="Score out of 10")
    feedback: str = Field(description="Specific feedback for this answer")


class AnswerEvaluatorOutput(BaseModel):
    scores: list[QuestionScore] = Field(description="Score for each question-answer pair")
    overall_score: float = Field(ge=0, le=10, description="Overall score out of 10")
    technical_score: float = Field(ge=0, le=10, description="Technical competency score")
    communication_score: float = Field(ge=0, le=10, description="Communication clarity score")
    problem_solving_score: float = Field(ge=0, le=10, description="Problem solving ability score")
    hiring_recommendation: str = Field(description="strong_hire, hire, maybe, no_hire")
    strengths: list[str] = Field(description="Candidate strengths observed")
    weaknesses: list[str] = Field(description="Areas for improvement")
    summary: str = Field(description="Overall evaluation summary paragraph")


# ── Agent 6: AI Interviewer ─────────────────────────────────────────────────

class InterviewResponse(BaseModel):
    interviewer_message: str = Field(description="The interviewer's spoken response")
    is_follow_up: bool = Field(default=False, description="Whether this is a follow-up question")
    current_question_index: int = Field(description="Index of the current question being asked")
    interview_complete: bool = Field(default=False, description="Whether all questions have been asked")


# ── Agent 7: Scheduler ──────────────────────────────────────────────────────

class SchedulerOutput(BaseModel):
    decision: str = Field(description="reject, hr_round, or technical_round")
    reason: str = Field(description="Detailed reason for the decision")
    priority: str = Field(default="medium", description="low, medium, or high")
    next_steps: list[str] = Field(description="Recommended next actions")
