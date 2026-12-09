import os
import secrets
from dotenv import load_dotenv
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
ENV_FILE = APP_DIR / ".env"

load_dotenv(dotenv_path=ENV_FILE, override=True)

from dash import Dash, html
from flask import (
    Flask, has_request_context, redirect, render_template, request, session, url_for
)
from pymongo.errors import PyMongoError

from balance.callbacks import register_balance_insert_callbacks, register_balance_lookup_callbacks
from balance.layout import balance_insert_layout, balance_lookup_layout
from castcrew.callbacks import (
    register_castcrew_insert_callbacks, register_castcrew_update_callbacks
)
from castcrew.layout import castcrew_insert_layout, castcrew_update_layout
from committee.callbacks import (
    register_committee_insert_callbacks, register_committee_lookup_callbacks,
    register_committee_update_callbacks
)
from committee.layout import (
    committee_insert_layout, committee_lookup_layout, committee_update_layout
)
from database import (
    close_client, expire_clients, has_client, make_client, save_client,
)
from members.callbacks import (
    register_member_insert_callbacks,
    register_member_lookup_callbacks, register_member_search_callbacks
)
from members.layout import members_insert_layout, members_lookup_layout, members_search_layout
from newsletters.callbacks import (
    register_newsletters_lookup_callbacks, register_newsletters_insert_callbacks,
    register_newsletters_update_callbacks
)
from newsletters.layout import (
    newsletters_lookup_layout, newsletters_insert_layout, newsletters_update_layout
)
from people.callbacks import register_people_insert_callbacks, register_people_update_callbacks
from people.layout import people_insert_layout, people_update_layout
from productions.callbacks import (
    register_productions_insert_callbacks, register_productions_lookup_callbacks,
    register_productions_update_callbacks
)
from productions.layout import (
    productions_insert_layout, productions_lookup_layout, productions_update_layout
)
from transactions.callbacks import (
    register_transactions_insert_callbacks, register_transactions_lookup_callbacks,
    register_transactions_update_callbacks
)
from transactions.layout import (
    transactions_insert_layout, transactions_lookup_layout, transactions_update_layout
)

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "")

APP_TITLE = "Village Players Database Interface"

## New code to display the header on all pages, including Dash ones.
def display_role():
    if not has_request_context():
        return "Awaiting Connection"

    role_key = "debug_role" if app.debug else "role"
    return session.get(role_key, "Awaiting Connection")

## Defines the layout across all Dash pages.
def shared_dashboard_layout(content):
    role = display_role()
    page_content = [
        child for child in content
        if not (isinstance(child, html.H1) and child.children == APP_TITLE)
    ]
    header_children = [
        html.Strong(APP_TITLE),
        html.Span(f"Access level: {role}", className="role"),
    ]
    if role != "Awaiting Connection":
        header_children.append(
            html.Form(
                html.Button("Disconnect", className="secondary", type="submit"),
                action="/logout",
                method="post",
            )
        )
    ## Defines the footer also for all Dash pages.
    return html.Div([
        html.Header(header_children),
        html.Main(page_content),
        html.Footer([
            html.P(["© 2026 Christopher Hemmens",
            html.Img(
                src="https://drive.google.com/thumbnail?id=1avcgzN3tllKY35SZXP_oIjC13x7Y_kmq",
                alt="Village Players Logo",
                width="100",
                style={"float": "right"}
            )
        ]),
            html.P(
                "This app and the associated database were designed and developed "
                "by Christopher Hemmens with support from Sorcha Walsh"
            ),
        ]),
    ],className="app-layout")


@app.before_request
def validate_database_session():
    expire_clients()
    db_session_id = session.get("db_session_id")
    if db_session_id and not has_client(db_session_id):
        session.clear()
        if request.endpoint not in {"login", "public_login", "debug_login", "logout"}:
            return redirect(url_for("login", expired=1))


dashboards = {}
for route in [
    'members/lookup', 'members/search', 'members/insert',
    'productions/lookup', 'productions/insert', 'productions/update',
    'committee/lookup', 'committee/insert', 'committee/update',
    'newsletters/lookup', 'newsletters/insert', 'newsletters/update',
    'castcrew/insert', 'castcrew/update',
    'people/insert', 'people/update',
    'balance/lookup', 'balance/insert',
    'transactions/lookup', 'transactions/insert', 'transactions/update',
]:
    dashboards[route] = Dash(
        __name__ + '_' + route.replace('/', '_'),
        server=app,
        url_base_pathname=f"/{route}/",
        suppress_callback_exceptions=True,
        external_stylesheets=[
        "/static/bootstrap.css",
        "/static/app.css",
        ]
    )


@app.route("/set-debug-role", methods=["POST"])
def set_debug_role():
    if not app.debug:
        return "Not available", 404

    role = request.form.get("role", "Public")

    if role not in {"Public", "Committee", "Treasurer"}:
        role = "Awaiting Connection"

    session["role"] = role

    return redirect(url_for("index"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        error = (
            "Your session expired or was reset. Please sign in again."
            if request.args.get("expired") == "1"
            else None
        )
        return render_template("login.html", error=error, role=display_role())

    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")

    if not username or not password:
        username = os.getenv("USERNAME", "")
        password = os.getenv("PASSWORD", "")

    try:
        client = make_client(username, password)
    except PyMongoError:
        return render_template(
            "login.html",
            error="Database connection unavailable.",
            role=display_role(),
        ), 503

    # Replace any previous login/session state.
    old_id = session.pop("db_session_id", None)
    if old_id:
        close_client(old_id)

    # Rotate the Flask session identifier to reduce session-fixation risk.
    session.clear()
    db_session_id = secrets.token_urlsafe(32)

    save_client(db_session_id, client)
    session["db_session_id"] = db_session_id

    users = client.myDatabase.dbusers
    user = users.find_one({'username': username})
    if user is None or user.get('role', 'Public') == 'Public':
        session["username"] = None
        session["role"] = "Public"

    elif user.get('role', 'Public') in {'Committee', 'Treasurer'}:
        session["username"] = username
        session["role"] = user['role']

    else:
        raise

    return redirect(url_for("index"))


@app.route("/public-login", methods=["POST"])
def public_login():
    username = os.getenv("USERNAME", "")
    password = os.getenv("PASSWORD", "")

    try:
        client = make_client(username, password)
    except PyMongoError:
        return redirect(
            url_for("index"), error="Database connection unavailable."
        ), 503

    # Replace any previous login/session state.
    old_id = session.pop("db_session_id", None)
    if old_id:
        close_client(old_id)

    # Rotate the Flask session identifier to reduce session-fixation risk.
    session.clear()
    db_session_id = secrets.token_urlsafe(32)

    save_client(db_session_id, client)
    session["role"] = "Public"
    session["db_session_id"] = db_session_id

    return redirect(url_for("index"))


@app.route("/debug-login", methods=["POST"])
def debug_login():
    username = os.getenv("USERNAME_ADMIN", "")
    password = os.getenv("PASSWORD_ADMIN", "")

    try:
        client = make_client(username, password)
    except PyMongoError:
        print("Error: Database connection unavailable.")
        return redirect(url_for("index"))

    # Replace any previous login/session state.
    old_id = session.pop("db_session_id", None)
    if old_id:
        close_client(old_id)

    # Rotate the Flask session identifier to reduce session-fixation risk.
    session.clear()
    db_session_id = secrets.token_urlsafe(32)

    save_client(db_session_id, client)
    session["debug_role"] = "Public"
    session["db_session_id"] = db_session_id

    return redirect(url_for("index"))


@app.route("/")
def index():
    if 'role' not in session.keys():
        session["role"] = "Awaiting Connection"
    else:
        session["debug_role"] = session["role"]

    if 'debug_role' not in session.keys():
        session["debug_role"] = "Awaiting Connection"

    role = session["debug_role"] if app.debug else session["role"]

    return render_template("index.html", role=role)


@app.route("/logout", methods=["POST"])
def logout():
    db_session_id = session.pop("db_session_id", None)

    if db_session_id:
        close_client(db_session_id)

    session.clear()
    return redirect(url_for("index"))


dashboards['members/lookup'].layout = members_lookup_layout
register_member_lookup_callbacks(dashboards['members/lookup'], app)
dashboards['members/search'].layout = members_search_layout
register_member_search_callbacks(dashboards['members/search'])
dashboards['members/insert'].layout = members_insert_layout
register_member_insert_callbacks(dashboards['members/insert'], app)
dashboards['productions/lookup'].layout = productions_lookup_layout
register_productions_lookup_callbacks(dashboards['productions/lookup'], app)
dashboards['productions/insert'].layout = productions_insert_layout
register_productions_insert_callbacks(dashboards['productions/insert'], app)
dashboards['productions/update'].layout = productions_update_layout
register_productions_update_callbacks(dashboards['productions/update'], app)
dashboards['committee/lookup'].layout = committee_lookup_layout
register_committee_lookup_callbacks(dashboards['committee/lookup'], app)
dashboards['committee/insert'].layout = committee_insert_layout
register_committee_insert_callbacks(dashboards['committee/insert'], app)
dashboards['committee/update'].layout = committee_update_layout
register_committee_update_callbacks(dashboards['committee/update'], app)
dashboards['newsletters/lookup'].layout = newsletters_lookup_layout
register_newsletters_lookup_callbacks(dashboards['newsletters/lookup'], app)
dashboards['newsletters/insert'].layout = newsletters_insert_layout
register_newsletters_insert_callbacks(dashboards['newsletters/insert'], app)
dashboards['newsletters/update'].layout = newsletters_update_layout
register_newsletters_update_callbacks(dashboards['newsletters/update'], app)
dashboards['castcrew/insert'].layout = castcrew_insert_layout
register_castcrew_insert_callbacks(dashboards['castcrew/insert'], app)
dashboards['castcrew/update'].layout = castcrew_update_layout
register_castcrew_update_callbacks(dashboards['castcrew/update'], app)
dashboards['people/insert'].layout = people_insert_layout
register_people_insert_callbacks(dashboards['people/insert'], app)
dashboards['people/update'].layout = people_update_layout
register_people_update_callbacks(dashboards['people/update'], app)
dashboards['balance/lookup'].layout = balance_lookup_layout
register_balance_lookup_callbacks(dashboards['balance/lookup'], app)
dashboards['balance/insert'].layout = balance_insert_layout
register_balance_insert_callbacks(dashboards['balance/insert'], app)
dashboards['transactions/insert'].layout = transactions_insert_layout
register_transactions_insert_callbacks(dashboards['transactions/insert'], app)
dashboards['transactions/lookup'].layout = transactions_lookup_layout
register_transactions_lookup_callbacks(dashboards['transactions/lookup'], app)
dashboards['transactions/update'].layout = transactions_update_layout
register_transactions_update_callbacks(dashboards['transactions/update'], app)

for dashboard in dashboards.values():
    content = dashboard.layout
    dashboard.layout = lambda content=content: shared_dashboard_layout(content)

if __name__ == "__main__":
    # app.run(host="127.0.0.1", port=int(os.environ.get("PORT", "5000")), debug=False)
    app.run(debug=True)
