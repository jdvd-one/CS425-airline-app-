#booking system
from main2 import choose_row


#pulls the primary message out of a psycopg2 error if it occurs
def _err(e):
    return getattr(getattr(e, "diag", None), "message_primary", None) or str(e).strip()


def book(conn, email, connection, seat_class):
    """Create ONE Booking, then one Booking_flight per leg, atomically.
    CRUD: INSERT"""
    with conn.cursor() as cur:
        cur.execute("SELECT card_number, cardholder_name FROM CreditCard "
                    "WHERE customer_email=%s ORDER BY card_number", (email,))
        cards = cur.fetchall()
    if not cards:
        print("You have no credit cards — add one first (menu 4).")
        return
    card = choose_row(cards, lambda c: f"{c[0]} ({c[1]})", "Pay with (0=cancel): ")
    if not card:
        return

    #last chance to back out before anything is written (kept from the old book_flight)
    answer = input(f"Confirm {seat_class} booking, paid with {card[0]}? (y/n): ")
    if answer.strip().lower() not in ("y", "yes"):
        print("Booking cancelled.")
        return

    try:
        with conn.cursor() as cur:
            cur.execute("INSERT INTO Booking(booking_date, customer_email) "
                        "VALUES (CURRENT_DATE, %s) RETURNING booking_id", (email,))
            bid = cur.fetchone()[0]
            for l in connection.legs:
                cur.execute("""INSERT INTO Booking_flight
                    (booking_id, airline_code, flight_number, flight_date, class, card_number)
                    VALUES (%s,%s,%s,%s,%s,%s)""",
                    (bid, l["airline_code"], l["flight_number"], l["flight_date"],
                     seat_class, card[0]))
        conn.commit()
        print(f"Booked! Confirmation #{bid} — {seat_class}, "
              f"{len(connection.legs)} flight(s).")
    except Exception as e:
        conn.rollback()           # a mid-way failure cancels the whole booking
        print("Booking failed:", _err(e))
        