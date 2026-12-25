# Tests use this to act as a signed in admin without a real password.


def admin_client(app, username="test-admin"):
    client = app.test_client()
    with client.session_transaction() as session:
        session["username"] = username
    return client
