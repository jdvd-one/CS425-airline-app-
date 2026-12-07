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
    # Prevents the user to input an email address when logging into an account

    try:   
        with conn.cursor() as cur:
            cur.execute("SELECT name FROM Customer WHERE email = %s", (email,))
            row = cur.fetchone() 

        conn.commit()
            
        if row:
            print(f"Welcome back, {row[0]}.")
            return email
        print("No customer with that email — register first (option 1).")
        return None
        
    except Exception as e:
        conn.rollback()
        print("Login failed:", _err(e))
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
    # Prevents user from leaving any fields empty while registering     

    if @ not in email:
        print ("Invalid email address.")
        return
    # Prevents user from entering an invalid email address while registering

    if len(home) != 3:
        print ("Invalid airport code. The home airport you register with your account must be 3 letters long.")
        return
    # Prevents user from entering an invalid home airport code while registering
    
    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO Customer(email, name, home_airport) VALUES (%s, %s, %s)",
                (email, name, home),
            )
        conn.commit()
        print(f"Registered {email}. You can now log in.")

    except Exception as e:
        conn.rollback()
        print("Registration failed:", _err(e))
    
    except psycopg2.errors.UniqueViolation:
        conn.rollback()
        print("An account with that email already exists. Please use a different email.")
    # Prevents the existence of two accounts with the same email address in the database
    
    except psycopg2.Error as e:
        conn.rollback()
        print("Registration failed:", _err(e))

