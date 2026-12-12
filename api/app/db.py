import os
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://vmm:vmm@localhost:5432/vmm")
pool = ConnectionPool(DATABASE_URL, min_size=1, max_size=5,
                      kwargs={"row_factory": dict_row}, open=False)


def open_pool():
    pool.open(wait=True, timeout=30)


def close_pool():
    pool.close()


def query(sql, params=None):
    with pool.connection() as conn:
        return conn.execute(sql, params).fetchall()


def query_one(sql, params=None):
    with pool.connection() as conn:
        return conn.execute(sql, params).fetchone()
