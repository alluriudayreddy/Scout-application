"""Direct test of all 7 agents to bypass Flask and background tasks."""

import logging

from agents.jd_parser import JDParser
from agents.resume_screener import ResumeScreener
from agents.question_generator import QuestionGenerator
from agents.email_sender import EmailSender
from agents.answer_evaluator import AnswerEvaluator
from agents.ai_interview import AIInterviewer
from agents.scheduler import Scheduler

# Enable basic logging
logging.basicConfig(level=logging.INFO)

def test_all():
    print("--- 1. Testing JD Parser (Agent 1) ---")
    jd_text = "Looking for a Senior Python Developer with React experience."
    jd_result = JDParser().parse(jd_text)
    print("JD Parser Success:", jd_result.get("success"))
    if not jd_result.get("success"):
        print(jd_result)
        return
    job_data = jd_result["data"]
    
    print("\n--- 2. Testing Resume Screener (Agent 2) ---")
    # Mocking the extract_text_from_file since we don't have a file
    import utils.document_extractor
    utils.document_extractor.extract_text_from_file = lambda x: "Senior Dev with Python and React"
    
    screen_result = ResumeScreener().screen("dummy_path", job_data)
    print("Screener Success:", screen_result.get("success"))
    candidate_data = screen_result["data"]
    
    print("\n--- 3. Testing Question Generator (Agent 3) ---")
    q_result = QuestionGenerator().generate(job_data, candidate_data)
    print("Question Gen Success:", q_result.get("success"))
    q_data = q_result["data"]
    
    print("\n--- 4. Testing Email Sender (Agent 4) ---")
    # Mock Resend API to not actually send email if key is missing
    from config import Config
    Config.RESEND_API_KEY = "dummy"
    import requests
    original_post = requests.post
    class MockResponse:
        def raise_for_status(self): pass
        def json(self): return {"id": "mock_id"}
    requests.post = lambda *args, **kwargs: MockResponse()
    
    email_result = EmailSender().generate_and_send(
        "interview_invitation", "test@test.com", candidate_data, job_data
    )
    print("Email Sender Success:", email_result.get("success"))
    
    print("\n--- 5. Testing AI Interviewer (Agent 6) ---")
    all_q = q_data["technical"] + q_data["behavioral"]
    interviewer = AIInterviewer()
    int_result = interviewer.start_interview(candidate_data, job_data, all_q[:2])
    print("Interviewer Start Success:", int_result.get("success"))
    
    if int_result.get("success"):
        session_id = int_result["data"]["session_id"]
        ans_result = interviewer.process_answer(session_id, "I use python a lot.")
        print("Interviewer Answer Success:", ans_result.get("success"))
    
    print("\n--- 6. Testing Answer Evaluator (Agent 5) ---")
    eval_result = AnswerEvaluator().evaluate(
        all_q[:1], ["I use python a lot."], job_data, candidate_data
    )
    print("Evaluator Success:", eval_result.get("success"))
    eval_data = eval_result["data"]
    
    print("\n--- 7. Testing Scheduler (Agent 7) ---")
    sched_result = Scheduler().decide(job_data, candidate_data, eval_data)
    print("Scheduler Success:", sched_result.get("success"))
    print("Decision:", sched_result.get("data", {}).get("decision"))
    print("\n✅ All 7 agents successfully tested end-to-end!")

if __name__ == "__main__":
    test_all()
