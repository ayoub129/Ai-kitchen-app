import os
from dotenv import load_dotenv

load_dotenv() 

#Database connection parameters

DB_TYPE = os.getenv('DB_TYPE')
DB_NAME = os.getenv('DB_NAME')
DB_USER = os.getenv('DB_USER')
DB_PASSWORD = os.getenv('DB_PASSWORD')

if DB_TYPE == 'sqlite':
    DATABASE_URL = f"sqlite:///./{DB_NAME}"
else:
    # Example for PostgreSQL (adjust as needed)
    DATABASE_URL = f"{DB_TYPE}://{DB_USER}:{DB_PASSWORD}@localhost/{DB_NAME}"

#Token Parameters
SECRET_KEY = os.getenv('SECRET_KEY')
ALGORITHM = os.getenv('ALGORITHM')

#PAYPAL 

PAYPAL_CLIENT_ID = os.getenv('PAYPAL_CLIENT_ID')
PAYPAL_SECRET = os.getenv('PAYPAL_SECRET') 
PAYPAL_MODE = os.getenv('PAYPAL_MODE')  