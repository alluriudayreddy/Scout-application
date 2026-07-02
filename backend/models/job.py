import os

from flask import Blueprint, request, jsonify
from agents.jd_parser import JDParser

jobs_bp = Blueprint("jobs", __name__)

UPLOAD_FOLDER = "uploads"

os.makedirs(UPLOAD_FOLDER, exist_ok=True)


@jobs_bp.route("/parse-jd", methods=["POST"])
def parse_jd():

    if "file" not in request.files:
        return jsonify({"error": "No file uploaded"}), 400

    file = request.files["file"]

    filepath = os.path.join(UPLOAD_FOLDER, file.filename)

    file.save(filepath)

    parser = JDParser()

    result = parser.parse(filepath)

    return jsonify(result)