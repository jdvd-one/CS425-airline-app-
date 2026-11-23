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
