
import os
import smtplib
import ssl
import socket
from dotenv import load_dotenv

load_dotenv()

email = os.getenv("MAIL_USERNAME")
password = os.getenv("MAIL_PASSWORD")

print("Username configured:", bool(email))
print("Password configured:", bool(password))

# Prefer IPv4 for this diagnostic
original_getaddrinfo = socket.getaddrinfo

def ipv4_only(*args, **kwargs):
    results = original_getaddrinfo(*args, **kwargs)
    return [r for r in results if r[0] == socket.AF_INET]

socket.getaddrinfo = ipv4_only

try:
    print("\nConnecting to Gmail using IPv4...")

    with smtplib.SMTP_SSL(
        "smtp.gmail.com",
        465,
        timeout=20,
        context=ssl.create_default_context()
    ) as server:

        server.set_debuglevel(1)

        print("SSL connection established.")

        print("\nTesting Gmail authentication...")

        server.login(email, password)

        print("\nGMAIL AUTHENTICATION SUCCESSFUL!")

except Exception as e:
    print("\nERROR TYPE:", type(e).__name__)
    print("ERROR DETAILS:", repr(e))

finally:
    socket.getaddrinfo = original_getaddrinfo
