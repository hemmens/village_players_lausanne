from dash import html, dcc
import dash_ag_grid as dag

from variables import MEMBER_LIST_COLUMNS, MEMBER_TYPES, SEASONS

mcols = list(MEMBER_LIST_COLUMNS.keys())

members_search_layout = [
    html.Label("First Name (required): "),
    dcc.Input(id='s-member-first-name', type='text'),
    html.Label("Surname (required): "),
    dcc.Input(id='s-member-surname', type='text'),
    html.Label("Season: "),
    dcc.Dropdown(id='s-member-season', options=SEASONS, value=SEASONS[0]),
    html.Div(id='s-member-message'),
    html.Button("Search", id='s-member-search'),
    html.A(html.Button("Home", id='s-member-home'), href='/'),
    html.Div(
        """
        Membership Subscriptions:
        Memberships renew on the 1st June every year.
        Members continue to be treated as de facto members after this date until the 1st September.
        Full membership dues paid from the 1st June and before the 1st March of the following year are valid for the season in which they are paid, only.
        Full membership dues paid from the 1st March and before the 1st June are valid for the current season AS WELL AS the following season.
        In 2021, short-term memberships were introduced to help include new, interested members, who wanted to participate but may struggle to afford the full dues.
        Short-term memberships are available for three 3-month periods:
        - September-November
        - December-February
        - March-May
        Short-term members are considered members for their selected window but they do not have voting rights at the AGM in June.

        Full dues are as follows (age refers to age on the 31st May before memberships reset):
        Ages 26-64: 95 CHF
        Ages 65-and-over: 85 CHF
        Ages 25-and-under: 50 CHF
        2nd member in a household of an existing member: 50 CHF
        2nd member must be the cheaper option of the people considered part of the household

        Short-term dues are as follows:
        Ages 26-and-over: 35 CHF
        Ages 25-and-under: 20 CHF
        """,
        hidden=True
    )
]

members_lookup_layout = [
    dcc.Store(id='f-member-loaded', data=True),
    dcc.Store(id='f-member-role', storage_type='session'),
    html.H1('Village Players Database Interface'),
    html.H2('Members'),
    html.Div(
        "Committee access only", id='f-member-no-access', hidden=False
    ),
    html.Div(
        [
            dcc.Download(id='f-member-download'),
            html.Label("Select Seasons: "),
            dcc.Dropdown(id='f-member-seasons', multi=True, options=SEASONS, value=[SEASONS[0]]),
            html.Label("Select Membership Types: "),
            dcc.Dropdown(id='f-member-types', multi=True, options=MEMBER_TYPES, value=MEMBER_TYPES),
            html.Label("Select Columns: "),
            dcc.Dropdown(
                id='f-member-columns', multi=True, options=mcols,
                value=['Membership Type', 'First Name', 'Surname', 'Email']
            ),
            html.Label("Select People: "),
            dcc.Dropdown(id='f-member-persons', multi=True, options=[], value=[]),
            dag.AgGrid(id='f-member-list'),
            html.Button("Export to Excel", id='f-member-button'),
        ],
        id='f-member-access',
        hidden=True
    ),
    html.Div(
        [
            html.A(
                html.Button("Insert", id='f-member-insert'), href='/members/insert'
            ),
        ],
        id='f-member-treasurer-access',
        hidden=True
    ),
    html.A(
        html.Button("Home", id='f-member-home'), href='/'
    ),
]

members_insert_layout = [
    dcc.Store(id='a-member-loaded', data=True),
    dcc.Store(id='a-member-role', storage_type='session'),
    html.H1('Village Players Database Interface'),
    html.H2('Members - Insert'),
    html.Div(
        "Treasurer access only", id='a-member-no-access', hidden=False
    ),
    html.Div(
        [
            html.Label("Select Type: "),
            dcc.Dropdown(id='a-member-type', options=['Carry Over', 'Honorary']),
            html.Label("Select Season: "),
            dcc.Dropdown(id='a-member-season', options=SEASONS, value=SEASONS[0]),
            html.Label("Select Person: "),
            dcc.Dropdown(id='a-member-person', options=[]),
            html.Div(id='a-member-message'),
            html.Button("Insert New Member", id='a-member-insert'),
            html.A(
                html.Button("Lookup", id='f-member-lookup'), href='/members/lookup'
            ),
        ],
        id='a-member-access',
        hidden=True
    ),
    html.A(
        html.Button("Home", id='a-member-home'), href='/'
    ),
]
