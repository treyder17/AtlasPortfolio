# main.py
import json
import os
import re
import secrets
import sqlite3
import uuid
from contextlib import closing
from http.client import HTTPException
from pathlib import Path
from urllib.parse import quote, urlsplit
from urllib.request import urlopen

from flask import Flask, Response, abort, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename
from project_store import PROJECT_SELECT, create_tables, library_projects

app = Flask(__name__)
DB_PATH = Path(__file__).with_name("portfolios.db")
UPLOAD_DIR = Path(app.static_folder) / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)
app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
COVERS = {"orbit": "Орбита", "wave": "Волна", "mosaic": "Мозаика"}
DEFAULT_COVER = "orbit"
STAGES = {"building": "В работе", "released": "Готово", "experiment": "Эксперимент"}
app.jinja_env.globals["stages"] = STAGES
STARTERS = {
    "code": ("Код", "orbit", "Python", "Какую задачу решает проект? Что уже можно попробовать?"),
    "art": ("Арт", "wave", "Иллюстрация", "С чего началась работа? Какие материалы или техники ты использовал?"),
    "music": ("Музыка", "mosaic", "Музыка", "Как родилась идея трека? Где его можно послушать?"),
    "pixel": ("Пиксель-арт", "wave", "Пиксель-арт", "Что изображено на твоей обложке? Как появилась идея?"),
}


def selected_cover(value):
    return value if value in COVERS else DEFAULT_COVER


@app.template_global()
def split_skills(value):
    return [skill.strip() for skill in (value or "").split(",") if skill.strip()]


def connect():
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


def erstelle_datenbank():
    with closing(sqlite3.connect(DB_PATH)) as verbindung:
        verbindung.execute("BEGIN IMMEDIATE")
        verbindung.execute("""
            CREATE TABLE IF NOT EXISTS portfolio (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                uuid TEXT NOT NULL UNIQUE,
                name TEXT NOT NULL,
                bio TEXT,
                github TEXT,
                telegram TEXT,
                avatar TEXT,
                skills TEXT,
                cover TEXT NOT NULL DEFAULT 'orbit'
            )
        """)
        columns = {row[1] for row in verbindung.execute("PRAGMA table_info(portfolio)")}
        if "cover" not in columns:
            verbindung.execute("ALTER TABLE portfolio ADD COLUMN cover TEXT NOT NULL DEFAULT 'orbit'")
        verbindung.execute("""
            CREATE TABLE IF NOT EXISTS account (
                id INTEGER PRIMARY KEY, username TEXT NOT NULL, login_name TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL
            )
        """)
        if "owner_id" not in columns:
            verbindung.execute("ALTER TABLE portfolio ADD COLUMN owner_id INTEGER REFERENCES account(id)")
        verbindung.execute("""
            CREATE TABLE IF NOT EXISTS subscription (
                account_id INTEGER NOT NULL REFERENCES account(id),
                portfolio_id INTEGER NOT NULL REFERENCES portfolio(id),
                PRIMARY KEY (account_id, portfolio_id)
            )
        """)
        verbindung.execute("CREATE TABLE IF NOT EXISTS app_setting (name TEXT PRIMARY KEY, value TEXT NOT NULL)")
        create_tables(verbindung)
        verbindung.execute("INSERT OR IGNORE INTO app_setting VALUES ('session_key', ?)", (secrets.token_hex(32),))
        key = verbindung.execute("SELECT value FROM app_setting WHERE name='session_key'").fetchone()[0]
        verbindung.commit()
        return key


def test_user():
    with closing(sqlite3.connect(DB_PATH)) as verbindung:
        verbindung.execute("""
            INSERT INTO portfolio (uuid, name, bio, skills, avatar)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(uuid) DO NOTHING
        """, (
            "123", "Даниил Орлов", "Frontend-разработчик", "Python",
            "placeholder.png",
        ))
        verbindung.commit()


local_key = erstelle_datenbank()
app.secret_key = os.environ.get("BIO_SECRET_KEY") or local_key
# test_user()  # Nur zum einmaligen Anlegen des Beispieldatensatzes aktivieren.


@app.before_request
def load_account():
    g.account = None
    if request.endpoint == "static":
        return
    if request.method == "POST":
        token = session.get("csrf")
        if not token or not secrets.compare_digest(token.encode(), request.form.get("csrf", "").encode()):
            abort(400, description="Обнови страницу и отправь форму ещё раз.")
    if "account_id" in session:
        with closing(connect()) as db:
            g.account = db.execute("SELECT id, username FROM account WHERE id=?", (session["account_id"],)).fetchone()


@app.template_global()
def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    return session["csrf"]


@app.route("/login", methods=["GET", "POST"], endpoint="login_page")
@app.route("/register", methods=["GET", "POST"], endpoint="register_page")
def authenticate():
    registering = request.endpoint == "register_page"
    target = request.args.get("portfolio")
    project_target = request.args.get("project", type=int)
    new_project = request.args.get("compose") == "1"
    starter = request.args.get("starter")
    starter = starter if starter in STARTERS else None
    cover = request.args.get("cover")
    destination = url_for("library")
    if project_target:
        destination = url_for("project_detail", project_id=project_target)
    elif new_project:
        destination = url_for("new_project", starter=starter)
    elif target and re.fullmatch(r"[\w-]{1,80}", target):
        destination = url_for("view_portfolio", uuid=target)
    elif cover in COVERS:
        destination = url_for("portfolio_form", cover=cover)
    if g.account:
        return redirect(destination)
    error = None
    username = request.form.get("username", "").strip()
    if request.method == "POST":
        password = request.form.get("password", "")
        login_name = username.casefold()
        with closing(connect()) as db, db:
            if registering:
                if not re.fullmatch(r"[\w.-]{2,32}", username):
                    error = "Для имени используй от 2 до 32 букв, цифр, точек, дефисов или подчёркиваний."
                elif not 10 <= len(password) <= 128:
                    error = "Выбери пароль длиной от 10 до 128 символов."
                else:
                    try:
                        account_id = db.execute(
                            "INSERT INTO account (username, login_name, password_hash) VALUES (?, ?, ?)",
                            (username, login_name, generate_password_hash(password)),
                        ).lastrowid
                    except sqlite3.IntegrityError:
                        error = "Это имя уже занято."
            else:
                account = db.execute("SELECT id, password_hash FROM account WHERE login_name=?", (login_name,)).fetchone()
                if account and len(password) <= 128 and check_password_hash(account["password_hash"], password):
                    account_id = account["id"]
                else:
                    error = "Проверь имя пользователя и пароль."
        if not error:
            session.clear()
            session["account_id"] = account_id
            return redirect(destination, code=303)
    return render_template("auth.html", registering=registering, error=error, username=username,
                           target=target, cover=cover, project_target=project_target, starter=starter,
                           compose="1" if new_project else None)


@app.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("startseite"), code=303)


@app.get("/library")
def library():
    if not g.account:
        return redirect(url_for("login_page"))
    tab = request.args.get("tab", "feed")
    if tab not in {"feed", "saved", "following", "studio"}:
        tab = "feed"
    account_id = g.account["id"]
    with closing(connect()) as db:
        follows = []
        owned = []
        if tab in {"feed", "following"}:
            follows = db.execute("""
                SELECT p.* FROM portfolio p JOIN subscription s ON s.portfolio_id=p.id
                WHERE s.account_id=? ORDER BY p.name, p.id
            """, (account_id,)).fetchall()
        if tab == "studio":
            owned = db.execute("SELECT * FROM portfolio WHERE owner_id=? ORDER BY id DESC", (account_id,)).fetchall()
        items = library_projects(db, account_id, tab)
    return render_template("library.html", follows=follows, owned=owned, items=items, tab=tab)


@app.post("/portfolio/<uuid>/subscription")
def subscribe(uuid):
    if not g.account:
        return redirect(url_for("login_page", portfolio=uuid), code=303)
    with closing(connect()) as db, db:
        portfolio = db.execute("SELECT id, owner_id FROM portfolio WHERE uuid=?", (uuid,)).fetchone()
        if portfolio is None:
            abort(404)
        pair = (g.account["id"], portfolio["id"])
        if request.form.get("action") == "follow" and portfolio["owner_id"] != g.account["id"]:
            db.execute("INSERT OR IGNORE INTO subscription VALUES (?, ?)", pair)
        elif request.form.get("action") == "unfollow":
            db.execute("DELETE FROM subscription WHERE account_id=? AND portfolio_id=?", pair)
        else:
            abort(400)
    if request.form.get("source") == "library":
        return redirect(url_for("library", tab="following"), code=303)
    return redirect(url_for("view_portfolio", uuid=uuid), code=303)


@app.route("/")
def startseite():
    project_mode = request.args.get("view") == "projects"
    partial = request.args.get("fragment") == "results"
    latest = None
    with closing(connect()) as db:
        if project_mode:
            rows = db.execute(PROJECT_SELECT + " WHERE j.published_at IS NOT NULL ORDER BY j.published_at DESC, j.id DESC").fetchall()
        else:
            rows = db.execute("SELECT * FROM portfolio ORDER BY id").fetchall()
            if not partial:
                latest = db.execute(PROJECT_SELECT + """
                    WHERE j.published_at IS NOT NULL ORDER BY j.published_at DESC, j.id DESC LIMIT 1
                """).fetchone()

    query = request.args.get("q", "").strip()
    skill_filter = request.args.get("skill", "").strip()
    skill_options = {}
    matches = []
    for row in rows:
        skills = split_skills(row["skills"])
        for skill in skills:
            skill_options.setdefault(skill.casefold(), skill)
        if skill_filter and skill_filter.casefold() not in {skill.casefold() for skill in skills}:
            continue
        fields = [row["title"], row["description"], row["author"]] if project_mode else [row["name"], row["bio"] or ""]
        searchable = " ".join([*fields, *skills]).casefold()
        if query.casefold() in searchable:
            matches.append(dict(row) | {"skill_list": skills})

    if skill_filter:
        skill_options.setdefault(skill_filter.casefold(), skill_filter)
    template = "catalog_results.html" if partial else "all_portfolios.html"
    return render_template(
        template, results=matches, project_mode=project_mode, query=query, skill_filter=skill_filter,
        skill_options=sorted(skill_options.values(), key=str.casefold), covers=COVERS, starters=STARTERS, latest=latest,
    )


@app.get("/form")
def portfolio_form():
    return render_form(request.args.get("cover"))


def render_form(cover, error=None, portfolio=None):
    values = request.form if request.method == "POST" else dict(portfolio or {})
    return render_template("form.html", covers=COVERS, cover=selected_cover(cover),
                           error=error, values=values, portfolio=portfolio)


def github_projects(username):
    url = (
        f"https://api.github.com/users/{quote(username, safe='')}/repos"
        "?sort=created&direction=desc&per_page=6"
    )
    try:
        with urlopen(url, timeout=4) as response:
            repos = json.load(response)
        return [
            {
                "title": repo["name"],
                "description": repo.get("description") or "Без описания",
                "link": repo["html_url"],
            }
            for repo in repos[:6]
        ]
    except (OSError, HTTPException, ValueError, KeyError, TypeError):
        return None


@app.get("/portfolio/<uuid>")
def view_portfolio(uuid):
    with closing(connect()) as connection:
        portfolio = connection.execute(
            "SELECT * FROM portfolio WHERE uuid = ?", (uuid,)
        ).fetchone()
        following = bool(g.account and portfolio and connection.execute(
            "SELECT 1 FROM subscription WHERE account_id=? AND portfolio_id=?",
            (g.account["id"], portfolio["id"]),
        ).fetchone())
        showcase = connection.execute(PROJECT_SELECT + """
            WHERE p.uuid=? AND j.published_at IS NOT NULL ORDER BY j.published_at DESC, j.id DESC
        """, (uuid,)).fetchall()
    if portfolio is None:
        return "Портфолио не найдено", 404

    skills = split_skills(portfolio["skills"])
    tool_icons = {
        "Python": "🐍", "Flask": "🌶", "HTML": "📄", "CSS": "🎨",
        "HTML/CSS": "🖌️", "Git": "🔧", "GitHub": "🐙", "Telegram": "✈️",
        "Телеграм": "✈️", "SQL": "🗄️", "SQLite": "📘", "JavaScript": "⚡",
        "JS": "⚡", "Jinja": "🧩",
    }
    skill_names = {skill.casefold() for skill in skills}
    telegram = (portfolio["telegram"] or "").strip()
    handle = re.fullmatch(
        r"(?:(?:https?://)?t\.me/|@)?([a-zA-Z0-9_]+)/?", telegram
    )
    return render_template(
        "portfolio_template.html",
        portfolio=portfolio,
        following=following,
        showcase=showcase,
        skills=skills,
        tool_icons={
            name: icon for name, icon in tool_icons.items()
            if name.casefold() in skill_names
        },
        telegram_url=f"https://t.me/{handle[1]}" if handle else None,
        projects=github_projects(portfolio["github"])
        if portfolio["github"] else [],
    )


def avatar_extension(header):
    if header.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if header.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if header.startswith((b"GIF87a", b"GIF89a")):
        return ".gif"
    if header.startswith(b"RIFF") and header[8:12] == b"WEBP":
        return ".webp"
    return None


@app.post("/generate")
def generate():
    return save_portfolio(str(uuid.uuid4()))


@app.route("/portfolio/<uuid>/edit", methods=["GET", "POST"])
def edit_portfolio(uuid):
    if not g.account:
        abort(403)
    with closing(connect()) as db:
        portfolio = db.execute("SELECT * FROM portfolio WHERE uuid=? AND owner_id=?", (uuid, g.account["id"])).fetchone()
    if portfolio is None:
        abort(404)
    if request.method == "GET":
        return render_form(portfolio["cover"], portfolio=portfolio)
    return save_portfolio(uuid, portfolio)


def save_portfolio(uid, portfolio=None):
    form = request.form
    name = form.get("name", "").strip()
    if not name:
        return render_form(form.get("cover"), "Введите имя.", portfolio), 400

    github = form.get("github", "").strip()
    github = github.removeprefix("https://github.com/").strip("/")
    avatar = request.files.get("avatar")
    avatar_path = None
    if avatar and avatar.filename:
        extension = avatar_extension(avatar.stream.read(12))
        avatar.stream.seek(0)
        if not extension:
            error = "Выберите изображение PNG, JPEG, GIF или WebP."
            return render_form(form.get("cover"), error, portfolio), 400
        stem = secure_filename(Path(avatar.filename).stem)[:80] or "avatar"
        filename = f"{uuid.uuid4()}_{stem}{extension}"
        avatar_path = UPLOAD_DIR / filename

    new_avatar = f"uploads/{avatar_path.name}" if avatar_path else None
    unused_avatar = None
    details = (name, form.get("bio", "").strip(), github, form.get("telegram", "").strip(),
               form.get("skills", "").strip(), selected_cover(form.get("cover")))
    try:
        if avatar_path:
            avatar.save(avatar_path)
        with closing(connect()) as connection, connection:
            if portfolio is None:
                connection.execute("""
                    INSERT INTO portfolio (name, bio, github, telegram, skills, cover, avatar, uuid, owner_id)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (*details, new_avatar or "", uid, g.account["id"] if g.account else None))
            else:
                if new_avatar:
                    connection.execute("BEGIN IMMEDIATE")
                    previous = connection.execute(
                        "SELECT avatar FROM portfolio WHERE uuid=? AND owner_id=?", (uid, g.account["id"]),
                    ).fetchone()
                connection.execute("""
                    UPDATE portfolio SET name=?, bio=?, github=?, telegram=?, skills=?, cover=?, avatar=COALESCE(?, avatar)
                    WHERE uuid=? AND owner_id=?
                """, (*details, new_avatar, uid, g.account["id"]))
                if new_avatar and previous and previous["avatar"]:
                    old = previous["avatar"]
                    if (re.fullmatch(r"uploads/[a-f0-9-]{36}_[\w.-]+", old)
                            and not connection.execute("SELECT 1 FROM portfolio WHERE avatar=?", (old,)).fetchone()):
                        unused_avatar = UPLOAD_DIR / Path(old).name
    except (OSError, sqlite3.Error):
        if avatar_path:
            avatar_path.unlink(missing_ok=True)
        raise
    if unused_avatar:
        try:
            unused_avatar.unlink(missing_ok=True)
        except OSError:
            app.logger.warning("Could not remove replaced avatar %s", unused_avatar.name)
    if g.account:
        if portfolio is None and request.form.get("compose") == "1":
            starter = request.form.get("starter")
            return redirect(url_for("new_project", portfolio=uid, starter=starter if starter in STARTERS else None), code=303)
        return redirect(url_for("view_portfolio", uuid=uid), code=303)
    return redirect(url_for("startseite"), code=303)


def get_project(db, project_id):
    project = db.execute(PROJECT_SELECT + " WHERE j.id=?", (project_id,)).fetchone()
    owner = bool(project and g.account and g.account["id"] == project["owner_id"])
    if not project or (project["published_at"] is None and not owner):
        abort(404)
    return project


@app.get("/projects/<int:project_id>")
def project_detail(project_id):
    with closing(connect()) as db:
        project = get_project(db, project_id)
        saved = bool(g.account and db.execute(
            "SELECT 1 FROM bookmark WHERE account_id=? AND project_id=?", (g.account["id"], project_id)
        ).fetchone())
        related = []
        if project["published_at"] and project["skills"]:
            tags = {tag.casefold() for tag in split_skills(project["skills"])}
            def shared_skills(value):
                return len(tags.intersection(tag.casefold() for tag in split_skills(value)))
            db.create_function("shared_skills", 1, shared_skills, deterministic=True)
            related = db.execute(PROJECT_SELECT + """
                WHERE j.published_at IS NOT NULL AND j.id != ? AND shared_skills(j.skills) > 0
                ORDER BY shared_skills(j.skills) DESC, j.published_at DESC, j.id DESC LIMIT 3
            """, (project_id,)).fetchall()
    return render_template("project_detail.html", project=project, saved=saved, related=related)


@app.get("/projects/<int:project_id>/image")
def project_image(project_id):
    with closing(connect()) as db:
        get_project(db, project_id)
        image = db.execute("SELECT content, mime FROM project_image WHERE project_id=?", (project_id,)).fetchone()
    if not image:
        abort(404)
    return Response(image["content"], mimetype=image["mime"], headers={
        "Cache-Control": "private, no-cache", "X-Content-Type-Options": "nosniff",
    })


@app.get("/pixel")
def pixel_studio():
    return render_template("pixel.html")


@app.post("/projects/<int:project_id>/bookmark")
def bookmark_project(project_id):
    if not g.account:
        return redirect(url_for("login_page", project=project_id), code=303)
    with closing(connect()) as db, db:
        project = get_project(db, project_id)
        if not project["published_at"]:
            abort(404)
        pair = (g.account["id"], project_id)
        if request.form.get("action") == "save":
            db.execute("INSERT OR IGNORE INTO bookmark (account_id, project_id) VALUES (?, ?)", pair)
        elif request.form.get("action") == "remove":
            db.execute("DELETE FROM bookmark WHERE account_id=? AND project_id=?", pair)
        else:
            abort(400)
    return redirect(url_for("project_detail", project_id=project_id), code=303)


def valid_project_link(link):
    if not link:
        return True
    if len(link) > 2048 or re.search(r"[\s\\\x00-\x1f]", link):
        return False
    try:
        parts = urlsplit(link)
        return parts.scheme in {"http", "https"} and bool(parts.hostname) and not parts.username and not parts.password
    except ValueError:
        return False


@app.route("/projects/new", methods=["GET", "POST"], endpoint="new_project")
@app.route("/projects/<int:project_id>/edit", methods=["GET", "POST"], endpoint="edit_project")
def project_editor(project_id=None):
    starter = request.args.get("starter")
    starter = starter if starter in STARTERS else None
    if not g.account:
        if project_id:
            abort(404)
        return redirect(url_for("login_page", compose="1", starter=starter))
    with closing(connect()) as db, db:
        project = get_project(db, project_id) if project_id else None
        if project and project["owner_id"] != g.account["id"]:
            abort(404)
        portfolios = db.execute("SELECT id, uuid, name, cover FROM portfolio WHERE owner_id=? ORDER BY id DESC",
                                (g.account["id"],)).fetchall()
        selected = next((p for p in portfolios if p["uuid"] == request.args.get("portfolio")), None)
        values = dict(project) if project else {
            "portfolio_id": (selected or portfolios[0])["id"] if portfolios else None,
            "stage": "building", "skills": STARTERS[starter][2] if starter else "",
        }
        error = None
        if request.method == "POST":
            values = request.form
            portfolio_id = project["portfolio_id"] if project else values.get("portfolio_id", type=int)
            if portfolio_id not in {p["id"] for p in portfolios}:
                abort(403)
            title = values.get("title", "").strip()
            description = values.get("description", "").strip()
            skills = values.get("skills", "").strip()
            link = values.get("link", "").strip()
            stage = values.get("stage")
            intent = values.get("intent")
            image = request.files.get("image")
            data = None
            if not 1 <= len(title) <= 100 or len(description) > 4000 or len(skills) > 300:
                error = "Введите название до 100 символов, описание до 4000 и навыки до 300 символов."
            elif not valid_project_link(link):
                error = "Введи полную ссылку, которая начинается с https:// или http://."
            elif stage not in STAGES or intent not in {"draft", "publish"}:
                error = "Выбери статус и способ сохранения."
            elif image and image.filename:
                data = image.read(4 * 1024 * 1024 + 1)
                extension = avatar_extension(data[:12])
                if len(data) > 4 * 1024 * 1024 or not extension:
                    error = "Выбери изображение PNG, JPEG, GIF или WebP размером до 4 МБ."
            if not error:
                details = (title, description, skills, link, stage)
                if project is None:
                    project_id = db.execute("""
                        INSERT INTO project (title, description, skills, link, stage, portfolio_id)
                        VALUES (?, ?, ?, ?, ?, ?)
                    """, (*details, portfolio_id)).lastrowid
                else:
                    db.execute("""
                        UPDATE project SET title=?, description=?, skills=?, link=?, stage=? WHERE id=?
                    """, (*details, project_id))
                if intent == "publish":
                    db.execute("UPDATE project SET published_at=CURRENT_TIMESTAMP WHERE id=? AND published_at IS NULL",
                               (project_id,))
                if data:
                    mime = "image/jpeg" if extension == ".jpg" else f"image/{extension[1:]}"
                    db.execute("INSERT OR REPLACE INTO project_image VALUES (?, ?, ?)", (project_id, data, mime))
                elif values.get("remove_image") == "1":
                    db.execute("DELETE FROM project_image WHERE project_id=?", (project_id,))
                return redirect(url_for("project_detail", project_id=project_id), code=303)
    return render_template("project_editor.html", project=project, values=values, portfolios=portfolios,
                           starter=starter, prompt=STARTERS[starter][3] if starter else "", error=error), 400 if error else 200


@app.post("/projects/<int:project_id>/delete")
def delete_project(project_id):
    if not g.account:
        abort(404)
    with closing(connect()) as db, db:
        project = get_project(db, project_id)
        if project["owner_id"] != g.account["id"]:
            abort(404)
        db.execute("DELETE FROM project WHERE id=?", (project_id,))
    return redirect(url_for("view_portfolio", uuid=project["portfolio_uuid"]), code=303)


if __name__ == "__main__":
    app.run()
