from passlib.context import CryptContext

# Creating a cryptographic context for hashing and verifying passwords
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Function to hash a password
def hash_password(password: str) -> str:
    """
    Hash a plain-text password using bcrypt.
    """
    return pwd_context.hash(password)

# Function to verify a password against a hashed password
def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    Verify if the plain-text password matches the hashed password.
    """
    return pwd_context.verify(plain_password, hashed_password)
