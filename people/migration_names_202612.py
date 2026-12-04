from flask import has_request_context, session

from database import get_database

def migrate_names():
    if not has_request_context():
        return

    db = get_database(session["db_session_id"])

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
            print(f"Person: {person['first_name']} {person['surname']}; name uploaded multiple times")
            continue

        name = name[0]
        person_update = {
            '$set': {'name': name['_id']},
            '$unset': {'first_name': "", 'surname': ""}
        }
        if 'committee_email' in person.keys():
            person_update['$unset']['committee_email'] = ""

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
