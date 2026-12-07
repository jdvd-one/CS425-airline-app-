#this one is to actually view and book
import psycopg2

from itertools import groupby
from main2 import choose_row


def _err(e):
    return getattr(getattr(e, "diag", None), "message_primary", None) or str(e).strip()


def menu(conn, email):
    while True:
        print("\n  My bookings:  \n a) list  \n b) cancel  \n 0) back")
        c = input("  > ").strip().lower()
        if   c == "a": list_bookings(conn, email)
        elif c == "b": cancel_booking(conn, email)
        elif c == "0": return
        else:
            print("That is not a valid option. Please select one of the following options: \n a) list \n b) cancel \n 0) back ")
            # Prevents the user from choosing anything other than option 'a', 'b', or '0'


def list_bookings(conn, email):
    """CRUD: RETRIEVE  (grouped by booking)"""
    try:
        with conn.cursor() as cur:
            cur.execute("""SELECT b.booking_id, b.booking_date,
                              bf.airline_code, bf.flight_number, bf.flight_date, bf.class
                       FROM Booking b
                       JOIN Booking_flight bf ON bf.booking_id = b.booking_id
                       WHERE b.customer_email = %s
                       ORDER BY b.booking_id, bf.flight_date, bf.flight_number""",
                    (email,))
            rows = cur.fetchall()

    except Exception as e:
        conn.rollback()
        print("Unable to retrieve bookings:", err(e))
        return []
        
    if not rows:
        print("  (no bookings)")
        return []
    for bid, grp in groupby(rows, key=lambda r: r[0]):
        grp = list(grp)
        print(f"  Booking #{bid} (booked {grp[0][1]}):")
        for r in grp:
            print(f"     {r[2]}{r[3]} on {r[4]}  [{r[5]}]")
    return rows


def cancel_booking(conn, email):
    """CRUD: DELETE  (Booking_flight rows cascade-delete, releasing the seats)"""
    with conn.cursor() as cur:
        cur.execute("SELECT booking_id, booking_date FROM Booking "
                    "WHERE customer_email=%s ORDER BY booking_id", (email,))
        rows = cur.fetchall()
    if not rows:
        print("  (no bookings to cancel)")
        return
    pick = choose_row(rows, lambda r: f"Booking #{r[0]} (booked {r[1]})",
                      "Cancel which (0=cancel): ")
    if not pick:
        return
    try:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM Booking WHERE booking_id=%s AND customer_email=%s",
                        (pick[0], email))
        conn.commit()
        print(f"Booking #{pick[0]} cancelled; seats released.")
    except Exception as e:
        conn.rollback()
        print("Cancel failed:", _err(e))
    except psycopg2.Error as e:
        conn.rollback()
        print("Cancel failed:", _err(e))
        # Catches database errors

