PROJECT_SELECT = """
    SELECT j.*, p.name AS author, p.uuid AS portfolio_uuid, p.owner_id, p.cover,
           EXISTS(SELECT 1 FROM project_image i WHERE i.project_id=j.id) AS has_image
    FROM project j JOIN portfolio p ON p.id=j.portfolio_id
"""


def create_tables(db):
    db.execute("""
        CREATE TABLE IF NOT EXISTS project (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            portfolio_id INTEGER NOT NULL REFERENCES portfolio(id),
            title TEXT NOT NULL, description TEXT NOT NULL, skills TEXT NOT NULL,
            link TEXT NOT NULL, stage TEXT NOT NULL, published_at TEXT
        )
    """)
    db.execute("CREATE INDEX IF NOT EXISTS project_portfolio ON project(portfolio_id, published_at)")
    db.execute("""
        CREATE TABLE IF NOT EXISTS project_image (
            project_id INTEGER PRIMARY KEY REFERENCES project(id) ON DELETE CASCADE,
            content BLOB NOT NULL, mime TEXT NOT NULL
        )
    """)
    db.execute("""
        CREATE TABLE IF NOT EXISTS bookmark (
            account_id INTEGER NOT NULL REFERENCES account(id),
            project_id INTEGER NOT NULL REFERENCES project(id) ON DELETE CASCADE,
            saved_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (account_id, project_id)
        )
    """)


def library_projects(db, account_id, tab):
    queries = {"feed": """
        JOIN subscription s ON s.portfolio_id=j.portfolio_id
        WHERE s.account_id=? AND j.published_at IS NOT NULL
        ORDER BY j.published_at DESC, j.id DESC
    """, "saved": """
        JOIN bookmark b ON b.project_id=j.id
        WHERE b.account_id=? AND j.published_at IS NOT NULL
        ORDER BY b.saved_at DESC, j.id DESC
    """, "studio": """
        WHERE p.owner_id=? AND j.published_at IS NULL ORDER BY j.id DESC
    """}
    if tab not in queries:
        return []
    return db.execute(PROJECT_SELECT + queries[tab], (account_id,)).fetchall()
