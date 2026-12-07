#the "profile" aspect here has to deal with customer cards and addresses mainly
from main2 import choose_row, create_new_id


#pulls the primary message out of a psycopg2 error if it occurs
def _err(e):
    return getattr(getattr(e, "diag", None), "message_primary", None) or str(e).strip()


#shared helpers — every function below was repeating these same few patterns
def _fetch(conn, sql, params):
    with conn.cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchall()


#runs one INSERT/UPDATE/DELETE: commit if it works, roll back and explain if not
def _write(conn, sql, params, ok_msg, fail_msg):
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params)
        conn.commit()
        print(ok_msg)
    except Exception as e:
        conn.rollback()
        print(fail_msg, _err(e))


#let the user choose from a list, or return None if the list is empty
def _pick(rows, label, prompt):
    return choose_row(rows, label, prompt) if rows else None


#one menu loop shared by addresses and cards; actions maps a letter to a function
def _menu(title, conn, email, actions):
    while True:
        print(f"\n  {title}:  a) list  b) add  c) edit  d) delete  0) back")
        c = input("  > ").strip().lower()
        if c == "0":
            return
        if c in actions:
            actions[c](conn, email)


def _addr_label(r):
    return f"#{r[0]} {r[1]}, {r[2]}"


def _card_label(r):
    return f"{r[0]} ({r[1]})"


#everything having to with addresses
def addresses_menu(conn, email):
    _menu("Addresses", conn, email, {"a": list_addresses, "b": add_address,
                                     "c": edit_address, "d": delete_address})


def list_addresses(conn, email):
    rows = _fetch(conn, """SELECT address_id, street, city, state, zipcode, country
                           FROM Address WHERE customer_email = %s
                           ORDER BY address_id""", (email,))
    if not rows:
        print("  (no addresses yet)")
    for r in rows:
        print(f"  #{r[0]}: {r[1]}, {r[2]}, {r[3] or '-'} {r[4]}, {r[5]}")
    return rows


def add_address(conn, email):
    nid = create_new_id(conn, "Address", "address_id",
                        "WHERE customer_email=%s", (email,))
    street  = input("Street: ").strip()
    city    = input("City: ").strip()
    state   = input("State (blank if none): ").strip() or None
    zipcode = input("Zipcode: ").strip()
    country = input("Country: ").strip()
    _write(conn, """INSERT INTO Address
        (customer_email,address_id,street,city,state,zipcode,country)
        VALUES (%s,%s,%s,%s,%s,%s,%s)""",
        (email, nid, street, city, state, zipcode, country),
        f"Added address #{nid}.", "Could not add address:")


def edit_address(conn, email):
    pick = _pick(list_addresses(conn, email), _addr_label, "Edit which (0=cancel): ")
    if not pick:
        return
    print("New values (blank = keep current).")
    #pick[1:] lines up with these field names, so one loop replaces five input lines
    fields = ("Street", "City", "State", "Zipcode", "Country")
    new = [input(f"{f} [{old or '-'}]: ").strip() or old
           for f, old in zip(fields, pick[1:])]
    _write(conn, """UPDATE Address
        SET street=%s, city=%s, state=%s, zipcode=%s, country=%s
        WHERE customer_email=%s AND address_id=%s""",
        (*new, email, pick[0]), "Updated.", "Update failed:")


#db blocks deletion if the address is a card's billing address, so we just catch the exception and print a message
def delete_address(conn, email):
    pick = _pick(list_addresses(conn, email), _addr_label, "Delete which (0=cancel): ")
    if pick:
        _write(conn, "DELETE FROM Address WHERE customer_email=%s AND address_id=%s",
               (email, pick[0]), "Deleted.",
               "Could not delete (is it a card's billing address?):")


#the next couple functions specifically deal with the cards on a profile
def cards_menu(conn, email):
    _menu("Cards", conn, email, {"a": list_cards, "b": add_card,
                                 "c": edit_card, "d": delete_card})


def list_cards(conn, email):
    """CRUD: RETRIEVE"""
    rows = _fetch(conn, """SELECT card_number, cardholder_name, billing_address_id
                           FROM CreditCard WHERE customer_email=%s
                           ORDER BY card_number""", (email,))
    if not rows:
        print("  (no cards yet)")
    for r in rows:
        print(f"  {r[0]}  {r[1]}  (billing addr #{r[2]})")
    return rows


#for this, billing address must be one of the customer's own, so we list the addresses and let them choose one
def add_card(conn, email):
    addrs = list_addresses(conn, email)
    if not addrs:
        print("Add an address first — it becomes the card's billing address.")
        return
    pick = choose_row(addrs, _addr_label, "Billing address (0=cancel): ")
    if not pick:
        return
    card_number = input("Card number: ").strip()
    holder      = input("Cardholder name: ").strip()
    _write(conn, """INSERT INTO CreditCard
        (card_number,cardholder_name,customer_email,billing_address_id)
        VALUES (%s,%s,%s,%s)""", (card_number, holder, email, pick[0]),
        "Card added.", "Could not add card:")


def edit_card(conn, email):
    pick = _pick(list_cards(conn, email), _card_label, "Edit which (0=cancel): ")
    if not pick:
        return
    holder = input(f"Cardholder name [{pick[1]}]: ").strip() or pick[1]
    ba = _pick(list_addresses(conn, email), _addr_label,
               f"New billing address [#{pick[2]}] (0=keep): ")
    billing = ba[0] if ba else pick[2]
    _write(conn, """UPDATE CreditCard SET cardholder_name=%s, billing_address_id=%s
        WHERE card_number=%s AND customer_email=%s""",
        (holder, billing, pick[0], email), "Updated.", "Update failed:")


#for this the db should block deletion if the card is used on a booking, so we just catch the exception and print a message
def delete_card(conn, email):
    pick = _pick(list_cards(conn, email), _card_label, "Delete which (0=cancel): ")
    if pick:
        _write(conn, "DELETE FROM CreditCard WHERE card_number=%s AND customer_email=%s",
               (pick[0], email), "Deleted.",
               "Could not delete (is it used on a booking?):")
        