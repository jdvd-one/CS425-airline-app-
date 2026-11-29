#the "profile" aspect here has to deal with customer cards and addresses mainly
from main2 import choose_row, create_new_id


def _err(e):
    return getattr(getattr(e, "diag", None), "message_primary", None) or str(e).strip()


#everything having to with addresses
def addresses_menu(conn, email):
    while True:
        print("\n  Addresses:  a) list  b) add  c) edit  d) delete  0) back")
        c = input("  > ").strip().lower()
        if   c == "a": list_addresses(conn, email)
        elif c == "b": add_address(conn, email)
        elif c == "c": edit_address(conn, email)
        elif c == "d": delete_address(conn, email)
        elif c == "0": return


def list_addresses(conn, email):
    with conn.cursor() as cur:
        cur.execute("""SELECT address_id, street, city, state, zipcode, country
                       FROM Address WHERE customer_email = %s
                       ORDER BY address_id""", (email,))
        rows = cur.fetchall()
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
    try:
        with conn.cursor() as cur:
            cur.execute("""INSERT INTO Address
                (customer_email,address_id,street,city,state,zipcode,country)
                VALUES (%s,%s,%s,%s,%s,%s,%s)""",
                (email, nid, street, city, state, zipcode, country))
        conn.commit()
        print(f"Added address #{nid}.")
    except Exception as e:
        conn.rollback()
        print("Could not add address:", _err(e))


def edit_address(conn, email):
    rows = list_addresses(conn, email)
    if not rows:
        return
    pick = choose_row(rows, lambda r: f"#{r[0]} {r[1]}, {r[2]}", "Edit which (0=cancel): ")
    if not pick:
        return
    print("New values (blank = keep current).")
    street  = input(f"Street [{pick[1]}]: ").strip() or pick[1]
    city    = input(f"City [{pick[2]}]: ").strip() or pick[2]
    state   = input(f"State [{pick[3] or '-'}]: ").strip() or pick[3]
    zipcode = input(f"Zipcode [{pick[4]}]: ").strip() or pick[4]
    country = input(f"Country [{pick[5]}]: ").strip() or pick[5]
    try:
        with conn.cursor() as cur:
            cur.execute("""UPDATE Address
                SET street=%s, city=%s, state=%s, zipcode=%s, country=%s
                WHERE customer_email=%s AND address_id=%s""",
                (street, city, state, zipcode, country, email, pick[0]))
        conn.commit()
        print("Updated.")
    except Exception as e:
        conn.rollback()
        print("Update failed:", _err(e))

#db blocks deletion if the address is a card's billing address, so we just catch the exception and print a message
def delete_address(conn, email):
    rows = list_addresses(conn, email)
    if not rows:
        return
    pick = choose_row(rows, lambda r: f"#{r[0]} {r[1]}, {r[2]}", "Delete which (0=cancel): ")
    if not pick:
        return
    try:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM Address WHERE customer_email=%s AND address_id=%s",
                        (email, pick[0]))
        conn.commit()
        print("Deleted.")
    except Exception as e:
        conn.rollback()
        print("Could not delete (is it a card's billing address?):", _err(e))


#the next couple functions specifically deal with the cards on a profile
def cards_menu(conn, email):
    while True:
        print("\n  Cards:  a) list  b) add  c) edit  d) delete  0) back")
        c = input("  > ").strip().lower()
        if   c == "a": list_cards(conn, email)
        elif c == "b": add_card(conn, email)
        elif c == "c": edit_card(conn, email)
        elif c == "d": delete_card(conn, email)
        elif c == "0": return


def list_cards(conn, email):
    """CRUD: RETRIEVE"""
    with conn.cursor() as cur:
        cur.execute("""SELECT card_number, cardholder_name, billing_address_id
                       FROM CreditCard WHERE customer_email=%s
                       ORDER BY card_number""", (email,))
        rows = cur.fetchall()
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
    pick = choose_row(addrs, lambda r: f"#{r[0]} {r[1]}, {r[2]}", "Billing address (0=cancel): ")
    if not pick:
        return
    card_number = input("Card number: ").strip()
    holder      = input("Cardholder name: ").strip()
    try:
        with conn.cursor() as cur:
            cur.execute("""INSERT INTO CreditCard
                (card_number,cardholder_name,customer_email,billing_address_id)
                VALUES (%s,%s,%s,%s)""", (card_number, holder, email, pick[0]))
        conn.commit()
        print("Card added.")
    except Exception as e:
        conn.rollback()
        print("Could not add card:", _err(e))


def edit_card(conn, email):
    cards = list_cards(conn, email)
    if not cards:
        return
    pick = choose_row(cards, lambda r: f"{r[0]} ({r[1]})", "Edit which (0=cancel): ")
    if not pick:
        return
    holder = input(f"Cardholder name [{pick[1]}]: ").strip() or pick[1]
    addrs = list_addresses(conn, email)
    ba = choose_row(addrs, lambda r: f"#{r[0]} {r[1]}",
                    f"New billing address [#{pick[2]}] (0=keep): ")
    billing = ba[0] if ba else pick[2]
    try:
        with conn.cursor() as cur:
            cur.execute("""UPDATE CreditCard SET cardholder_name=%s, billing_address_id=%s
                WHERE card_number=%s AND customer_email=%s""",
                (holder, billing, pick[0], email))
        conn.commit()
        print("Updated.")
    except Exception as e:
        conn.rollback()
        print("Update failed:", _err(e))

#for this the db should block deletion if the card is used on a booking, so we just catch the exception and print a message
def delete_card(conn, email):
    cards = list_cards(conn, email)
    if not cards:
        return
    pick = choose_row(cards, lambda r: f"{r[0]} ({r[1]})", "Delete which (0=cancel): ")
    if not pick:
        return
    try:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM CreditCard WHERE card_number=%s AND customer_email=%s",
                        (pick[0], email))
        conn.commit()
        print("Deleted.")
    except Exception as e:
        conn.rollback()
        print("Could not delete (is it used on a booking?):", _err(e))

