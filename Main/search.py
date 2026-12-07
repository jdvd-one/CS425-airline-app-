"deals in finding flights and showing them to the user, plus letting the user book one.  CRUD: RETRIEVE"
from datetime import timedelta
from main2 import choose_row, yes_no, ask_date
import booking

MAX_LEGS = 3                 # up to 2 stops; raise for deeper multi-stop routing
MIN_LAYOVER = "45 minutes"
MAX_LAYOVER = "6 hours"


class Connection:
    """One search result = an ordered list of flight legs, plus totals."""
    def __init__(self, legs):
        self.legs = legs
        self.total_economy = sum(l["econ_price"] for l in legs)
        self.total_first   = sum(l["first_price"] for l in legs)
        self.total_length  = legs[-1]["arrival_time"] - legs[0]["departure_time"]
        self.economy_ok = all(l["econ_left"] > 0 for l in legs)   # seat on EVERY leg
        self.first_ok   = all(l["first_left"] > 0 for l in legs)
        self.min_econ_left  = min(l["econ_left"] for l in legs)   # bottleneck leg
        self.min_first_left = min(l["first_left"] for l in legs)

    def cheapest_available(self):
        opts = []
        if self.economy_ok: opts.append(self.total_economy)
        if self.first_ok:   opts.append(self.total_first)
        return min(opts) if opts else None


# --------------------------------------------------------------- query helpers
def _airport_exists(conn, code):
    with conn.cursor() as cur:
        cur.execute("SELECT 1 FROM Airport WHERE iata_location=%s", (code,))
        return cur.fetchone() is not None


def _ask_airport(conn, prompt):
    """Prompt until a real airport code is entered; blank cancels (returns None)."""
    while True:
        code = input(prompt).strip().upper()
        if not code:
            return None
        if _airport_exists(conn, code):
            return code
        print(f"  no airport '{code}' — check the 3-letter code (blank to cancel)")


def _find_paths(conn, origin, dest, date, max_legs):
    """Recursive CTE: every path origin->dest of 1..max_legs flights, each next
    leg departing 45 min-6 h after the previous arrives, no airport revisited.
    Returns a list of leg-key lists like ['AA|101|2026-12-01', 'AA|202|...']."""
    with conn.cursor() as cur:
        cur.execute(f"""
        WITH RECURSIVE route AS (
            SELECT f.airline_code, f.flight_number, f.flight_date,
                   f.destination_airport AS current_airport,
                   f.arrival_time        AS last_arrival,
                   1 AS num_legs,
                   ARRAY[f.airline_code||'|'||f.flight_number||'|'||f.flight_date] AS legs,
                   ARRAY[f.departure_airport::text, f.destination_airport::text] AS visited
            FROM Flight f
            WHERE f.departure_airport = %s AND f.flight_date = %s
            UNION ALL
            SELECT n.airline_code, n.flight_number, n.flight_date,
                   n.destination_airport, n.arrival_time,
                   r.num_legs + 1,
                   r.legs || (n.airline_code||'|'||n.flight_number||'|'||n.flight_date),
                   r.visited || n.destination_airport::text
            FROM route r
            JOIN Flight n
              ON n.departure_airport = r.current_airport
             AND n.departure_time >= r.last_arrival + interval '{MIN_LAYOVER}'
             AND n.departure_time <= r.last_arrival + interval '{MAX_LAYOVER}'
             AND NOT (n.destination_airport::text = ANY(r.visited))
            WHERE r.num_legs < %s
        )
        SELECT legs FROM route WHERE current_airport = %s ORDER BY num_legs
        """, (origin, date, max_legs, dest))
        return [row[0] for row in cur.fetchall()]


def _leg(conn, ac, fn, fd):
    """Full leg dict (airports, times, both prices, both seats-left) for one flight."""
    with conn.cursor() as cur:
        cur.execute("""
            SELECT f.departure_airport, f.destination_airport,
                   f.departure_time, f.arrival_time,
                   pe.amount, pf.amount, se.seats_left, sf.seats_left
            FROM Flight f
            JOIN Price pe ON (pe.airline_code,pe.flight_number,pe.flight_date)=
                             (f.airline_code,f.flight_number,f.flight_date) AND pe.class='Economy'
            JOIN Price pf ON (pf.airline_code,pf.flight_number,pf.flight_date)=
                             (f.airline_code,f.flight_number,f.flight_date) AND pf.class='First'
            JOIN available_seats se ON (se.airline_code,se.flight_number,se.flight_date,se.class)=
                             (f.airline_code,f.flight_number,f.flight_date,'Economy')
            JOIN available_seats sf ON (sf.airline_code,sf.flight_number,sf.flight_date,sf.class)=
                             (f.airline_code,f.flight_number,f.flight_date,'First')
            WHERE f.airline_code=%s AND f.flight_number=%s AND f.flight_date=%s
        """, (ac, fn, fd))
        dep, dest, dep_t, arr_t, ep, fp, el, fl = cur.fetchone()
    return {"airline_code": ac, "flight_number": fn, "flight_date": fd,
            "departure_airport": dep, "destination_airport": dest,
            "departure_time": dep_t, "arrival_time": arr_t,
            "econ_price": ep, "first_price": fp, "econ_left": el, "first_left": fl}


def find_connections(conn, origin, dest, date, limits=None):
    """Return a sorted list[Connection] meeting the user's limits."""
    limits = limits or {}
    paths = _find_paths(conn, origin, dest, date, limits.get("max_legs", MAX_LEGS))
    conns = []
    for path in paths:
        legs = []
        for key in path:
            ac, fn, fd = key.split("|")
            legs.append(_leg(conn, ac, int(fn), fd))
        conns.append(Connection(legs))
    # Req 4.3: exclude fully-booked itineraries (no class available on every leg).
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
    else:
        conns.sort(key=lambda c: c.cheapest_available())
    if limits.get("max_count"):
        conns = conns[: limits["max_count"]]
    return conns


# ------------------------------------------------------------------- display
def _fmt_len(td):
    m = int(td.total_seconds() // 60)
    return f"{m // 60}h {m % 60:02d}m"


def _describe(c):
    path = c.legs[0]["departure_airport"]
    for l in c.legs:
        path += f" -> {l['destination_airport']}"
    nstops = len(c.legs) - 1
    stops = "nonstop" if nstops == 0 else f"{nstops} stop" + ("s" if nstops > 1 else "")
    econ  = (f"Econ ${c.total_economy:.0f} ({c.min_econ_left} seat"
             f"{'s' if c.min_econ_left != 1 else ''} left)") if c.economy_ok else "Econ sold out"
    first = f"First ${c.total_first:.0f} ({c.min_first_left} left)" if c.first_ok else "First sold out"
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


# ----------------------------------------------------------------------- flow
def _ask_limits():
    limits = {}
    mc = input("Max # connections (blank=all): ").strip()
    if mc.isdigit():
        limits["max_count"] = int(mc)
    mh = input("Max trip length in hours (blank=any): ").strip()
    if mh:
        try: limits["max_hours"] = float(mh)
        except ValueError: print("  (ignoring invalid number)")
    mp = input("Max price (blank=any): ").strip()
    if mp:
        try: limits["max_price"] = float(mp)
        except ValueError: print("  (ignoring invalid number)")
    ob = input("Order by [price/length] (default price): ").strip().lower()
    limits["order_by"] = "length" if ob == "length" else "price"
    return limits


def _search_and_book(conn, email, origin, dest, date, limits, label):
    """Search one direction, show results, let the user view a detail and book."""
    print(f"\n===== {label}: {origin} -> {dest} on {date} =====")
    try:
        results = find_connections(conn, origin, dest, date, limits)
    except Exception as e:
        conn.rollback()
        print("Search error:", getattr(getattr(e, "diag", None), "message_primary", None) or e)
        return
    if not results:
        print("No connections found.")
        return
    print(f"{len(results)} connection(s):")
    chosen = choose_row(results, _describe, "\nPick one to view/book (0=skip): ")
    if not chosen:
        return
    _show_detail(chosen)
    classes = (["Economy"] if chosen.economy_ok else []) + \
              (["First"]   if chosen.first_ok   else [])
    if not classes:
        print("This connection is fully booked.")
        return
    cls = choose_row(classes, lambda x: x, "Book which class (0=skip): ")
    if cls:
        booking.book(conn, email, chosen, cls)


def run(conn, email):
    """Prompt -> search -> show -> (optionally) book. Supports round trips and a
    search-again loop.  CRUD: RETRIEVE"""
    while True:
        origin = _ask_airport(conn, "From (IATA, blank to cancel): ")
        if not origin:
            return
        dest = _ask_airport(conn, "To (IATA): ")
        if not dest:
            return
        if origin == dest:
            print("Origin and destination must differ.")
            if yes_no("Search again? (y/n): "):
                continue
            return
        out_date = ask_date("Outbound date (YYYY-MM-DD): ")
        round_trip = yes_no("Round trip? (y/n): ")
        ret_date = ask_date("Return date (YYYY-MM-DD): ") if round_trip else None
        limits = _ask_limits()

        _search_and_book(conn, email, origin, dest, out_date, limits, "OUTBOUND")
        if round_trip:
            _search_and_book(conn, email, dest, origin, ret_date, limits, "RETURN")

        if not yes_no("\nAnother search? (y/n): "):
            return