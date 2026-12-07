#booking system
from main2 import choose_row, yes_no


def _err(e):
    return getattr(getattr(e, "diag", None), "message_primary", None) or str(e).strip()


def book(conn, email, connection, seat_class):
    """Pick a card, CONFIRM, then create one Booking + one Booking_flight per leg,
    atomically.  CRUD: INSERT"""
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

    total = connection.total_first if seat_class == "First" else connection.total_economy

    # --- explicit confirmation (Req 4.4: "select a payment method and confirm") ---
    print("\n  Please confirm your booking:")
    for i, l in enumerate(connection.legs, 1):
        print(f"    Leg {i}: {l['airline_code']}{l['flight_number']}  "
              f"{l['departure_airport']} -> {l['destination_airport']} on {l['flight_date']}")
    print(f"    Class: {seat_class}   Total: ${total:.0f}   Card: {card[0]}")
    if not yes_no("  Confirm booking? (y/n): "):
        print("  Booking cancelled — nothing was charged.")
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
        print(f"  Booked! Confirmation #{bid} — {seat_class}, "
              f"{len(connection.legs)} flight(s), ${total:.0f}.")
    except Exception as e:
        conn.rollback()                 # a mid-way failure cancels the whole booking
        print("  Booking failed:", _err(e))
