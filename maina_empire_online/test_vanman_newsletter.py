from vanman_v2.newsletter import CONSENT_COPY, CONSENT_VERSION, _digest, _valid_email


def test_newsletter_email_validation_normalises_case_and_whitespace():
    assert _valid_email("  PERSON@Example.com ") == "person@example.com"
    assert _valid_email("not-an-email") == ""
    assert _valid_email("person@example") == ""
    assert _valid_email("person @example.com") == ""


def test_confirmation_token_digest_is_sha256_and_not_the_raw_token():
    token = "test-only-confirmation-token"
    digest = _digest(token)
    assert len(digest) == 64
    assert digest != token
    assert digest == _digest(token)


def test_marketing_consent_is_versioned_and_explicit():
    assert CONSENT_VERSION
    assert "unsubscribe" in CONSENT_COPY.lower()
    assert "product updates" in CONSENT_COPY.lower()
