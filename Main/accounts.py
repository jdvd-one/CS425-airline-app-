#this is to register and log in users, and to handle errors
import psycopg2

#pulls the primary message out of a psycopg2 error if it occurs
def _err(e):
    return getattr(getattr(e, "diag", None), "message_primary", None) or str(e).strip()

#this function is to log in a user, and if they are not registered, it will prompt them to register first
def login(conn):
    email = input("Email: ").strip()

    if not email:
        print("Email cannot be empty")
        return None

    try:   
        with conn.cursor() as cur:
            cur.execute("SELECT name FROM Customer WHERE email = %s", (email,))
            row = cur.fetchone() 
        if row:
            print(f"Welcome back, {row[0]}.")
            return email
        print("No customer with that email — register first (option 1).")
        return None
    except psycopg2.Error as e:
        conn.rollback()
        print("Login failed:", _err(e))
        return None

#inserting a new customer
def register(conn):
    email = input("Email: ").strip()
    name = input("Name: ").strip()
    home = input("Home airport (3-letter IATA): ").strip().upper()

    if not email or not name or not home:
        print("All fields are required to register an account.")
        return

    if @ not in email:
        print ("Invalid email address.")
        return

    if len(home) != 3:
        print ("Invalid airport code. The home airport you register with your account must be 3 letters long.")
        return
    
    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO Customer(email, name, home_airport) VALUES (%s, %s, %s)",
                (email, name, home),
            )
        conn.commit()
        print(f"Registered {email}. You can now log in.")
    except psycopg2.Error as e:
        conn.rollback()
        print("Registration failed:", _err(e))

