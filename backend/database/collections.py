"""All MongoDB collection references and index setup."""

from database.mongodb import db

companies_collection = db["companies"]
jobs_collection = db["jobs"]
candidates_collection = db["candidates"]
questions_collection = db["questions"]
emails_collection = db["emails"]
interviews_collection = db["interviews"]
evaluations_collection = db["evaluations"]
logs_collection = db["logs"]


def ensure_indexes() -> None:
    """Create indexes for all collections."""
    jobs_collection.create_index("company_id")
    candidates_collection.create_index("job_id")
    candidates_collection.create_index([("company_id", 1), ("job_id", 1)])
    companies_collection.create_index("email", unique=True)
    questions_collection.create_index("candidate_id")
    questions_collection.create_index("job_id")
    emails_collection.create_index("candidate_id")
    interviews_collection.create_index("candidate_id")
    interviews_collection.create_index("job_id")
    evaluations_collection.create_index("candidate_id")
    logs_collection.create_index("timestamp")
