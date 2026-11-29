''' additional things to help the main page flow better'''
import os


def clear():
    os.system("cls" if os.name == "nt" else "clear")


def logo():
    print("=" * 50)
    print("          AIRLINE  BOOKING  SYSTEM")
    print("=" * 50)


def pause():
    input("\n(press Enter to continue) ")


def create_new_id(conn, table, id_col, where_sql="", params=()):
    sql = f"SELECT COALESCE(MAX({id_col}),0)+1 FROM {table} {where_sql}"
    with conn.cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchone()[0]

#forces choosing of a number, prints row
def choose_row(rows, render, prompt="Choose a number (0 = cancel): "):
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

