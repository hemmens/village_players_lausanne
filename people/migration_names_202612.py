from flask import has_request_context, session

from database import get_database

def migrate_names():
    if not has_request_context():
        return

    db = get_database(session["db_session_id"])

    names = db.names.find({})
    if bool(names):
        print("Names already contains records")
    else:
        people = db.people.find({})
        db.names.insert_many(
            [
                {
                    'first_name': person.first_name,
                    'surname': person.surname,
                }
                for person in people
            ]
        )

    for person in people:
        name = db.names.find(
            {
                'first_name': person.first_name,
                'surname': person.surname,
            }
        )
        if len(name) == 0:
            print(f"Person: {person.first_name} {person.surname}; name not uploaded")
            continue
        if len(name) >= 2:
            print(f"Person: {person.first_name} {person.surname}; name uploaded multiple times")
            continue

        person_update = {
            '$set': {'name': name._id},
            '$unset': {'first_name': "", 'surname': ""}
        }
        if 'committee_email' in person.keys():
            result = db.names.update_one(
                {'_id': name._id},
                {'$set': {'committee_email': person.committee_email}}
            )
            if result.modified_count == 0:
                print(
                    f"Person: {person.first_name} {person.surname}; committee email upload failed"
                )
                continue

            person_update['$unset']['committee_email'] = ""

        result = db.people.update_one({'_id': person._id}, person_update)
        if result.modified_count == 0:
            print(f"Person: {person.first_name} {person.surname}; person update failed")

        message = f"Person: {person.first_name} {person.surname}; Updates: "

        result = db.castcrew.update_many(
            {'person': person._id},
            {'$set': {'person': name._id}}
        )
        message += f"Cast/Crew ({result.modified_count}); "

        result = db.committee.update_many(
            {'holder': person._id},
            {'$set': {'holder': name._id}}
        )
        message += f"Committee ({result.modified_count}); "

        result = db.members.update_many(
            {'person': person._id},
            {'$set': {'person': name._id}}
        )
        message += f"Member ({result.modified_count}); "

        result = db.transactions.update_many(
            {'Recipient': person._id},
            {'$set': {'Recipient': name._id}}
        )
        message += f"Transaction ({result.modified_count})"

        print(message)
