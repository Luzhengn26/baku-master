# Python Standard Library
import argparse
import os
import sys

# Third Party Dependencies
import flask_login
import graph
from config_helper import Config, read_config
from flask import Flask, flash, jsonify, redirect, render_template, request, url_for
from logger import get_logger
from render_jobs import JobRenderer
from user import BakuUser

app = Flask(__name__)

login_manager = flask_login.LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"

USERS = {}


@login_manager.user_loader
def user_loader(email):
    return USERS.get(email)


APP_CONFIG = None
PIPELINE_CONFIGS = None
APP_VERSION = "0.1-dev"


@app.route("/login", methods=["GET", "POST"])
def login():
    logger.info("/login request", extra={"action": "VIEW_LOGIN"})
    env = {
        "GOOGLE_CLIENT_ID": APP_CONFIG.get("GOOGLE_CLIENT_ID"),
        "region": APP_CONFIG["region"],
        "environment": APP_CONFIG["environment"],
    }

    if request.method == "GET":
        return render_template("login.jinja2", **env)
    elif request.method == "POST":
        logger.info("Trying to log in", extra={"action": "LOGIN_ATTEMPT"})
        # try to validate the Google id_token, and create a session
        # for the user if successful.
        id_token = request.form.get("id_token")
        user = BakuUser(id_token, APP_CONFIG.get("GOOGLE_CLIENT_ID"))

        if user.is_authenticated:
            USERS[user.email] = user
            flask_login.login_user(user)
            logger.info("Authentication successfull", extra={"action": "LOGIN_SUCCESS"})
            return jsonify({"next": url_for("catalog_page")})
        else:
            logger.info("Authentication failed", extra={"action": "LOGIN_FAILED"})
            flash("Login failed")
            return jsonify({"next": url_for("logout")})

    # Wrong request, redirect to logout.
    logger.warn("Invalid login request", extra={"action": "INVALID_LOGIN_REQUEST"})
    return redirect(url_for("logout"))


@app.route("/logout")
def logout():
    logger.info("/logout request", extra={"action": "ViewLogout"})

    flask_login.logout_user()
    env = {
        "GOOGLE_CLIENT_ID": APP_CONFIG.get("GOOGLE_CLIENT_ID"),
        "region": APP_CONFIG["region"],
        "environment": APP_CONFIG["environment"],
    }
    return render_template("logout.jinja2", **env)


@app.route("/")
@flask_login.login_required
def catalog_page():
    logger.info("/ request", extra={"action": "VIEW_CATALOG"})
    tags = request.args.getlist("tags")
    env = {
        "region": APP_CONFIG["region"],
        "environment": APP_CONFIG["environment"],
        "pipelines": PIPELINE_CONFIGS.get_all_pipelines(tags),
        "messages": PIPELINE_CONFIGS.messages,
    }
    return render_template("catalog.jinja2", **env)


@app.route("/pipeline/<pipeline_name>/")
@flask_login.login_required
def pipeline_page(pipeline_name):
    logger.info(f"/pipeline/{pipeline_name} request", extra={"action": "VIEW_PIPELINE"})
    config = PIPELINE_CONFIGS.get_pipeline(pipeline_name)

    # Build URL's for the jobs, used by the rendering.
    for job in config["jobs"]:
        config["jobs"][job]["url"] = url_for("job_page", pipeline_name=pipeline_name, job_name=job)

    env = {
        "region": APP_CONFIG["region"],
        "environment": APP_CONFIG["environment"],
        "pipeline": config,
        "graph": graph.render_svg(config),
        "messages": PIPELINE_CONFIGS.messages[config["name"]],
    }
    return render_template("pipeline.jinja2", **env)


@app.route("/pipeline/<pipeline_name>/job/<job_name>/")
@flask_login.login_required
def job_page(pipeline_name, job_name):
    logger.info(f"/pipeline/{pipeline_name}/job/{job_name} request", extra={"action": "VIEW_PIPELINE_JOB"})

    pipeline_config = PIPELINE_CONFIGS.get_pipeline(pipeline_name)
    job_data = JobRenderer(APP_CONFIG, pipeline_config, job_name).render_job()

    env = {
        "config": pipeline_config,
        "region": APP_CONFIG["region"],
        "environment": APP_CONFIG["environment"],
        "pipeline_name": pipeline_name,
        "job_name": job_name,
        "job_data": job_data,
    }
    return render_template("job.jinja2", **env)


def get_local_credentials(metadata_db):
    """Local dev mode only."""
    login = f"{metadata_db['user']}:{metadata_db['password']}"
    url = f"{metadata_db['host']}:{metadata_db['port']}"
    db = f"{metadata_db['database']}"
    metadata_dsn = f"postgresql://{login}@{url}/{db}?sslmode=require"
    os.environ["BAKU_METADATA_DB_DSN"] = metadata_dsn


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--credentials", required=False)
    args = parser.parse_args()

    try:
        APP_CONFIG = read_config(args.config)
    except Exception as err:
        print(f"ERROR: could not read the application config: {err}")
        sys.exit(1)
    logger = get_logger(APP_CONFIG["region"], APP_CONFIG["environment"], flask_login.current_user, APP_VERSION)
    # If developing locally, read credentials from the config.
    if APP_CONFIG["dev_mode"]:
        try:
            local_creds = read_config(args.credentials)
        except Exception as err:
            print(f"ERROR: could not read local credentials for dev mode: {err}")
            sys.exit(1)
        get_local_credentials(local_creds["metadata_db"])
        app.secret_key = local_creds["flask"]["secret_key"]

    # Don't cache static files in debug mode.
    if APP_CONFIG["debug"]:

        @app.after_request
        def after_request(response):
            response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate, max-age=0"
            response.headers["Expires"] = 0
            response.headers["Pragma"] = "no-cache"
            return response

    PIPELINE_CONFIGS = Config(APP_CONFIG, logger)

    app.run(debug=APP_CONFIG.get("debug", False), host="0.0.0.0")
