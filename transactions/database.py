import pandas as pd
import re

from bson.objectid import ObjectId
from dash import no_update
from flask import has_request_context, session

from database import (
    convert_date, extract_name, get_database, get_new_ref, handle_decimal
)


def get_recipients():
    db = get_database(session["db_session_id"])
    transactions = pd.DataFrame(db.transactions.find({'Recipient': {'$ne' : None}}))
    people = pd.DataFrame(db.people.find()).set_index('_id')
    transactions = transactions.join(people, 'Recipient')
    transactions['label'] = transactions.apply(
        lambda row: (
            f"{row['first_name']} {row['surname']}"
            if pd.notnull(row['first_name']) and pd.notnull(row['surname'])
            else (
                row['Recipient']
                if type(row['Recipient']) == str
                else None
            )
        ), axis=1
    )
    transactions['value'] = transactions.apply(
        lambda row: (
            str(row['Recipient'])
            if (
                (pd.notnull(row['first_name']) and pd.notnull(row['surname']))
                or type(row['Recipient']) == str
            )
            else None
        ), axis=1
    )
    transactions = transactions[['label', 'value']].dropna().drop_duplicates().sort_values('label')
    return transactions.to_dict('records')


def get_nonperson_payees():
    db = get_database(session["db_session_id"])
    transactions = pd.DataFrame(db.transactions.find({'Recipient': {'$ne' : None}}))
    recipients = transactions.Recipient.drop_duplicates()
    recipients = recipients[recipients.apply(lambda r: type(r) == str)]
    recipients.sort_values(inplace=True)
    return [''] + recipients.to_list()


def prefill_description(payee):
    if not bool(payee):
        return no_update
    person_id = payee.split('|')[0]
    payee = payee if re.fullmatch(r"[0-9a-f]{24}", person_id) is None else ObjectId(person_id)
    db = get_database(session["db_session_id"])
    transactions = pd.DataFrame(db.transactions.find({'Recipient': payee}))
    if transactions.empty:
        return no_update
    descriptions = transactions.Description.drop_duplicates()
    if descriptions.shape[0] == 1:
        return descriptions.iloc[0]
    return no_update


def get_reference_numbers():
    db = get_database(session["db_session_id"])
    ref_numbers = pd.DataFrame(db.transactions.find())[['_id', 'Reference']]
    ref_numbers.sort_values('Reference', ascending=False, inplace=True)
    ref_numbers = ref_numbers.apply(
        lambda row: {'label': row.Reference, 'value': str(row._id)}, axis=1
    )
    return ref_numbers.to_list()


def get_transactions(t_type, start_date, end_date, recipient, production):
    transaction_filter = {}
    
    if t_type:
        transaction_filter['Type'] = {'$in': t_type}
    if start_date:
        transaction_filter['Date'] = {'$gte': convert_date(start_date)}
    if end_date:
        transaction_filter['Date'] = transaction_filter.get('Date', {})
        transaction_filter['Date']['$lte'] = convert_date(end_date)
    if recipient:
        recipients = [
            ObjectId(r) if re.fullmatch(r"[0-9a-f]{24}", r) is not None else r
            for r in recipient
        ]
        transaction_filter['Recipient'] = {'$in': recipients}
    if production:
        productions = [ObjectId(p) for p in production]
        transaction_filter['Production'] = {'$in': productions}

    db = get_database(session["db_session_id"])
    transactions = pd.DataFrame(db.transactions.find(transaction_filter))
    if transactions.empty:
        return pd.DataFrame().to_dict('records')

    transactions.Amount = transactions.Amount.astype(str)
    transactions.Date = transactions.Date.apply(lambda d: d.strftime("%d %B %Y"))
    for col in ['Recipient', 'Production', 'Category']:
        if col not in transactions.columns:
            transactions[col] = None

    people = pd.DataFrame(db.people.find()).set_index('_id')
    productions = pd.DataFrame(db.productions.find()).set_index('_id')
    festivals = pd.DataFrame(db.festivals.find()).set_index('_id')
    transactions = transactions.join(people, 'Recipient')
    transactions = transactions.join(productions, 'Recipient')
    transactions = transactions.join(festivals, 'Recipient', rsuffix='_festival')
    transactions['Recipient'] = transactions.apply(
        lambda row: (
            f"{row['first_name']} {row['surname']}"
            if pd.notnull(row['first_name']) and pd.notnull(row['surname'])
            else (
                row['title']
                if pd.notnull(row['title'])
                else (
                    row['title_festival']
                    if pd.notnull(row['title_festival'])
                    else row['Recipient']
                )
            )
        ), axis=1
    )

    transactions = transactions[
        [
            'Type', 'Reference', 'Date', 'Amount', 'Description',
            'Recipient', 'Production', 'Category',
        ]
    ]
    transactions = transactions.join(productions, 'Production')
    transactions = transactions.join(festivals, 'Production', rsuffix='_festival')
    transactions['Production'] = transactions.apply(
        lambda row: (
            row['title']
            if pd.notnull(row['title'])
            else (
                row['title_festival']
                if pd.notnull(row['title_festival'])
                else row['Production']
            )
        ), axis=1
    )

    transactions = transactions[
        [
            'Type', 'Reference', 'Date', 'Amount', 'Description',
            'Recipient', 'Production', 'Category',
        ]
    ]
    transactions.sort_values('Reference', ascending=False, inplace=True)
    if any([bool(t) for t in [t_type, start_date, end_date, recipient, production]]):
        transactions = pd.concat(
            [
                transactions,
                pd.DataFrame(
                    [['Total:', str(transactions.Amount.astype(float).sum().round(2))]],
                    columns=['Date', 'Amount']
                )
            ],
            ignore_index=True
        )
    return transactions.to_dict('records')


def insert_member(date, amount, mbr_type, season, mbr_renew,
            mbr_new_1, mbr_new_2, mbr_new_3, mbr_existing):
    db = get_database(session["db_session_id"])
    transaction_payload = {
        'Reference': get_new_ref(convert_date(date)),
        'Date': convert_date(date),
        'Amount': handle_decimal(amount),
        'Type': 'Membership Subscription',
    }
    message = f"New transaction: {transaction_payload['Reference']}"
    person_ids = []
    full_names = []
    if bool(mbr_existing):
        member = db.members.find_one({'_id': ObjectId(mbr_existing)})
        if not bool(member):
            return "Selected member not found"

        person = db.people.find_one({'_id': member['person']})
        if not bool(person):
            return "Person connected to selected member not found"
        
        transaction_payload['Description'] = (
            f"{person['first_name']} {person['surname']} (extra payment)"
        )
        transaction_payload['Member'] = member['_id']
        new_transaction = db.transactions.insert_one(transaction_payload)
        if bool(new_transaction):
            return message
        else:
            return "Insert new transaction failed"
    elif not bool(mbr_type) or not bool(season):
        return "Provide membership type and season"
    elif bool(mbr_new_1):
        name_1 = extract_name(mbr_new_1)
        name_2 = extract_name(mbr_new_2) if bool(mbr_new_2) else None
        name_3 = extract_name(mbr_new_3) if bool(mbr_new_3) else None

        for name in [name_1, name_2, name_3]:
            if not bool(name):
                continue

            person_payload = {
                'first_name': name['first_name'],
                'surname': name['surname']
            }
            person = db.people.find_one(person_payload)
            if bool(person):
                person_ids.append(person['_id'])
            else:
                person_payload['email_private'] = True
                new_person = db.people.insert_one(person_payload)
                if bool(new_person):
                    person_ids.append(new_person.inserted_id)
                    message += f"; New person inserted: {name['full_name']}"
                else:
                    return f"New person {name['full_name']} could not be found or created"

            full_names.append(name['full_name'])

    if bool(mbr_renew):
        for person in mbr_renew:
            person_id, full_name = person.split('|')[:2]
            person_ids.append(ObjectId(person_id))
            full_names.append(full_name)

    if not bool(person_ids) or not bool(full_names):
        return "Please provide new member names"
    
    transaction_payload['Description'] = ' & '.join(full_names)

    new_transaction = db.transactions.insert_one(transaction_payload)
    if not bool(new_transaction):
        return "Insert new transaction failed"

    for person_id in person_ids:
        member_payload = {
            'person': person_id,
            'season': season,
            'type': mbr_type,
        }
        member = db.members.find_one(member_payload)
        if bool(member):
            message += "; Member already exists - not added"
        else:
            member_payload['payment'] = new_transaction.inserted_id
            member_payload['carry_over'] = False
            new_member = db.members.insert_one(member_payload)
            if bool(new_member):
                message += f"; New member {new_member.inserted_id}"
            else:
                message += f"; Failed to add new member"

    return message


def insert_misc_transaction(
    t_type, date, amount, description=None, recipient=None, recipient_text=None,
    production_id=None, prod_cat=None,
):
    db = get_database(session["db_session_id"])
    payload = {
        'Reference': get_new_ref(convert_date(date)),
        'Date': convert_date(date),
        'Amount': handle_decimal(amount),
        'Type': t_type,
    }
    if recipient_text:
        payload['Recipient'] = recipient_text
    elif recipient:
        person_id = recipient.split('|')[0]
        recipient = (
            recipient if re.fullmatch(r"[0-9a-f]{24}", person_id) is None else ObjectId(person_id)
        )
        payload['Recipient'] = recipient
    if description:
        payload['Description'] = description
    if production_id:
        payload['Production'] = ObjectId(production_id)
        payload['Category'] = prod_cat if bool(prod_cat) else "Other"

    db.transactions.insert_one(payload)

    return f"New transaction: {payload['Reference']}"


def insert_storage(date, amount, recipient_text):
    if not date or not amount or not recipient_text:
        return "Date, Amount, and Recipient required"

    db = get_database(session["db_session_id"])

    transaction_payload = {
        'Reference': get_new_ref(convert_date(date)),
        'Date': convert_date(date),
        'Amount': handle_decimal(amount),
        'Type': 'Storage',
        'Recipient': recipient_text,
    }

    db.transactions.insert_one(transaction_payload)

    return f"New transaction: {transaction_payload['Reference']}"


def insert_bank_charge(date, amount, description=None):
    if not date or not amount:
        return "Date and Amount required"

    db = get_database(session["db_session_id"])

    transaction_payload = {
        'Reference': get_new_ref(convert_date(date)),
        'Date': convert_date(date),
        'Amount': handle_decimal(amount),
        'Type': 'Bank Charges',
    }
    if bool(description):
        transaction_payload['Description'] = description

    db.transactions.insert_one(transaction_payload)

    return f"New transaction: {transaction_payload['Reference']}"


def insert_transaction(t_type, date, amount, description, recipient, recipient_text,
                        mbr_type, season, mbr_renew, mbr_new_1, mbr_new_2, mbr_new_3,
                        mbr_existing, production_id):
    if not t_type or not date or not amount:
        return "Type, Date, and Amount are required."

    if t_type == 'Membership Subscription':
        if amount < 0:
            return insert_misc_transaction(
                t_type, date, amount, description=description,
                recipient=recipient, recipient_text=recipient_text
            )
        return insert_member(
            date, amount, mbr_type, season, mbr_renew,
            mbr_new_1, mbr_new_2, mbr_new_3, mbr_existing
        )
    elif t_type in {'Production', "Entr'Acts", 'Materials', 'Subscriptions', 'Other'}:
        return insert_misc_transaction(
            t_type, date, amount, description, recipient, recipient_text, production_id
        )
    elif t_type == 'Storage':
        return insert_storage(date, amount, recipient_text)
    elif t_type == 'Bank Charges':
        return insert_bank_charge(date, amount, description=description)

    return "Transaction Type not recognised"


def update_transaction(
        transaction_id, t_type, date, amount, description, recipient, recipient_text,
        production_id, prod_category
):
    if not has_request_context():
        return ""

    if not bool(transaction_id):
        return "Transaction ID is required"

    if not bool(t_type) or not bool(date) or not bool(amount):
        return "Type, date, and amount are required"

    try:
        transaction_id = ObjectId(transaction_id)
    except Exception as e:
        return f"Invalid transaction ID: {e}"

    update_payload = {
        '$set': {'Date': convert_date(date), 'Amount': handle_decimal(amount), 'Type': t_type,},
        '$unset': {}
    }
    
    db = get_database(session["db_session_id"])

    if description:
        update_payload['$set']['Description'] = description
    else:
        update_payload['$unset']['Description'] = ""

    if production_id:
        update_payload['$set']['Production'] = ObjectId(production_id)
    else:
        update_payload['$unset']['Production'] = ""

    if prod_category:
        update_payload['$set']['Category'] = prod_category
    else:
        update_payload['$unset']['Category'] = ""

    result = db.transactions.update_one({'_id': transaction_id}, update_payload)
    if result.modified_count == 0:
        return "Transaction not found or no data changes"

    return "Transaction updated successfully"
