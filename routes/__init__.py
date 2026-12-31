"""Register all route blueprints."""


def register_blueprints(app):
    from routes.main import bp as main_bp
    from routes.live import bp as live_bp
    from routes.odds import bp as odds_bp
    from routes.football import bp as football_bp
    from routes.analysis import bp as analysis_bp
    from routes.tickets import bp as tickets_bp
    from routes.bot import bp as bot_bp
    from routes.calendar_routes import bp as calendar_bp
    from routes.model import bp as model_bp
    from routes.props import bp as props_bp
    from routes.team_form import bp as team_form_bp
    from routes.stats import bp as stats_bp
    from routes.line_movement import bp as line_movement_bp
    from routes.learning import bp as learning_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(live_bp)
    app.register_blueprint(odds_bp)
    app.register_blueprint(football_bp)
    app.register_blueprint(analysis_bp)
    app.register_blueprint(tickets_bp)
    app.register_blueprint(bot_bp)
    app.register_blueprint(calendar_bp)
    app.register_blueprint(model_bp)
    app.register_blueprint(props_bp)
    app.register_blueprint(team_form_bp)
    app.register_blueprint(stats_bp)
    app.register_blueprint(line_movement_bp)
    app.register_blueprint(learning_bp)
