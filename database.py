import sqlite3
from pathlib import Path


class BotDB:
    def __init__(self, db_path: str = "bot_data.db"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._init_tables()

    def _init_tables(self):
        cur = self.conn.cursor()

        # Server settings & customization
        cur.execute("""
            CREATE TABLE IF NOT EXISTS guild_settings (
                guild_id INTEGER PRIMARY KEY,
                prefix TEXT,
                embed_color TEXT,
                bot_nickname TEXT,
                anon_name TEXT,
                modmail_forum_id INTEGER,
                log_channel_id INTEGER,
                welcome_channel_id INTEGER,
                welcome_message TEXT,
                level_up_channel_id INTEGER,
                updated_at TEXT
            )
        """)

        # Modmail active tickets
        cur.execute("""
            CREATE TABLE IF NOT EXISTS active_tickets (
                thread_id INTEGER PRIMARY KEY,
                user_id INTEGER NOT NULL,
                guild_id INTEGER NOT NULL,
                category TEXT DEFAULT 'support',
                claimed_by INTEGER,
                priority TEXT DEFAULT 'normal',
                status TEXT DEFAULT 'open',
                created_at TEXT,
                updated_at TEXT
            )
        """)

        # Modmail ticket history & stats
        cur.execute("""
            CREATE TABLE IF NOT EXISTS ticket_stats (
                guild_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                ticket_count INTEGER DEFAULT 0,
                last_ticket_at TEXT,
                PRIMARY KEY (guild_id, user_id)
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS ticket_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                guild_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                thread_id INTEGER NOT NULL,
                category TEXT,
                claimed_by INTEGER,
                closed_by INTEGER,
                close_reason TEXT,
                opened_at TEXT,
                closed_at TEXT
            )
        """)

        # Internal staff notes per user
        cur.execute("""
            CREATE TABLE IF NOT EXISTS ticket_notes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                guild_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                author_id INTEGER NOT NULL,
                note TEXT NOT NULL,
                created_at TEXT
            )
        """)

        # Blocked Modmail users
        cur.execute("""
            CREATE TABLE IF NOT EXISTS blocked_users (
                guild_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                reason TEXT NOT NULL,
                blocked_by INTEGER,
                blocked_at TEXT,
                PRIMARY KEY (guild_id, user_id)
            )
        """)

        # Staff reply snippets
        cur.execute("""
            CREATE TABLE IF NOT EXISTS snippets (
                guild_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                content TEXT NOT NULL,
                created_by INTEGER,
                updated_at TEXT,
                PRIMARY KEY (guild_id, name)
            )
        """)

        # Leveling, XP, rank titles & optional points/currency
        cur.execute("""
            CREATE TABLE IF NOT EXISTS user_xp (
                guild_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                xp INTEGER DEFAULT 0,
                level INTEGER DEFAULT 0,
                points INTEGER DEFAULT 0,
                last_xp_at TEXT,
                last_daily_at TEXT,
                rank_title TEXT,
                PRIMARY KEY (guild_id, user_id)
            )
        """)

        # Special rewards unlocked at specific levels
        cur.execute("""
            CREATE TABLE IF NOT EXISTS level_rewards (
                guild_id INTEGER NOT NULL,
                level INTEGER NOT NULL,
                role_id INTEGER,
                bonus_points INTEGER DEFAULT 0,
                reward_text TEXT NOT NULL,
                PRIMARY KEY (guild_id, level)
            )
        """)

        # Moderation warnings & cases
        cur.execute("""
            CREATE TABLE IF NOT EXISTS warnings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                guild_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                moderator_id INTEGER NOT NULL,
                reason TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)

        # Giveaways (ready for a giveaways cog later)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS giveaways (
                message_id INTEGER PRIMARY KEY,
                guild_id INTEGER NOT NULL,
                channel_id INTEGER NOT NULL,
                host_id INTEGER NOT NULL,
                prize TEXT NOT NULL,
                winner_count INTEGER DEFAULT 1,
                min_level INTEGER DEFAULT 0,
                ends_at TEXT NOT NULL,
                ended INTEGER DEFAULT 0
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS giveaway_entries (
                message_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                entered_at TEXT NOT NULL,
                PRIMARY KEY (message_id, user_id)
            )
        """)

        # Generic key-value store for future cogs/flags without new tables
        cur.execute("""
            CREATE TABLE IF NOT EXISTS guild_kv (
                guild_id INTEGER NOT NULL,
                ns TEXT NOT NULL,
                k TEXT NOT NULL,
                v TEXT,
                PRIMARY KEY (guild_id, ns, k)
            )
        """)

        self.conn.commit()
        self._migrate_columns()

    def _migrate_columns(self):
        migrations = {
            "guild_settings": {
                "welcome_channel_id": "INTEGER",
                "welcome_message": "TEXT",
                "level_up_channel_id": "INTEGER",
                "updated_at": "TEXT",
            },
            "active_tickets": {
                "status": "TEXT DEFAULT 'open'",
                "created_at": "TEXT",
                "updated_at": "TEXT",
            },
            "ticket_stats": {
                "last_ticket_at": "TEXT",
            },
            "ticket_notes": {
                "created_at": "TEXT",
            },
            "blocked_users": {
                "blocked_by": "INTEGER",
                "blocked_at": "TEXT",
            },
            "snippets": {
                "created_by": "INTEGER",
                "updated_at": "TEXT",
            },
            "user_xp": {
                "points": "INTEGER DEFAULT 0",
                "last_daily_at": "TEXT",
                "rank_title": "TEXT",
            },
            "level_rewards": {
                "bonus_points": "INTEGER DEFAULT 0",
            },
        }

        for table, cols in migrations.items():
            existing = {
                row["name"]
                for row in self.conn.execute(f"PRAGMA table_info({table})").fetchall()
            }
            for col_name, col_type in cols.items():
                if col_name not in existing:
                    self.conn.execute(
                        f"ALTER TABLE {table} ADD COLUMN {col_name} {col_type}"
                    )
        self.conn.commit()

    # --- GUILD SETTINGS ---

    def ensure_guild(self, guild_id: int):
        self.conn.execute(
            "INSERT OR IGNORE INTO guild_settings (guild_id) VALUES (?)",
            (guild_id,),
        )
        self.conn.commit()

    def get_guild(self, guild_id: int) -> dict:
        self.ensure_guild(guild_id)
        row = self.conn.execute(
            "SELECT * FROM guild_settings WHERE guild_id = ?",
            (guild_id,),
        ).fetchone()
        return dict(row) if row else {"guild_id": guild_id}

    def set_guild_field(self, guild_id: int, field: str, value):
        allowed_fields = {
            "prefix",
            "embed_color",
            "bot_nickname",
            "anon_name",
            "modmail_forum_id",
            "log_channel_id",
            "welcome_channel_id",
            "welcome_message",
            "level_up_channel_id",
            "updated_at",
        }
        if field not in allowed_fields:
            raise ValueError(f"Invalid guild_settings field: {field}")
        self.ensure_guild(guild_id)
        self.conn.execute(
            f"UPDATE guild_settings SET {field} = ? WHERE guild_id = ?",
            (value, guild_id),
        )
        self.conn.commit()

    def set_kv(self, guild_id: int, ns: str, key: str, value: str | None):
        self.conn.execute(
            """
            INSERT INTO guild_kv (guild_id, ns, k, v)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(guild_id, ns, k) DO UPDATE SET v = excluded.v
            """,
            (guild_id, ns, key, value),
        )
        self.conn.commit()

    def get_kv(self, guild_id: int, ns: str, key: str, default: str | None = None) -> str | None:
        row = self.conn.execute(
            "SELECT v FROM guild_kv WHERE guild_id = ? AND ns = ? AND k = ?",
            (guild_id, ns, key),
        ).fetchone()
        return row["v"] if row else default

    # --- TICKETS ---

    def create_ticket(
        self,
        user_id: int,
        guild_id: int,
        thread_id: int,
        category: str = "support",
        timestamp: str | None = None,
    ):
        self.conn.execute(
            """
            INSERT OR REPLACE INTO active_tickets
                (thread_id, user_id, guild_id, category, claimed_by, priority, status, created_at, updated_at)
            VALUES (?, ?, ?, ?, NULL, 'normal', 'open', ?, ?)
            """,
            (thread_id, user_id, guild_id, category, timestamp, timestamp),
        )
        self.conn.execute(
            """
            INSERT INTO ticket_stats (guild_id, user_id, ticket_count, last_ticket_at)
            VALUES (?, ?, 1, ?)
            ON CONFLICT(guild_id, user_id) DO UPDATE SET
                ticket_count = ticket_count + 1,
                last_ticket_at = COALESCE(excluded.last_ticket_at, ticket_stats.last_ticket_at)
            """,
            (guild_id, user_id, timestamp),
        )
        self.conn.commit()

    def get_ticket_by_user(self, user_id: int) -> dict | None:
        row = self.conn.execute(
            "SELECT * FROM active_tickets WHERE user_id = ? AND status = 'open'",
            (user_id,),
        ).fetchone()
        return dict(row) if row else None

    def get_ticket_by_thread(self, thread_id: int) -> dict | None:
        row = self.conn.execute(
            "SELECT * FROM active_tickets WHERE thread_id = ?",
            (thread_id,),
        ).fetchone()
        return dict(row) if row else None

    def delete_ticket_by_thread(
        self,
        thread_id: int,
        closed_by: int | None = None,
        close_reason: str | None = None,
        closed_at: str | None = None,
    ):
        existing = self.get_ticket_by_thread(thread_id)
        if existing:
            self.conn.execute(
                """
                INSERT INTO ticket_history
                    (guild_id, user_id, thread_id, category, claimed_by, closed_by, close_reason, opened_at, closed_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    existing["guild_id"],
                    existing["user_id"],
                    thread_id,
                    existing.get("category"),
                    existing.get("claimed_by"),
                    closed_by,
                    close_reason,
                    existing.get("created_at"),
                    closed_at,
                ),
            )
        self.conn.execute("DELETE FROM active_tickets WHERE thread_id = ?", (thread_id,))
        self.conn.commit()

    def get_user_ticket_count(self, user_id: int, guild_id: int) -> int:
        row = self.conn.execute(
            "SELECT ticket_count FROM ticket_stats WHERE guild_id = ? AND user_id = ?",
            (guild_id, user_id),
        ).fetchone()
        return int(row["ticket_count"]) if row else 0

    def set_claimed_by(self, thread_id: int, staff_id: int | None):
        self.conn.execute(
            "UPDATE active_tickets SET claimed_by = ? WHERE thread_id = ?",
            (staff_id, thread_id),
        )
        self.conn.commit()

    def set_priority(self, thread_id: int, priority: str):
        self.conn.execute(
            "UPDATE active_tickets SET priority = ? WHERE thread_id = ?",
            (priority, thread_id),
        )
        self.conn.commit()

    # --- NOTES ---

    def add_note(
        self,
        guild_id: int,
        user_id: int,
        author_id: int,
        note: str,
        created_at: str | None = None,
    ):
        self.conn.execute(
            """
            INSERT INTO ticket_notes (guild_id, user_id, author_id, note, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (guild_id, user_id, author_id, note, created_at),
        )
        self.conn.commit()

    def get_notes(self, guild_id: int, user_id: int) -> list[dict]:
        rows = self.conn.execute(
            """
            SELECT * FROM ticket_notes
            WHERE guild_id = ? AND user_id = ?
            ORDER BY id ASC
            """,
            (guild_id, user_id),
        ).fetchall()
        return [dict(r) for r in rows]

    # --- SNIPPETS ---

    def set_snippet(
        self,
        guild_id: int,
        name: str,
        content: str,
        created_by: int | None = None,
        updated_at: str | None = None,
    ):
        clean_name = name.strip().lower()
        self.conn.execute(
            """
            INSERT INTO snippets (guild_id, name, content, created_by, updated_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(guild_id, name) DO UPDATE SET
                content = excluded.content,
                updated_at = excluded.updated_at
            """,
            (guild_id, clean_name, content, created_by, updated_at),
        )
        self.conn.commit()

    def get_snippet(self, guild_id: int, name: str) -> str | None:
        clean_name = name.strip().lower()
        row = self.conn.execute(
            "SELECT content FROM snippets WHERE guild_id = ? AND name = ?",
            (guild_id, clean_name),
        ).fetchone()
        return row["content"] if row else None

    def list_snippets(self, guild_id: int) -> list[str]:
        rows = self.conn.execute(
            "SELECT name FROM snippets WHERE guild_id = ? ORDER BY name ASC",
            (guild_id,),
        ).fetchall()
        return [row["name"] for row in rows]

    # --- BLOCKLIST ---

    def block_user(
        self,
        guild_id: int,
        user_id: int,
        reason: str,
        blocked_by: int | None = None,
        blocked_at: str | None = None,
    ):
        self.conn.execute(
            """
            INSERT OR REPLACE INTO blocked_users (guild_id, user_id, reason, blocked_by, blocked_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (guild_id, user_id, reason, blocked_by, blocked_at),
        )
        self.conn.commit()

    def unblock_user(self, guild_id: int, user_id: int):
        self.conn.execute(
            "DELETE FROM blocked_users WHERE guild_id = ? AND user_id = ?",
            (guild_id, user_id),
        )
        self.conn.commit()

    def is_blocked(self, guild_id: int, user_id: int) -> bool:
        row = self.conn.execute(
            "SELECT 1 FROM blocked_users WHERE guild_id = ? AND user_id = ?",
            (guild_id, user_id),
        ).fetchone()
        return row is not None

    # --- LEVELS, POINTS & REWARDS ---

    def get_user_xp(self, guild_id: int, user_id: int) -> dict:
        row = self.conn.execute(
            "SELECT * FROM user_xp WHERE guild_id = ? AND user_id = ?",
            (guild_id, user_id),
        ).fetchone()
        if row:
            return dict(row)
        return {
            "guild_id": guild_id,
            "user_id": user_id,
            "xp": 0,
            "level": 0,
            "points": 0,
            "last_xp_at": None,
            "last_daily_at": None,
            "rank_title": None,
        }

    def save_user_xp(
        self, guild_id: int, user_id: int, xp: int, level: int, last_xp_at: str | None
    ):
        self.conn.execute(
            """
            INSERT INTO user_xp (guild_id, user_id, xp, level, last_xp_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(guild_id, user_id) DO UPDATE SET
                xp = excluded.xp,
                level = excluded.level,
                last_xp_at = excluded.last_xp_at
            """,
            (guild_id, user_id, xp, level, last_xp_at),
        )
        self.conn.commit()

    def add_points(self, guild_id: int, user_id: int, delta: int) -> int:
        current = self.get_user_xp(guild_id, user_id)
        new_points = max(0, int(current.get("points") or 0) + delta)
        self.conn.execute(
            """
            INSERT INTO user_xp (guild_id, user_id, xp, level, points, last_xp_at, last_daily_at, rank_title)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(guild_id, user_id) DO UPDATE SET points = excluded.points
            """,
            (
                guild_id,
                user_id,
                current["xp"],
                current["level"],
                new_points,
                current.get("last_xp_at"),
                current.get("last_daily_at"),
                current.get("rank_title"),
            ),
        )
        self.conn.commit()
        return new_points

    def set_rank_title(self, guild_id: int, user_id: int, rank_title: str | None):
        current = self.get_user_xp(guild_id, user_id)
        self.conn.execute(
            """
            INSERT INTO user_xp (guild_id, user_id, xp, level, points, last_xp_at, last_daily_at, rank_title)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(guild_id, user_id) DO UPDATE SET
                rank_title = excluded.rank_title
            """,
            (
                guild_id,
                user_id,
                current["xp"],
                current["level"],
                current.get("points") or 0,
                current.get("last_xp_at"),
                current.get("last_daily_at"),
                rank_title,
            ),
        )
        self.conn.commit()

    def set_level_reward(
        self,
        guild_id: int,
        level: int,
        reward_text: str,
        role_id: int | None = None,
        bonus_points: int = 0,
    ):
        self.conn.execute(
            """
            INSERT OR REPLACE INTO level_rewards (guild_id, level, role_id, bonus_points, reward_text)
            VALUES (?, ?, ?, ?, ?)
            """,
            (guild_id, level, role_id, bonus_points, reward_text),
        )
        self.conn.commit()

    def get_level_rewards(self, guild_id: int) -> list[dict]:
        rows = self.conn.execute(
            "SELECT * FROM level_rewards WHERE guild_id = ? ORDER BY level ASC",
            (guild_id,),
        ).fetchall()
        return [dict(r) for r in rows]

    def get_reward_for_level(self, guild_id: int, level: int) -> dict | None:
        row = self.conn.execute(
            "SELECT * FROM level_rewards WHERE guild_id = ? AND level = ?",
            (guild_id, level),
        ).fetchone()
        return dict(row) if row else None 
    def get_leaderboard(self, guild_id: int, limit: int = 10) -> list[dict]:
        rows = self.conn.execute(
            """
            SELECT * FROM user_xp
            WHERE guild_id = ?
            ORDER BY level DESC, xp DESC
            LIMIT ?
            """,
            (guild_id, limit),
        ).fetchall()
        return [dict(r) for r in rows]

    # --- MODERATION WARNINGS ---

    def add_warning(
        self,
        guild_id: int,
        user_id: int,
        moderator_id: int,
        reason: str,
        created_at: str,
    ) -> int:
        cur = self.conn.cursor()
        cur.execute(
            """
            INSERT INTO warnings (guild_id, user_id, moderator_id, reason, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (guild_id, user_id, moderator_id, reason, created_at),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def get_warnings(self, guild_id: int, user_id: int) -> list[dict]:
        rows = self.conn.execute(
            """
            SELECT * FROM warnings
            WHERE guild_id = ? AND user_id = ?
            ORDER BY id ASC
            """,
            (guild_id, user_id),
        ).fetchall()
        return [dict(r) for r in rows]

    def remove_warning(self, guild_id: int, warn_id: int) -> int:
        cur = self.conn.cursor()
        cur.execute(
            "DELETE FROM warnings WHERE guild_id = ? AND id = ?",
            (guild_id, warn_id),
        )
        self.conn.commit()
        return int(cur.rowcount)

    def clear_warnings(self, guild_id: int, user_id: int) -> int:
        cur = self.conn.cursor()
        cur.execute(
            "DELETE FROM warnings WHERE guild_id = ? AND user_id = ?",
            (guild_id, user_id),
        )
        self.conn.commit()
        return int(cur.rowcount)

    # --- GIVEAWAYS ---

    def create_giveaway(
        self,
        message_id: int,
        guild_id: int,
        channel_id: int,
        host_id: int,
        prize: str,
        winner_count: int,
        ends_at: str,
        min_level: int = 0,
    ):
        self.conn.execute(
            """
            INSERT INTO giveaways
                (message_id, guild_id, channel_id, host_id, prize, winner_count, min_level, ends_at, ended)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0)
            """,
            (message_id, guild_id, channel_id, host_id, prize, winner_count, min_level, ends_at),
        )
        self.conn.commit()

    def toggle_giveaway_entry(self, message_id: int, user_id: int, entered_at: str) -> bool:
        existing = self.conn.execute(
            "SELECT 1 FROM giveaway_entries WHERE message_id = ? AND user_id = ?",
            (message_id, user_id),
        ).fetchone()
        if existing:
            self.conn.execute(
                "DELETE FROM giveaway_entries WHERE message_id = ? AND user_id = ?",
                (message_id, user_id),
            )
            self.conn.commit()
            return False

        self.conn.execute(
            "INSERT INTO giveaway_entries (message_id, user_id, entered_at) VALUES (?, ?, ?)",
            (message_id, user_id, entered_at),
        )
        self.conn.commit()
        return True

    def get_giveaway_entries(self, message_id: int) -> list[int]:
        rows = self.conn.execute(
            "SELECT user_id FROM giveaway_entries WHERE message_id = ?",
            (message_id,),
        ).fetchall()
        return [int(r["user_id"]) for r in rows]

    def mark_giveaway_ended(self, message_id: int):
        self.conn.execute(
            "UPDATE giveaways SET ended = 1 WHERE message_id = ?",
            (message_id,),
        )
        self.conn.commit()

    def close(self):
        self.conn.close()
