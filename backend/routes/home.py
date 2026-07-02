from flask import Blueprint

home_bp = Blueprint("home", __name__)

@home_bp.route("/")
def home():
    return "Scout Backend Running!"


@home_bp.route("/api/health")
def health():
    return {"success": True, "status": "healthy", "service": "HireFlow AI Backend"}
