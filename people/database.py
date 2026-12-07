from bson.objectid import ObjectId
from flask import has_request_context, session

from database import convert_date, find_collection_link, get_database

def insert_person(first_name, surname, address, postcode, address_private, home_phone,
        home_phone_private, mobile, mobile_private, email, email_private, gender,
        gdpr, committee_email):
    if not has_request_context():
        return ""

    if not first_name or not surname:
        return "First name and surname are required"

    name_payload = {
        'first_name': first_name,
        'surname': surname
    }
    
    db = get_database(session["db_session_id"])

    if db.names.find_one(name_payload):
        return "Person already exists"

    if committee_email:
        name_payload['committee_email'] = (
            committee_email if '@' in committee_email else f'{committee_email}@villageplayers.ch'
        )
    if gender:
        name_payload['gender'] = gender

    new_name = db.names.insert_one(name_payload)

    person_payload = {'name': new_name.inserted_id}
    if address:
        person_payload['address'] = address
    if postcode:
        person_payload['postcode'] = postcode
    if address_private:
        person_payload['address_private'] = (address_private == ['private'])
    if home_phone:
        person_payload['home_phone'] = home_phone
    if home_phone_private:
        person_payload['home_phone_private'] = (home_phone_private == ['private'])
    if mobile:
        person_payload['mobile'] = mobile
    if mobile_private:
        person_payload['mobile_private'] = (mobile_private == ['private'])
    if email:
        person_payload['email'] = email
    if email_private:
        person_payload['email_private'] = (email_private == ['private'])
    if gdpr:
        person_payload['gdpr'] = convert_date(gdpr)

    new_person = db.people.insert_one(person_payload)

    return f"New person: {str(new_person.inserted_id)}; name: {str(new_name.inserted_id)}"


def update_person(person_id, first_name, surname, address, postcode, address_private,
        home_phone, home_phone_private, mobile, mobile_private, email, email_private,
        gender, gdpr, committee_email):
    if not has_request_context():
        return ""

    if not bool(person_id):
        return "Person ID is required"

    if not bool(first_name) or not bool(surname):
        return "First name and surname are required"

    try:
        person_id = ObjectId(person_id)
    except Exception as e:
        return f"Invalid person ID: {e}"

    # NAME PAYLOAD

    update_name_payload = {'$set': {'first_name': first_name, 'surname': surname}}

    if committee_email:
        update_name_payload['$set']['committee_email'] = (
            committee_email if '@' in committee_email else f'{committee_email}@villageplayers.ch'
        )
    else:
        update_name_payload['$unset'] = {'committee_email': ""}

    if gender:
        update_name_payload['$set']['gender'] = gender
    else:
        update_name_payload['$unset']['gender'] = ""

    # PERSON PAYLOAD

    update_person_payload = {'$set': {}, '$unset': {}}

    if address:
        update_person_payload['$set']['address'] = address
    else:
        update_person_payload['$unset']['address'] = ""

    if postcode:
        update_person_payload['$set']['postcode'] = postcode
    else:
        update_person_payload['$unset']['postcode'] = ""

    if address_private:
        update_person_payload['$set']['address_private'] = (address_private == ['private'])
    else:
        update_person_payload['$unset']['address_private'] = ""

    if home_phone:
        update_person_payload['$set']['home_phone'] = home_phone
    else:
        update_person_payload['$unset']['home_phone'] = ""

    if home_phone_private:
        update_person_payload['$set']['home_phone_private'] = (home_phone_private == ['private'])
    else:
        update_person_payload['$unset']['home_phone_private'] = ""

    if mobile:
        update_person_payload['$set']['mobile'] = mobile
    else:
        update_person_payload['$unset']['mobile'] = ""

    if mobile_private:
        update_person_payload['$set']['mobile_private'] = (mobile_private == ['private'])
    else:
        update_person_payload['$unset']['mobile_private'] = ""

    if email:
        update_person_payload['$set']['email'] = email
    else:
        update_person_payload['$unset']['email'] = ""

    if email_private:
        update_person_payload['$set']['email_private'] = (email_private == ['private'])
    else:
        update_person_payload['$unset']['email_private'] = ""

    if gdpr:
        update_person_payload['$set']['gdpr'] = convert_date(gdpr)
    else:
        update_person_payload['$unset']['gdpr'] = ""
    
    db = get_database(session["db_session_id"])

    name_result = db.names.update_one({'_id': person_id}, update_name_payload)
    person_result = db.people.update_one({'name': person_id}, update_person_payload)
    if name_result.modified_count == 0 or person_result.modified_count == 0:
        return "Person not found or no data changes"

    return "Person updated successfully"


def delete_person(person_id):
    if not has_request_context():
        return ""

    if not person_id:
        return "Person ID is required."

    try:
        person_id = ObjectId(person_id)
    except Exception as e:
        return f"Invalid person ID: {e}"
    
    db = get_database(session["db_session_id"])

    if find_collection_link(person_id, db.members, 'person'):
        return "Person cannot be deleted - link to Members"
    if find_collection_link(person_id, db.transactions, 'Recipient'):
        return "Person cannot be deleted - link to Transactions"
    if find_collection_link(person_id, db.castcrew, 'person'):
        return "Person cannot be deleted - link to Cast & Crew"
    if find_collection_link(person_id, db.committee, 'holder'):
        return "Person cannot be deleted - link to Committee"

    name_result = db.names.delete_one({'_id': person_id})
    person_result = db.people.delete_one({'name': person_id})
    if name_result.deleted_count == 0 and person_result.deleted_count == 0:
        return "Person not found"

    return "Person deleted successfully"
