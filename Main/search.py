#this is the flight search mentioned in the requirements, which is a bit more complex than the other modules. It has a few helper functions and a main flow function at the bottom. The main flow is run() which is called from main.py when the user chooses to search for flights. It prompts for origin, destination, date, and optional limits, then calls find_connections() to get a list of Connection objects. It then displays the results and allows the user to view details and book a flight.
from datetime import timedelta
from main2 import choose_row
import booking

#one class to give a single search result, which is a list of legs, plus totals
class Connection:
    def __init__(self, legs):
        self.legs = legs
        self.total_economy = sum(l["econ_price"] for l in legs)
        self.total_first   = sum(l["first_price"] for l in legs)
        self.total_length  = legs[-1]["arrival_time"] - legs[0]["departure_time"]
        self.economy_ok = all(l["econ_left"] > 0 for l in legs)   # seat in EVERY leg
        self.first_ok   = all(l["first_left"] > 0 for l in legs)

    def cheapest_available(self):
        opts = []
        if self.economy_ok: opts.append(self.total_economy)
        if self.first_ok:   opts.append(self.total_first)
        return min(opts) if opts else None


#these are to help the query and the structure
def _enrich(conn, ac, fn, fd, dep, dest, dep_t, arr_t):
    """Turn a flight row into a leg dict with its prices and seats-left."""
    with conn.cursor() as cur:
        cur.execute("""SELECT p.class, p.amount, s.seats_left
                       FROM Price p
                       JOIN available_seats s
                         USING (airline_code, flight_number, flight_date, class)
                       WHERE p.airline_code=%s AND p.flight_number=%s AND p.flight_date=%s""",
                    (ac, fn, fd))
        px = {cls: (amt, left) for cls, amt, left in cur.fetchall()}
    return {
        "airline_code": ac, "flight_number": fn, "flight_date": fd,
        "departure_airport": dep, "destination_airport": dest,
        "departure_time": dep_t, "arrival_time": arr_t,
        "econ_price": px["Economy"][0], "econ_left": px["Economy"][1],
        "first_price": px["First"][0], "first_left": px["First"][1],
    }


def _direct(conn, origin, dest, date):
    with conn.cursor() as cur:
        cur.execute("""SELECT airline_code, flight_number, flight_date,
                              departure_airport, destination_airport,
                              departure_time, arrival_time
                       FROM Flight
                       WHERE departure_airport=%s AND destination_airport=%s
                         AND flight_date=%s""", (origin, dest, date))
        rows = cur.fetchall()
    return [Connection([_enrich(conn, *r)]) for r in rows]


def _one_stop(conn, origin, dest, date):
    with conn.cursor() as cur:
        cur.execute("""SELECT f1.airline_code,f1.flight_number,f1.flight_date,
                              f1.departure_airport,f1.destination_airport,
                              f1.departure_time,f1.arrival_time,
                              f2.airline_code,f2.flight_number,f2.flight_date,
                              f2.departure_airport,f2.destination_airport,
                              f2.departure_time,f2.arrival_time
                       FROM Flight f1
                       JOIN Flight f2
                         ON f2.departure_airport = f1.destination_airport
                        AND f2.departure_time >= f1.arrival_time + interval '45 minutes'
                        AND f2.departure_time <= f1.arrival_time + interval '6 hours'
                       WHERE f1.departure_airport=%s AND f2.destination_airport=%s
                         AND f1.flight_date=%s""", (origin, dest, date))
        rows = cur.fetchall()
    out = []
    for r in rows:
        leg1 = _enrich(conn, *r[0:7])
        leg2 = _enrich(conn, *r[7:14])
        out.append(Connection([leg1, leg2]))
    return out


def find_connections(conn, origin, dest, date, limits=None):
    """Return a sorted list[Connection] (direct + one-stop) meeting the limits."""
    limits = limits or {}
    conns = _direct(conn, origin, dest, date) + _one_stop(conn, origin, dest, date)
    # Req 4.3: drop fully-booked itineraries (no class available on every leg).
    conns = [c for c in conns if c.economy_ok or c.first_ok]
    if limits.get("max_hours"):
        cap = timedelta(hours=limits["max_hours"])
        conns = [c for c in conns if c.total_length <= cap]
    if limits.get("max_price") is not None:
        conns = [c for c in conns
                 if c.cheapest_available() is not None
                 and c.cheapest_available() <= limits["max_price"]]
    if limits.get("order_by") == "length":
        conns.sort(key=lambda c: c.total_length)
    else:                                   # default: cheapest bookable fare
        conns.sort(key=lambda c: c.cheapest_available())
    if limits.get("max_count"):
        conns = conns[: limits["max_count"]]
    return conns


#the next couple is just the display 
def _fmt_len(td):
    m = int(td.total_seconds() // 60)
    return f"{m // 60}h {m % 60:02d}m"


def _describe(c):
    path = c.legs[0]["departure_airport"]
    for l in c.legs:
        path += f" -> {l['destination_airport']}"
    stops = "nonstop" if len(c.legs) == 1 else f"{len(c.legs) - 1} stop"
    econ  = f"Econ ${c.total_economy:.0f}" if c.economy_ok else "Econ sold out"
    first = f"First ${c.total_first:.0f}" if c.first_ok else "First sold out"
    return f"{path}  ({stops}, {_fmt_len(c.total_length)})  {econ} | {first}"


def _show_detail(c):
    print("\n  Itinerary:")
    for i, l in enumerate(c.legs, 1):
        leg_len = _fmt_len(l["arrival_time"] - l["departure_time"])
        print(f"   Leg {i}: {l['airline_code']}{l['flight_number']}  "
              f"{l['departure_airport']} {l['departure_time']:%Y-%m-%d %H:%M} -> "
              f"{l['destination_airport']} {l['arrival_time']:%H:%M}  ({leg_len})  "
              f"Econ ${l['econ_price']:.0f} / First ${l['first_price']:.0f}")
    print(f"   Total {_fmt_len(c.total_length)}  |  "
          f"Econ ${c.total_economy:.0f} / First ${c.total_first:.0f}")


#flow which should be prompt then search then show then book
def run(conn, email):
    origin = input("From (IATA): ").strip().upper()
    dest   = input("To (IATA): ").strip().upper()
    date   = input("Date (YYYY-MM-DD): ").strip()

    limits = {}
    mc = input("Max # connections (blank=all): ").strip()
    if mc.isdigit():
        limits["max_count"] = int(mc)
    mh = input("Max trip length in hours (blank=any): ").strip()
    if mh:
        try: limits["max_hours"] = float(mh)
        except ValueError: pass
    mp = input("Max price (blank=any): ").strip()
    if mp:
        try: limits["max_price"] = float(mp)
        except ValueError: pass
    ob = input("Order by [price/length] (default price): ").strip().lower()
    limits["order_by"] = "length" if ob == "length" else "price"

    results = find_connections(conn, origin, dest, date, limits)
    if not results:
        print("No connections found.")
        return
    print(f"\n{len(results)} connection(s):")
    chosen = choose_row(results, _describe, "\nPick one to view/book (0=cancel): ")
    if not chosen:
        return
    _show_detail(chosen)

    classes = ([ "Economy" ] if chosen.economy_ok else []) + \
              ([ "First" ]   if chosen.first_ok   else [])
    if not classes:
        print("This connection is fully booked.")
        return
    cls = choose_row(classes, lambda x: x, "Book which class (0=cancel): ")
    if cls:
        booking.book(conn, email, chosen, cls)

