''' additional things to help the main page flow better'''
import os
from datetime import datetime


def clear():
    os.system("cls" if os.name == "nt" else "clear")


def logo():
    print("=" * 46)
    print("          AIRLINE  BOOKING  SYSTEM")
    print("=" * 46)


def pause():
    input("\n(press Enter to continue) ")


def yes_no(prompt):
    """Loop until the user answers yes or no; returns True/False."""
    while True:
        s = input(prompt).strip().lower()
        if s in ("y", "yes"):
            return True
        if s in ("n", "no"):
            return False
        print("  please answer y or n")


def ask_date(prompt, allow_blank=False):
    """Loop until the user enters a valid YYYY-MM-DD date; returns the string
    (or None if allow_blank and the user enters nothing). Input validation so a
    typo never reaches the database as a crash."""
    while True:
        s = input(prompt).strip()
        if allow_blank and not s:
            return None
        try:
            datetime.strptime(s, "%Y-%m-%d")
            return s
        except ValueError:
            print("  invalid date — use YYYY-MM-DD, e.g. 2026-12-01")


def create_new_id(conn, table, id_col, where_sql="", params=()):
    """Next integer id for a table whose key you manage yourself (not SERIAL)."""
    sql = f"SELECT COALESCE(MAX({id_col}),0)+1 FROM {table} {where_sql}"
    with conn.cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchone()[0]


def choose_row(rows, render, prompt="Choose a number (0 = cancel): "):
    """Print rows enumerated via render(row)->str; return the chosen row or None."""
    if not rows:
        print("  (nothing to choose from)")
        return None
    for i, r in enumerate(rows, 1):
        print(f"  {i}. {render(r)}")
    while True:
        s = input(prompt).strip()
        if s == "0":
            return None
        if s.isdigit() and 1 <= int(s) <= len(rows):
            return rows[int(s) - 1]
        print("  invalid choice")
