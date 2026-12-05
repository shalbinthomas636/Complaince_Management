import mysql.connector

def get_db_connection():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="",  # Add your WAMP MySQL password if you have one
        database="user_management"
    )
