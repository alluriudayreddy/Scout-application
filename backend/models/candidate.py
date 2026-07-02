from dataclasses import dataclass, field
from typing import List


@dataclass
class Candidate:
    name: str
    email: str
    phone: str

    resume_text: str = ""

    match_score: int = 0

    matched_skills: List[str] = field(default_factory=list)
    missing_skills: List[str] = field(default_factory=list)

    recommendation: str = ""

    job_id: str = ""

    def to_dict(self):
        return {
            "name": self.name,
            "email": self.email,
            "phone": self.phone,
            "resume_text": self.resume_text,
            "match_score": self.match_score,
            "matched_skills": self.matched_skills,
            "missing_skills": self.missing_skills,
            "recommendation": self.recommendation,
            "job_id": self.job_id,
        }