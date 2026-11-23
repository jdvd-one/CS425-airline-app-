import sys
import psycopg2
import config
#import the other files: accounts, bookings, etc. after completion
#add in an additional file that connects --> will host things like the name and such and will keep main from being too crowded. can add 

def connect():
    try:
        return psycopg2.connect(**config.DB)
    except psycopg2.OperationalError as e:
        print("Could not connect to the database. Check app/config.py and that "
              "PostgreSQL is running, and that you loaded DDL/schema.sql.\n", e)
        sys.exit(1)

def main():
    conn = connect()
    current = None  # the logged-in customer's email
    while True:
        clear(); logo()
        if current is None:
            print("\n  1) Register")
            print("  2) Log in")
            print("  0) Exit")
            choice = input("\n> ").strip()
            if   choice == "1": accounts.register(conn)
            elif choice == "2": current = accounts.login(conn)
            elif choice == "0": break
            else: print("Invalid option.")
        else:
            print(f"\n  Logged in as {current}")
            print("  3) My addresses")
            print("  4) My credit cards")
            print("  5) Search flights & book")
            print("  6) My bookings")
            print("  9) Log out")
            print("  0) Exit")
            choice = input("\n> ").strip()
            if   choice == "3": profile.addresses_menu(conn, current)
            elif choice == "4": profile.cards_menu(conn, current)
            elif choice == "5": search.run(conn, current)
            elif choice == "6": bookings.menu(conn, current)
            elif choice == "9": current = None
            elif choice == "0": break
            else: print("Invalid option. Please try again.")
        pause()
    conn.close()
    print("Goodbye. Have a nice day!")


#done with main for now