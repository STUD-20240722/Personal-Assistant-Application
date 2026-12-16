import pytest

from app.domain_errors import AuthenticationError, DuplicateEmailError, ValidationError


def test_at01_register_account_and_store_only_password_hash(auth_dependencies):
    _, users, hasher, service = auth_dependencies

    user = service.register(
        email="Student@example.com",
        password="Student2026",
        confirm_password="Student2026",
        display_name="Student One",
    )

    persisted = users.find_by_email("student@EXAMPLE.com")
    assert persisted is not None
    assert user.id == persisted.id
    assert persisted.email == "student@example.com"
    assert persisted.display_name == "Student One"
    assert persisted.password_hash != "Student2026"
    assert hasher.verify("Student2026", persisted.password_hash)


def test_registration_rejects_duplicate_email_case_insensitively(auth_dependencies):
    _, _, _, service = auth_dependencies
    service.register("person@example.com", "Example123", "Person")

    with pytest.raises(DuplicateEmailError):
        service.register("PERSON@example.com", "Example123", "Another Person")


def test_at02_login_authenticates_registered_user(auth_dependencies):
    _, _, _, service = auth_dependencies
    created = service.register("login@example.com", "Example123", "Login User")

    authenticated = service.authenticate("LOGIN@example.com", "Example123")

    assert authenticated.id == created.id
    assert authenticated.display_name == "Login User"


def test_login_error_is_generic_for_unknown_email_and_wrong_password(auth_dependencies):
    _, _, _, service = auth_dependencies
    service.register("known@example.com", "Example123", "Known User")

    with pytest.raises(AuthenticationError, match="Invalid email or password"):
        service.authenticate("unknown@example.com", "Example123")
    with pytest.raises(AuthenticationError, match="Invalid email or password"):
        service.authenticate("known@example.com", "WrongPass123")


def test_at03_profile_update_persists_new_display_name(auth_dependencies):
    _, users, _, service = auth_dependencies
    user = service.register("profile@example.com", "Example123", "Before")

    updated = service.update_profile(user.id, "After")

    assert updated.display_name == "After"
    assert users.find_by_id(user.id).display_name == "After"


def test_at04_password_change_verifies_current_password_and_keeps_account(auth_dependencies):
    _, _, hasher, service = auth_dependencies
    user = service.register("password@example.com", "OldPass123", "Password User")
    original_hash = user.password_hash

    with pytest.raises(ValidationError, match="Current password is incorrect"):
        service.change_password(user.id, "not-the-current", "NewPass123", "NewPass123")

    service.change_password(user.id, "OldPass123", "NewPass123", "NewPass123")
    updated = service.authenticate("password@example.com", "NewPass123")

    assert updated.id == user.id
    assert updated.password_hash != original_hash
    assert hasher.verify("NewPass123", updated.password_hash)
    with pytest.raises(AuthenticationError):
        service.authenticate("password@example.com", "OldPass123")


def test_password_policy_requires_length_letter_and_digit(auth_dependencies):
    _, _, _, service = auth_dependencies
    with pytest.raises(ValidationError, match="at least 8 characters"):
        service.register("short@example.com", "Ab1", "Short")
    with pytest.raises(ValidationError, match="at least one digit"):
        service.register("nodigit@example.com", "NoDigitsHere", "No Digit")
