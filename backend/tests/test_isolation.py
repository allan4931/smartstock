from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
import pytest

@pytest.mark.django_db
def test_other_org_products_are_hidden():
    c = APIClient()
    a = c.post("/api/register/", {"email": "a@x.com", "password": "S0me-long-pass!", "business_name": "A"}, format="json").json()
    b = c.post("/api/register/", {"email": "b@x.com", "password": "S0me-long-pass!", "business_name": "B"}, format="json").json()
    c.force_authenticate(get_user_model().objects.get(email="a@x.com"))
    assert c.get(f"/api/orgs/{b['organisation_id']}/products/").status_code == 404
    assert c.get(f"/api/orgs/{a['organisation_id']}/products/").status_code == 200
