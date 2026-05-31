def test_import_api():
    from apps.api.main import app

    assert app is not None
