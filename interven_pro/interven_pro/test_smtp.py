import smtplib
from getpass import getpass

user = input("Adresse Gmail : ").strip()
mdp = getpass("Mot de passe d'application (16 caractères, sans espaces) : ").replace(" ", "")

s = smtplib.SMTP("smtp.gmail.com", 587, timeout=20)
s.set_debuglevel(1)
s.ehlo()
s.starttls()
s.ehlo()
s.login(user, mdp)
print("OK : connexion réussie")
s.quit()
print("Longueur du mot de passe :", len(mdp))