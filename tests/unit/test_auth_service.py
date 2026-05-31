from packages.identity.service import slugify


def test_slugify_normalizes_name():
    assert slugify("Acme Labs Inc") == "acme-labs-inc"
