import pandas as pd
from datetime import date, datetime, timedelta

from dash import Input, Output, State, ctx, dcc, no_update

from current_role import current_role
from database import (
    get_members, get_names, get_names_for_person_update, get_productions, update_form_fill_in_value
)
from transactions.database import (
    get_nonperson_payees, get_recipients, get_reference_numbers, get_transactions,
    insert_transaction, prefill_description, update_transaction
)
from update_mapping import grey_out, update_mapping
from variables import BANK_COST, MEMBER_COST, STORAGE_COST, STORAGE_OWNER


def register_transactions_lookup_callbacks(app, server):
    @app.callback(
        Output('f-transactions-role', 'data'),
        Input('f-transactions-loaded', 'data'),
    )
    def update_role(loaded):
        return current_role(server)
    
    @app.callback(
        Output('f-transactions-access', 'hidden'),
        Input('f-transactions-role', 'data'),
    )
    def update_access_hidden(role):
        return role not in {"Committee", "Treasurer"}
    
    @app.callback(
        Output('f-transactions-treasurer-access', 'hidden'),
        Input('f-transactions-role', 'data'),
    )
    def update_treasurer_access_hidden(role):
        return role != "Treasurer"
    
    @app.callback(
        Output('f-transactions-no-access', 'hidden'),
        Input('f-transactions-role', 'data'),
    )
    def update_no_access_hidden(role):
        return role in {"Committee", "Treasurer"}

    @app.callback(
        Output('f-transactions-recipient', 'options'),
        Input('f-transactions-loaded', 'data'),
    )
    def update_recipients(loaded):
        return get_recipients()

    @app.callback(
        Output('f-transactions-production', 'options'),
        Input('f-transactions-loaded', 'data'),
    )
    def update_productions(loaded):
        return get_productions()

    @app.callback(
        Output('f-transactions-start-date', 'date'),
        Input('f-transactions-loaded', 'data'),
    )
    def update_start_date(loaded):
        start_date = date.today()
        if start_date.month < 7:
            start_date -= timedelta(days=300)
        return start_date.replace(day=1, month=6)

    @app.callback(
        Output('f-transactions-list', 'rowData'),
        Input('f-transactions-type', 'value'),
        Input('f-transactions-start-date', 'date'),
        Input('f-transactions-end-date', 'date'),
        Input('f-transactions-recipient', 'value'),
        Input('f-transactions-production', 'value'),
        State('f-transactions-role', 'data')
    )
    def update_row_data_transactions(t_type, start_date, end_date, recipient, production, role):
        if role in {'Committee', 'Treasurer'}:
            return get_transactions(t_type, start_date, end_date, recipient, production)

        return []

    @app.callback(
        Output('f-transactions-download', 'data'),
        Input('f-transactions-button', 'n_clicks'),
        State('f-transactions-list', 'rowData'),
        State('f-transactions-list', 'columnDefs'),
        prevent_initial_call=True
    )
    def export_transactions_data(n, transactions_list, columns):
        cols = [x['field'] for x in columns]
        df = pd.DataFrame(transactions_list)[cols]
        df.set_index('Reference', inplace=True)
        today = datetime.now().strftime('%Y%m%d')
        writer = pd.ExcelWriter(f'vp_transactions_{today}.xlsx')
        df.to_excel(writer)
        writer.close()
        return dcc.send_file(f'vp_transactions_{today}.xlsx')


def register_transactions_insert_callbacks(app, server):
    @app.callback(
        Output('a-transactions-role', 'data'),
        Input('a-transactions-loaded', 'data'),
    )
    def update_role(loaded):
        return current_role(server)
    
    @app.callback(
        Output('a-transactions-access', 'hidden'),
        Input('a-transactions-role', 'data'),
    )
    def update_access_hidden(role):
        return role != "Treasurer"
    
    @app.callback(
        Output('a-transactions-no-access', 'hidden'),
        Input('a-transactions-role', 'data'),
    )
    def update_no_access_hidden(role):
        return role == "Treasurer"

    @app.callback(
        Output('a-transactions-recipient', 'options'),
        Input('a-transactions-recipient-type', 'value'),
    )
    def update_recipient(r_type):
        if r_type == 'From Database':
            return get_names(add_empty=True) + get_productions()
        if r_type == 'Previous Payee':
            return get_nonperson_payees()
        return []

    @app.callback(
        Output('a-transactions-renew', 'options'),
        Input('a-transactions-loaded', 'data'),
    )
    def update_renewing_member(loaded):
        return get_names()

    @app.callback(
        Output('a-transactions-existing', 'options'),
        Input('a-transactions-loaded', 'data'),
    )
    def update_existing_member(loaded):
        return get_members(add_empty=True)

    @app.callback(
        Output('a-transactions-production', 'options'),
        Input('a-transactions-loaded', 'data'),
    )
    def update_productions(loaded):
        return get_productions(add_empty=True)

    @app.callback(
        Output('a-transactions-date', 'date'),
        Input('a-transactions-loaded', 'data'),
        Input('a-transactions-type', 'value'),
    )
    def set_date(loaded, t_type):
        today = date.today()
        if t_type == 'Storage':
            return today.replace(day=1)
        if t_type == 'Bank Charges':
            return (today + timedelta(5)).replace(day=1) - timedelta(1)
        return today

    @app.callback(
        Output('a-transactions-amount', 'value'),
        Input('a-transactions-loaded', 'data'),
        Input('a-transactions-type', 'value'),
    )
    def set_amount(loaded, t_type):
        if t_type == 'Storage':
            return STORAGE_COST
        if t_type == 'Bank Charges':
            return BANK_COST
        if t_type == 'Membership Subscription':
            return MEMBER_COST
        return None

    @app.callback(
        Output('a-transactions-description', 'value'),
        Input('a-transactions-recipient', 'value'),
    )
    def set_description(recipient):
        return prefill_description(recipient)

    @app.callback(
        Output('a-transactions-recipient-type', 'disabled'),
        Input('a-transactions-loaded', 'data'),
        Input('a-transactions-type', 'value'),
        Input('a-transactions-amount', 'value'),
    )
    def disable_recipient_type(loaded, t_type, amount):
        return not bool(t_type) or (t_type == 'Membership Subscription' and amount is not None and amount > 0)

    @app.callback(
        Output('a-transactions-recipient-type', 'style'),
        Input('a-transactions-loaded', 'data'),
        Input('a-transactions-type', 'value'),
        Input('a-transactions-amount', 'value'),
    )
    def greyout_recipient_type(loaded, t_type, amount):
        return grey_out if (
            not bool(t_type) or (t_type == 'Membership Subscription' and amount is not None and amount > 0)
        ) else {}

    @app.callback(
        Output('a-transactions-recipient-type', 'value'),
        Input('a-transactions-loaded', 'data'),
        Input('a-transactions-type', 'value'),
        Input('a-transactions-amount', 'value'),
    )
    def empty_recipient_type(loaded, t_type, amount):
        if t_type == 'Storage':
            return 'New Payee'
        if (
            not bool(t_type)
            or (t_type == 'Membership Subscription' and amount is not None and amount > 0)
        ):
            return ''
        return no_update

    @app.callback(
        Output('a-transactions-recipient', 'disabled'),
        Input('a-transactions-recipient-type', 'value'),
    )
    def disable_recipient(r_type):
        return not bool(r_type) or (r_type == 'New Payee')

    @app.callback(
        Output('a-transactions-recipient', 'style'),
        Input('a-transactions-recipient-type', 'value'),
    )
    def greyout_recipient(r_type):
        return grey_out if (
            not bool(r_type) or (r_type == 'New Payee')
        ) else {}

    @app.callback(
        Output('a-transactions-recipient', 'value'),
        Input('a-transactions-recipient-type', 'value'),
    )
    def empty_recipient(r_type):
        return None if (
            not bool(r_type) or (r_type == 'New Payee')
        ) else no_update

    @app.callback(
        Output('a-transactions-recipient-text', 'disabled'),
        Input('a-transactions-recipient-type', 'value'),
    )
    def disable_recipient_text(r_type):
        return not bool(r_type) or (r_type != 'New Payee')

    @app.callback(
        Output('a-transactions-recipient-text', 'style'),
        Input('a-transactions-recipient-type', 'value'),
    )
    def greyout_recipient_text(r_type):
        return grey_out if (
            not bool(r_type) or (r_type != 'New Payee')
        ) else {}

    @app.callback(
        Output('a-transactions-recipient-text', 'value'),
        Input('a-transactions-recipient-type', 'value'),
        State('a-transactions-type', 'value'),
    )
    def empty_recipient_text(r_type, t_type):
        if t_type == 'Storage':
            return STORAGE_OWNER
        if not bool(r_type) or (r_type != 'New Payee'):
            return None
        return no_update

    for field in ['production', 'prod-category']:
        @app.callback(
            Output(f'a-transactions-{field}', 'disabled'),
            Input('a-transactions-loaded', 'data'),
            Input('a-transactions-type', 'value'),
        )
        def disable_production(loaded, t_type):
            return not bool(t_type) or (t_type != 'Production')

        @app.callback(
            Output(f'a-transactions-{field}', 'style'),
            Input('a-transactions-loaded', 'data'),
            Input('a-transactions-type', 'value'),
        )
        def greyout_production(loaded, t_type):
            return grey_out if (
                not bool(t_type) or (t_type != 'Production')
            ) else {}

        @app.callback(
            Output(f'a-transactions-{field}', 'value'),
            Input('a-transactions-loaded', 'data'),
            Input('a-transactions-type', 'value'),
        )
        def empty_production(loaded, t_type):
            return None if (
                not bool(t_type) or (t_type != 'Production')
            ) else no_update

    for field in ['member-type', 'season', 'renew', 'new-1']:
        @app.callback(
            Output(f'a-transactions-{field}', 'disabled'),
            Input('a-transactions-loaded', 'data'),
            Input('a-transactions-type', 'value'),
            Input('a-transactions-amount', 'value'),
            Input('a-transactions-existing', 'value'),
        )
        def disable_member_field(loaded, t_type, amount, existing):
            return (
                not bool(t_type)
                or bool(existing)
                or (t_type != 'Membership Subscription')
                or (amount is None)
                or (amount <= 0)
            )

        @app.callback(
            Output(f'a-transactions-{field}', 'style'),
            Input('a-transactions-loaded', 'data'),
            Input('a-transactions-type', 'value'),
            Input('a-transactions-amount', 'value'),
            Input('a-transactions-existing', 'value'),
        )
        def greyout_member_field(loaded, t_type, amount, existing):
            return grey_out if (
                not bool(t_type)
                or bool(existing)
                or (t_type != 'Membership Subscription')
                or (amount is None)
                or (amount <= 0)
            ) else {}

        @app.callback(
            Output(f'a-transactions-{field}', 'value'),
            Input('a-transactions-loaded', 'data'),
            Input('a-transactions-type', 'value'),
            Input('a-transactions-amount', 'value'),
            Input('a-transactions-existing', 'value'),
        )
        def empty_member_field(loaded, t_type, amount, existing):
            return None if (
                not bool(t_type)
                or bool(existing)
                or (t_type != 'Membership Subscription')
                or (amount is None)
                or (amount <= 0)
            ) else no_update

    @app.callback(
        Output('a-transactions-new-2', 'disabled'),
        Input('a-transactions-loaded', 'data'),
        Input('a-transactions-new-1', 'value'),
    )
    def disable_new_2(loaded, new):
        return not bool(new)

    @app.callback(
        Output('a-transactions-new-2', 'style'),
        Input('a-transactions-loaded', 'data'),
        Input('a-transactions-new-1', 'value'),
    )
    def greyout_new_2(loaded, new):
        return grey_out if (
            not bool(new)
        ) else {}

    @app.callback(
        Output('a-transactions-new-2', 'value'),
        Input('a-transactions-loaded', 'data'),
        Input('a-transactions-new-1', 'value'),
    )
    def empty_new_2(loaded, new):
        return None if (
            not bool(new)
        ) else no_update

    @app.callback(
        Output('a-transactions-new-3', 'disabled'),
        Input('a-transactions-loaded', 'data'),
        Input('a-transactions-new-2', 'value'),
    )
    def disable_new_3(loaded, new):
        return not bool(new)

    @app.callback(
        Output('a-transactions-new-3', 'style'),
        Input('a-transactions-loaded', 'data'),
        Input('a-transactions-new-2', 'value'),
    )
    def greyout_new_3(loaded, new):
        return grey_out if (
            not bool(new)
        ) else {}

    @app.callback(
        Output('a-transactions-new-3', 'value'),
        Input('a-transactions-loaded', 'data'),
        Input('a-transactions-new-2', 'value'),
    )
    def empty_new_3(loaded, new):
        return None if (
            not bool(new)
        ) else no_update

    @app.callback(
        Output('a-transactions-existing', 'disabled'),
        Input('a-transactions-loaded', 'data'),
        Input('a-transactions-type', 'value'),
        Input('a-transactions-member-type', 'value'),
        Input('a-transactions-season', 'value'),
        Input('a-transactions-renew', 'value'),
        Input('a-transactions-new-1', 'value'),
    )
    def disable_existing(loaded, t_type, m_type, season, renew, new):
        return (
            not bool(t_type) or (t_type != 'Membership Subscription')
            or bool(m_type) or bool(season) or bool(renew) or bool(new)
        )

    @app.callback(
        Output('a-transactions-existing', 'style'),
        Input('a-transactions-loaded', 'data'),
        Input('a-transactions-type', 'value'),
        Input('a-transactions-member-type', 'value'),
        Input('a-transactions-season', 'value'),
        Input('a-transactions-renew', 'value'),
        Input('a-transactions-new-1', 'value'),
    )
    def greyout_existing(loaded, t_type, m_type, season, renew, new):
        return grey_out if (
            not bool(t_type) or (t_type != 'Membership Subscription')
            or bool(m_type) or bool(season) or bool(renew) or bool(new)
        ) else {}

    @app.callback(
        Output('a-transactions-existing', 'value'),
        Input('a-transactions-loaded', 'data'),
        Input('a-transactions-type', 'value'),
        Input('a-transactions-member-type', 'value'),
        Input('a-transactions-season', 'value'),
        Input('a-transactions-renew', 'value'),
        Input('a-transactions-new-1', 'value'),
    )
    def empty_existing(loaded, t_type, m_type, season, renew, new):
        return None if (
            not bool(t_type) or (t_type != 'Membership Subscription')
            or bool(m_type) or bool(season) or bool(renew) or bool(new)
        ) else no_update

    @app.callback(
        Output('a-transactions-message', 'children'),
        Input('a-transactions-insert', 'n_clicks'),
        Input('a-transactions-type', 'value'),
        Input('a-transactions-date', 'date'),
        Input('a-transactions-amount', 'value'),
        Input('a-transactions-description', 'value'),
        Input('a-transactions-recipient', 'value'),
        Input('a-transactions-recipient-text', 'value'),
        Input('a-transactions-member-type', 'value'),
        Input('a-transactions-season', 'value'),
        Input('a-transactions-renew', 'value'),
        Input('a-transactions-new-1', 'value'),
        Input('a-transactions-new-2', 'value'),
        Input('a-transactions-new-3', 'value'),
        Input('a-transactions-existing', 'value'),
        Input('a-transactions-production', 'value'),
        Input('a-transactions-prod-category', 'value'),
        prevent_initial_call=True
    )
    def new_transaction(n_clicks, t_type, date, amount, description, recipient, recipient_text,
                            m_type, season, renew, new_1, new_2, new_3, existing, production_id,
                            prod_cat):
        if ctx.triggered_id == "a-transactions-insert":
            return insert_transaction(t_type, date, amount, description, recipient, recipient_text,
                            m_type, season, renew, new_1, new_2, new_3, existing, production_id,
                            prod_cat)
        return None


def register_transactions_update_callbacks(app, server):
    @app.callback(
        Output('u-transactions-role', 'data'),
        Input('u-transactions-loaded', 'data'),
    )
    def update_role(loaded):
        return current_role(server)
    
    @app.callback(
        Output('u-transactions-access', 'hidden'),
        Input('u-transactions-role', 'data'),
    )
    def update_access_hidden(role):
        return role != "Treasurer"
    
    @app.callback(
        Output('u-transactions-no-access', 'hidden'),
        Input('u-transactions-role', 'data'),
    )
    def update_no_access_hidden(role):
        return role == "Treasurer"

    @app.callback(
        Output('u-transactions-select', 'options'),
        Input('u-transactions-loaded', 'data'),
    )
    def update_transactions_list(loaded):
        return get_reference_numbers()

    @app.callback(
        Output('u-transactions-production', 'options'),
        Input('u-transactions-loaded', 'data'),
    )
    def update_transactions_list(loaded):
        return get_productions()

    @app.callback(
        Output('u-transactions-recipient', 'options'),
        Input('u-transactions-loaded', 'value'),
    )
    def update_recipient(loaded):
        return get_names_for_person_update(add_empty=True) + get_productions()

    for datatype in ['value', 'date']:
        for field in update_mapping['transactions'][datatype].keys():
            @app.callback(
                Output(f'u-transactions-{field}', datatype),
                Input('u-transactions-select', 'value'),
            )
            def update_field_value(selected_id, field=field):
                return update_form_fill_in_value('transactions', field, selected_id)

    @app.callback(
        Output('u-transactions-message', 'children'),
        Input('u-transactions-update', 'n_clicks'),
        Input('u-transactions-select', 'value'),
        Input('u-transactions-type', 'value'),
        Input('u-transactions-date', 'date'),
        Input('u-transactions-amount', 'value'),
        Input('u-transactions-description', 'value'),
        Input('u-transactions-recipient', 'value'),
        Input('u-transactions-recipient-text', 'value'),
        Input('u-transactions-production', 'value'),
        Input('u-transactions-prod-category', 'value'),
        prevent_initial_call=True
    )
    def change_transactions_details(
        u_clicks, trans_id, t_type, date, amount, description, recipient, recipient_text,
        production_id, prod_category
    ):
        if ctx.triggered_id == "u-transactions-update":
            return update_transaction(
                trans_id, t_type, date, amount, description, recipient, recipient_text,
                production_id, prod_category
            )
        return None
