"""Legacy division routes are intentionally retired."""
from flask import Blueprint, abort

bp = Blueprint("vanman_divisions", __name__)
DIVISIONS = {}

def register(app, helpers):
    @bp.get("/divisions")
    @bp.get("/divisions/<slug>")
    @bp.get("/divisions/<slug>/branches/<branch_slug>")
    @bp.get("/app/divisions/<slug>")
    @bp.get("/app/divisions/<slug>/branches/<branch_slug>")
    def retired_division_routes(**kwargs):
        abort(404)

    app.register_blueprint(bp)
