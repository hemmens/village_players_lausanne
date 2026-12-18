"""
This migration removes first name, surname, gender, and committee email from the people
Collection, which includes sensitive data such as address, phone number, and personal email,
and adds them to a separate Collection for names. This allows us to alter the database
permissions so as to make the sensitive data completely unavailable while ensuring that data
that should be fully accessible, such as names, remains accessible.
"""

import os
from dotenv import load_dotenv

from pymongo.mongo_client import MongoClient
from pymongo.server_api import ServerApi

load_dotenv()

def migrate_names(client):
    try:
        client.admin.command("ping")
        print("Connection successful")
    except Exception as e:
        client.close()
        raise Exception("The following error occurred: ", e)

    db = client.myDatabase

    people = {
        x['_id']: {
            'first_name': x['first_name'],
            'surname': x['surname'],
            'committee_email': x.get('committee_email'),
            'gender': x.get('gender'),
        }
        for x in db.people.find()
    }
    for _, value in people.items():
        for field in ['committee_email', 'gender']:
            if value[field] is None:
                del value[field]

    if db.names.find_one() is not None:
        print("Names already contains records")
    else:
        db.names.insert_many([value for _, value in people.items()])

    for pid, person in people.items():
        name = [
            x for x in db.names.find({n: person[n] for n in ['first_name', 'surname']})
        ]
        if len(name) == 0:
            print(f"Person: {person['first_name']} {person['surname']}; name not uploaded")
            continue
        if len(name) >= 2:
            print(
                f"Person: {person['first_name']} {person['surname']}; name uploaded multiple times"
            )
            continue

        name = name[0]
        person_update = {
            '$set': {'name': name['_id']},
            '$unset': {'first_name': "", 'surname': ""}
        }
        for field in ['committee_email', 'gender']:
            if field in person.keys():
                person_update['$unset'][field] = ""

        result = db.people.update_one({'_id': pid}, person_update)
        if result.modified_count == 0:
            print(f"Person: {person['first_name']} {person['surname']}; person update failed")

        message = f"Person: {person['first_name']} {person['surname']}; Updates: "

        result = db.castcrew.update_many(
            {'person': pid},
            {'$set': {'person': name['_id']}}
        )
        message += f"Cast/Crew ({result.modified_count}); "

        result = db.committee.update_many(
            {'holder': pid},
            {'$set': {'holder': name['_id']}}
        )
        message += f"Committee ({result.modified_count}); "

        result = db.members.update_many(
            {'person': pid},
            {'$set': {'person': name['_id']}}
        )
        message += f"Member ({result.modified_count}); "

        result = db.transactions.update_many(
            {'Recipient': pid},
            {'$set': {'Recipient': name['_id']}}
        )
        message += f"Transaction ({result.modified_count})"

        print(message)

uri = os.getenv("URI_TEMPLATE", "")
username = os.getenv("USERNAME_ADMIN")
password = os.getenv("PASSWORD_ADMIN")
uri_pw = uri.replace("{{user}}", username).replace("{{pw}}", password)

client = MongoClient(uri_pw, server_api=ServerApi('1'), serverSelectionTimeoutMS=5000)
migrate_names(client)
client.close()
