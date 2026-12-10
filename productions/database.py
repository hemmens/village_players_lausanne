import pandas as pd
import re

from bson.objectid import ObjectId
from flask import has_request_context, session

from database import convert_date, find_collection_link, get_database
from variables import GD_ID_REGEX, ROLE_TYPES, VPS_LOGO_GD_ID


def get_poster_image(production_id):
    url_template = f'https://drive.google.com/thumbnail?id={VPS_LOGO_GD_ID}'

    if not production_id:
        return url_template

    if "db_session_id" not in session.keys():
        return url_template

    db = get_database(session["db_session_id"])

    festival = db.festivals.find_one({'_id': ObjectId(production_id)})
    if festival:
        if 'poster_url' in festival:
            poster_url = festival['poster_url']
        else:
            return url_template
    else:
        production = db.productions.find_one({'_id': ObjectId(production_id)})
        if production and 'poster_url' in production:
            poster_url = production['poster_url']
        elif production and 'festival' in production:
            festival = db.festivals.find_one({'_id': production['festival']})
            if festival and 'poster_url' in festival:
                poster_url = festival['poster_url']
            else:
                return url_template
        else:
            return url_template

    if not poster_url:
        return url_template

    poster_id = re.findall(GD_ID_REGEX, poster_url)
    if not poster_id:
        return url_template

    return url_template.replace(VPS_LOGO_GD_ID, poster_id[0])


def get_production_details(production_id):
    if not production_id:
        return pd.DataFrame().to_dict('records')

    if "db_session_id" not in session.keys():
        return pd.DataFrame().to_dict('records')

    try:
        production_id = ObjectId(production_id)
    except Exception as e:
        return f"Invalid production ID: {e}"

    db = get_database(session["db_session_id"])

    production = db.productions.find_one({'_id': production_id})
    is_production = bool(production)
    if not is_production:
        production = db.festivals.find_one({'_id': production_id})

    if not bool(production):
        return pd.DataFrame().to_dict('records')
    
    if production.get('festival'):
        festival = db.festivals.find_one({'_id': production['festival']})
    else:
        festival = None

    row_data = [{'detail': 'Title', 'info': production['title']}]

    if is_production:
        row_data.append({'detail': 'Author', 'info': production.get('author', '')})

    castcrew = pd.DataFrame(db.castcrew.find({'production': production_id}))

    if bool(festival):
        row_data.append({'detail': 'Opening Date', 'info': festival['open_date'].date().strftime('%d %B %Y')})
        row_data.append({'detail': 'Closing Date', 'info': festival['close_date'].date().strftime('%d %B %Y')})
        row_data.append({'detail': 'Venue', 'info': festival.get('venue', '')})
        row_data.append({'detail': 'Festival', 'info': festival['title']})
        festival_castcrew = pd.DataFrame(db.castcrew.find({'production': festival['_id']}))
        castcrew = pd.concat([castcrew, festival_castcrew])
    else:
        row_data.append({'detail': 'Opening Date', 'info': production['open_date'].date().strftime('%d %B %Y')})
        row_data.append({'detail': 'Closing Date', 'info': production['close_date'].date().strftime('%d %B %Y')})
        row_data.append({'detail': 'Venue', 'info': production.get('venue', '')})
        if not is_production:
            productions = db.productions.find({'festival': production_id})
            for prod in productions:
                row_data.append({'detail': 'Play', 'info': f"{prod['title']} by {prod['author']}"})

    if castcrew.shape[0]:
        castcrew.role = castcrew.role.astype('category')
        castcrew.role = castcrew.role.cat.set_categories(ROLE_TYPES)
        if 'list_rank' not in castcrew.columns:
            castcrew['list_rank'] = pd.NA
        castcrew.sort_values(['role', 'list_rank'], inplace=True)
        for _, participant in castcrew.iterrows():
            role = (
                participant.role
                if 'role_name' not in castcrew.columns or pd.isna(participant.role_name)
                else participant.role_name
            )
            person = db.names.find_one({'_id': participant['person']})
            if person is not None:
                row_data.append(
                    {
                        'detail': role,
                        'info': f"{person['first_name']} {person['surname']}",
                    }
                )

    return pd.DataFrame(row_data).to_dict('records')


def get_production_costs(production_id):
    if not production_id:
        return pd.DataFrame().to_dict('records')

    if "db_session_id" not in session.keys():
        return pd.DataFrame().to_dict('records')

    db = get_database(session["db_session_id"])

    transactions = {'main': db.transactions.find({'Production': ObjectId(production_id)})}

    if db.festivals.find_one({'_id': ObjectId(production_id)}):
        productions = db.productions.find({'festival': ObjectId(production_id)})
        for production in productions:
            transactions[production['title']] = db.transactions.find({'Production': ObjectId(production['_id'])})

    output = []
    total_amount = 0
    for title, costs in transactions.items():
        for cost in costs:
            if not cost.get('Recipient'):
                recipient = None
            elif type(cost['Recipient']) == str:
                recipient = cost['Recipient']
            else:
                recipient = db.names.find_one({'_id': cost['Recipient']})
                if not recipient:
                    recipient = db.productions.find_one({'_id': cost['Recipient']})
                    if not recipient:
                        recipient = db.festivals.find_one({'_id': cost['Recipient']})
                    recipient = recipient['title'] if recipient else None
                else:
                    recipient = f"{recipient['first_name']} {recipient['surname']}"

            total_amount += float(str(cost['Amount']))
            output.append(
                {
                    'reference': cost['Reference'],
                    'date': cost['Date'].date().strftime('%d %B %Y'),
                    'amount': str(cost['Amount']),
                    'recipient': recipient,
                    'description': cost['Description'] if title == 'main' else f"{cost['Description']} ({title})",
                }
            )
            
    if len(output) == 0:
        return pd.DataFrame().to_dict('records')

    output.append({'date': 'Total', 'amount': round(total_amount, 2)})

    return pd.DataFrame(output).sort_values('reference').to_dict('records')


def insert_production(p_type, name, venue, author, open, close, festival_id, poster_url):
    if not has_request_context():
        return ""

    if p_type == 'Production' and (not name or not (festival_id or (open and close))):
        return "Title and either performance dates or festival are required"

    if p_type == 'Festival' and (not name or not open or not close):
        return "Title and performance dates are required"

    production_payload = {'title': name}
    if festival_id:
        if p_type == 'Festival':
            return "A festival cannot be part of another festival"

        try:
            festival_id = ObjectId(festival_id)
        except Exception as e:
            return f"Invalid festival ID: {e}"

        production_payload['festival'] = festival_id
        production_filter = production_payload.copy()
    else:
        production_payload['open_date'] = convert_date(open)
        production_payload['close_date'] = convert_date(close)
        production_filter = {
            'title': production_payload['title'],
            'open_date': {'$lte': production_payload['close_date']},
            'close_date': {'$gte': production_payload['open_date']},
        }

    db = get_database(session["db_session_id"])

    collection = db.festivals if p_type == 'Festival' else db.productions

    if collection.find_one(production_filter):
        return "Production or Festival already exists"

    if venue:
        if festival_id:
            return "Venue can only be set by the festival"
        production_payload['venue'] = venue
    if author:
        if p_type == 'Festival':
            return "Only a production can have an author"
        production_payload['author'] = author
    if poster_url:
        if festival_id:
            return "Poster can only be set by the festival"
        production_payload['poster_url'] = poster_url

    new_production = collection.insert_one(production_payload)

    return f"New production: {str(new_production.inserted_id)}"


def update_production(
        production_id, title, venue, author, open_date, close_date, festival_id, poster_url
):
    if not has_request_context():
        return ""

    if not bool(production_id):
        return "Production ID is required"

    if not bool(title):
        return "Title is required"

    try:
        production_id = ObjectId(production_id)
    except Exception as e:
        return f"Invalid production ID: {e}"

    if festival_id:
        try:
            festival_id = ObjectId(festival_id)
        except Exception as e:
            return f"Invalid festival ID: {e}"

    update_payload = {
        '$set': {'title': title},
        '$unset': {}
    }

    if venue:
        update_payload['$set']['venue'] = venue
    else:
        update_payload['$unset']['venue'] = ""

    if author:
        update_payload['$set']['author'] = author
    else:
        update_payload['$unset']['author'] = ""

    if open_date:
        update_payload['$set']['open_date'] = convert_date(open_date)
    else:
        update_payload['$unset']['open_date'] = ""

    if close_date:
        update_payload['$set']['close_date'] = convert_date(close_date)
    else:
        update_payload['$unset']['close_date'] = ""

    if festival_id:
        update_payload['$set']['festival'] = festival_id
    else:
        update_payload['$unset']['festival'] = ""

    if poster_url:
        update_payload['$set']['poster_url'] = poster_url
    else:
        update_payload['$unset']['poster_url'] = ""

    db = get_database(session["db_session_id"])

    result = db.productions.update_one({'_id': production_id}, update_payload)
    if result.modified_count == 0:
        result = db.festivals.update_one({'_id': production_id}, update_payload)
    if result.modified_count == 0:
        return "Production/Festival not found or no data changes"

    return "Production/Festival updated successfully"


def delete_production(production_id):
    if not has_request_context():
        return ""

    if not production_id:
        return "Production ID is required"

    try:
        production_id = ObjectId(production_id)
    except Exception as e:
        return f"Invalid production ID: {e}"

    db = get_database(session["db_session_id"])

    if find_collection_link(production_id, db.transactions, 'Production'):
        return "Production cannot be deleted - link to Transactions"
    if find_collection_link(production_id, db.castcrew, 'production'):
        return "Production cannot be deleted - link to Cast & Crew"
    if find_collection_link(production_id, db.productions, 'festival'):
        return "Festival cannot be deleted - link to Productions"

    result = db.productions.delete_one({'_id': production_id})
    if result.deleted_count == 0:
        result = db.festivals.delete_one({'_id': production_id})
    if result.deleted_count == 0:
        return "Production/Festival not found"

    return "Production/Festival deleted successfully"
