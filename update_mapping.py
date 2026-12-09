grey_out = {
    "backgroundColor": "#e9ecef",
    "color": "#6c757d",
    # "border": "1px solid #ced4da",
}

update_mapping = {
    'productions': {
        'value': {
            'title': 'title', 'venue': 'venue', 'author': 'author',
            'festival': 'festival', 'poster-url': 'poster_url'
        },
        'date': {'open': 'open_date', 'close': 'close_date'},
    },
    'castcrew': {
        'value': {'role-name': 'role_name', 'list-rank': 'list_rank'},
        'date': {},
    },
    'festivals': {
        'value': {'title': 'title', 'venue': 'venue', 'poster-url': 'poster_url'},
        'date': {'open': 'open_date', 'close': 'close_date'},
    },
    'people': {
        'value': {
            'first-name': 'first_name', 'surname': 'surname', 'address': 'address',
            'postcode': 'postcode', 'address-private': 'address_private',
            'home-phone': 'home_phone', 'home-phone-private': 'home_phone_private',
            'mobile': 'mobile', 'mobile-private': 'mobile_private', 'email': 'email',
            'email-private': 'email_private', 'gender': 'gender',
            'committee-email': 'committee_email'
        },
        'date': {'gdpr': 'gdpr'},
    },
    'committee': {
        'value': {'position-title': 'position', 'list-rank': 'list_rank'},
        'date': {},
    },
    'balance': {
        'value': {'amount': 'balance'},
        'date': {},
    },
    'newsletters': {
        'value': {
            'url': 'url', 'name': 'name'
        },
        'date': {
            'sent': 'sent'
        }
    },
    'transactions': {
        'value': {
            'type': 'Type', 'amount': 'Amount', 'description': 'Description',
            'production': 'Production', 'prod-category': 'Category', 'recipient': 'Recipient',
            'recipient-text': 'Recipient'
        },
        'date': {
            'date': 'Date'
        }
    }
}
