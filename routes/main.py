"""Main routes — index, health, usage."""
from flask import Blueprint, jsonify, render_template
from services.cache import api_usage

bp = Blueprint('main', __name__)


@bp.route("/")
def index():
    return render_template("index.html")


@bp.route("/api/health")
def health():
    return jsonify({"status": "ok", "version": "6.0.0", "name": "BetIQ MX API"})


@bp.route("/api/usage")
def get_usage():
    return jsonify(api_usage)
