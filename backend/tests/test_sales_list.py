from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from customers.models import Customer
from inventory.models import Category, Product
from organisations.models import Membership, Organisation
from sales.models import Sale, SaleItem


@pytest.mark.django_db
def test_sale_list_includes_customer_category_and_item_search_data():
    user = get_user_model().objects.create_user(
        username="owner@example.com",
        email="owner@example.com",
    )
    organisation = Organisation.objects.create(name="Corner Shop")
    Membership.objects.create(user=user, organisation=organisation, role="owner")
    customer = Customer.objects.create(organisation=organisation, name="Amina Ncube")
    category = Category.objects.create(organisation=organisation, name="Drinks")
    product = Product.objects.create(
        organisation=organisation,
        category=category,
        name="Orange Juice",
        sku="OJ-1",
    )
    sale = Sale.objects.create(
        organisation=organisation,
        number="S-100",
        client_id="dashboard-sale-100",
        customer=customer,
        payment_method="cash",
        subtotal=Decimal("5.00"),
        total=Decimal("5.00"),
    )
    SaleItem.objects.create(
        sale=sale,
        product=product,
        quantity=Decimal("1"),
        unit_price=Decimal("5.00"),
        unit_cost=Decimal("2.00"),
    )
    client = APIClient()
    client.force_authenticate(user)

    response = client.get(f"/api/orgs/{organisation.id}/sales/")

    assert response.status_code == 200
    assert len(response.data) == 1
    row = response.data[0]
    assert row["id"] == sale.id
    assert row["number"] == "S-100"
    assert row["customer"] == "Amina Ncube"
    assert row["categories"] == ["Drinks"]
    assert row["items_count"] == 1
    assert row["item_names"] == ["Orange Juice"]
