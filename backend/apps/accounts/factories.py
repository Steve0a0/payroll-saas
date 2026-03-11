"""
Test factories for generating test data.
"""
import factory
from django.contrib.auth import get_user_model
from factory.django import DjangoModelFactory

from apps.companies.models import Company, CompanySettings

User = get_user_model()


class CompanyFactory(DjangoModelFactory):
    class Meta:
        model = Company

    name = factory.Sequence(lambda n: f"Company {n}")
    legal_name = factory.LazyAttribute(lambda o: f"{o.name} Ltd.")
    country_code = "US"
    timezone = "UTC"
    currency = "USD"
    status = Company.Status.ACTIVE
    subdomain = factory.Sequence(lambda n: f"company-{n}")


class CompanySettingsFactory(DjangoModelFactory):
    class Meta:
        model = CompanySettings

    company = factory.SubFactory(CompanyFactory)


class UserFactory(DjangoModelFactory):
    class Meta:
        model = User

    email = factory.Sequence(lambda n: f"user{n}@test.com")
    first_name = factory.Faker("first_name")
    last_name = factory.Faker("last_name")
    password = factory.PostGenerationMethodCall("set_password", "testpass123!")
    user_scope = User.Scope.COMPANY
    status = User.Status.ACTIVE
    company = factory.SubFactory(CompanyFactory)
    is_active = True


class PlatformUserFactory(UserFactory):
    user_scope = User.Scope.PLATFORM
    company = None


class SuperUserFactory(UserFactory):
    user_scope = User.Scope.PLATFORM
    company = None
    is_staff = True
    is_superuser = True
