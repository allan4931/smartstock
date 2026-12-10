import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient


@pytest.mark.django_db
def test_account_profile_preferences_are_private_and_persisted():
    client = APIClient()
    assert client.get("/api/profile/").status_code in (401, 403)
    user = get_user_model().objects.create_user(username="amina@example.com", email="amina@example.com")
    client.force_authenticate(user)

    response = client.get("/api/profile/")
    assert response.status_code == 200
    assert response.data["email"] == "amina@example.com"
    assert response.data["break_reminder_minutes"] == 0

    response = client.patch(
        "/api/profile/",
        {
            "full_name": "Amina Ncube",
            "preferred_name": "Amina",
            "work_type": "retail_owner",
            "personalized_greetings": True,
            "break_reminder_minutes": 45,
            "quiet_hours_start": "22:00",
            "quiet_hours_end": "06:00",
            "quiet_days": ["mon", "wed", "fri"],
        },
        format="json",
    )
    assert response.status_code == 200
    assert response.data["quiet_hours_start"] == "22:00"
    assert response.data["quiet_days"] == ["mon", "wed", "fri"]

    user.profile.refresh_from_db()
    assert user.profile.preferred_name == "Amina"
    assert user.profile.break_reminder_minutes == 45

    me = client.get("/api/me/")
    assert me.status_code == 200
    assert me.data["profile"]["preferred_name"] == "Amina"


@pytest.mark.django_db
def test_account_profile_requires_both_quiet_hours_times():
    client = APIClient()
    user = get_user_model().objects.create_user(username="person@example.com", email="person@example.com")
    client.force_authenticate(user)

    response = client.patch("/api/profile/", {"quiet_hours_start": "22:00"}, format="json")
    assert response.status_code == 400
    assert "quiet_hours_end" in response.data
