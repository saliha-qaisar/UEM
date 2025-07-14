import random

from django.core.management.base import BaseCommand
from phonenumber_field.phonenumber import PhoneNumber

from users.enums import DeliveryWorkerSkill
from users.enums.employee_type import EmployeeType
from users.enums.gender_type import GENDER_TYPE_CHOICES
from users.models.address import Address
from users.models.client import Client
from users.models.designation import Designation
from users.models.employee import Employee
from users.models.skill import Skill
from users.models.user import BaseUser


class Command(BaseCommand):
    help = "Seed the database with sample data"

    def handle(self, *args, **kwargs):
        self.stdout.write("Seeding database...")
        # self.create_designations()
        self.create_skills()
        # self.create_clients()
        # self.create_employees()
        # self.create_addresses()
        self.stdout.write("Seeding complete.")

    def create_designations(self):
        """Create sample designations."""
        designations = [
            {
                "name": "Software Engineer",
                "description": "Responsible for software development.",
            },
            {"name": "Team Lead", "description": "Leads a team of developers."},
            {
                "name": "Project Manager",
                "description": "Manages projects and deadlines.",
            },
        ]
        for designation in designations:
            Designation.objects.get_or_create(**designation)

    def create_skills(self):
        """Create sample skills."""
        skills = [
            {
                "name": DeliveryWorkerSkill.DELIVERY_WORKER.value,
                "description": "Only for delivery of inventory",
            },
        ]
        for skill in skills:
            Skill.objects.get_or_create(**skill)

    def create_clients(self):
        """Create sample clients."""
        clients = [
            {
                "username": "client1",
                "email": "client1@example.com",
                "first_name": "Alice",
                "last_name": "Smith",
                "phone_number": PhoneNumber.from_string("+1234567890"),
                "gender": random.choice(GENDER_TYPE_CHOICES)[0],
                "password": "Abced!@#123",
            },
            {
                "username": "client2",
                "email": "client2@example.com",
                "first_name": "Bob",
                "last_name": "Jones",
                "phone_number": PhoneNumber.from_string("+1234567891"),
                "gender": random.choice(GENDER_TYPE_CHOICES)[0],
                "password": "Abced!@#123",
            },
        ]
        for client_data in clients:
            Client.objects.get_or_create(**client_data)

    def create_employees(self):
        """Create sample employees."""
        designations = list(Designation.objects.all())
        skills = list(Skill.objects.all())

        employees = [
            {
                "username": "employee10",
                "email": "employee10@example.com",
                "first_name": "Charlie",
                "last_name": "Brown",
                "phone_number": PhoneNumber.from_string("+1234567892"),
                "gender": random.choice(GENDER_TYPE_CHOICES)[0],
                "designation": random.choice(designations),
                "base_salary": 50000,
                "type": EmployeeType.FULL_TIME,
                "password": "Abced!@#123",
            },
            {
                "username": "employee12",
                "email": "employee12@example.com",
                "first_name": "Diana",
                "last_name": "Prince",
                "phone_number": PhoneNumber.from_string("+1234567893"),
                "gender": random.choice(GENDER_TYPE_CHOICES)[0],
                "designation": random.choice(designations),
                "base_salary": 60000,
                "type": EmployeeType.PART_TIME,
                "password": "Abced!@#123",
            },
        ]

        for emp_data in employees:
            employee, created = Employee.objects.get_or_create(**emp_data)
            if created:
                employee.primary_skill.set(random.sample(skills, min(2, len(skills))))
                employee.secondary_skill.set(random.sample(skills, min(1, len(skills))))
                employee.save()

    def create_addresses(self):
        """Create sample addresses."""
        users = list(BaseUser.objects.all())

        addresses = [
            {
                "street_name": "Main Street",
                "district": "Central",
                "city": "Metropolis",
                "postal_code": "12345",
                "country": "USA",
                "latitude": 40.7128,
                "longitude": -74.0060,
                "user": random.choice(users),
                "active": True,
            },
            {
                "street_name": "Elm Street",
                "district": "Westside",
                "city": "Gotham",
                "postal_code": "67890",
                "country": "USA",
                "latitude": 41.8781,
                "longitude": -87.6298,
                "user": random.choice(users),
                "active": True,
            },
        ]

        for address_data in addresses:
            Address.objects.get_or_create(**address_data)
