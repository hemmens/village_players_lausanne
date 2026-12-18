import os
from pymongo.mongo_client import MongoClient
from pymongo.server_api import ServerApi
from dotenv import load_dotenv

load_dotenv()

uri = os.getenv("URI_TEMPLATE", "")
username = os.getenv("USERNAME_ADMIN")
password = os.getenv("PASSWORD_ADMIN")
uri_pw = uri.replace("{{user}}", username).replace("{{pw}}", password)

client = MongoClient(uri_pw, server_api=ServerApi('1'), serverSelectionTimeoutMS=5000)

print(f"Ping: {client.admin.command("ping")}")
db = client.myDatabase
people = {
    x['_id']: {
        'first_name': x['first_name'],
        'surname': x['surname'],
        'committee_email': x.get('committee_email')
    }
    for x in db.people.find()
}
for _, value in people.items():
    if value['committee_email'] is None:
        del value['committee_email']
print(people)


client.close()
