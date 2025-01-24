import random
from datetime import date, timedelta
from django.core.management.base import BaseCommand
from inventories.models import (
    Vendor,
    Inventory,
    BillingCycle,
    InventoryInvoice,
    InventoryPayment,
    Item,
    ItemInstance,
    InventoryDispute,
    PurchaseOrder,
    Procurement,
    VendorBillingHistory,
    OrderLineItem,
    ItemAssignment,
)
from inventories.enums import (
    CYCLE_TYPE_CHOICES,
    PAYMENT_STATUS_CHOICES,
    ITEM_TYPE_CHOICES,
    PROCUREMENT_STATUS_CHOICES,
    ORDER_STATUS_CHOICES,
    DISPUTE_STATUS_CHOICES,
    ACTION_TYPE_CHOICES,
)
from users.models import Employee


class Command(BaseCommand):
    help = "Seed data for the models"

    def handle(self, *args, **kwargs):
        vendors = []
        for i in range(5):
            vendor, created_vendor = Vendor.objects.get_or_create(
                name=f"Vendor {i + 1}",
                phone_number=f"+1234567890{i}",
                email=f"vendor{i + 1}@example.com",
                address=f"Address {i + 1}",
            )
            vendors.append(vendor)

        inventories = []
        for vendor in vendors:
            inventory, created_inventory = Inventory.objects.get_or_create(
                vendor=vendor
            )
            inventories.append(inventory)

        billing_cycles = []
        for vendor in vendors:
            for cycle_index in range(2):
                billing_cycle, created_cycle = BillingCycle.objects.get_or_create(
                    vendor=vendor,
                    start_date=date.today() - timedelta(days=30),
                    end_date=date.today(),
                    type=random.choice(CYCLE_TYPE_CHOICES)[0],
                )
                billing_cycles.append(billing_cycle)

        employees = []
        for i in range(5):
            employee, created_employee = Employee.objects.get_or_create(
                first_name=f"EmployeeFirstName{i + 1}",
                last_name=f"EmployeeLastName{i + 1}",
                email=f"employee{i + 1}@example.com",
                phone_number=f"+9876543210{i}",
                username=f"username{i + 1}",
                date_of_birth=date.today()
                - timedelta(days=365 * random.randint(25, 40)),
                gender=random.choice(['Male', 'Female']),
                is_staff=False,
                base_salary=random.uniform(50000, 100000),
                per_job_pay=random.uniform(500, 1000),
                per_hour_pay=random.uniform(50, 100),
            )
            employees.append(employee)

        for vendor in vendors:
            for order_index in range(2):
                procurement, created_procurement = Procurement.objects.get_or_create(
                    date=date.today(),
                    department=f"Department {random.randint(1, 5)}",
                    status=random.choice(PROCUREMENT_STATUS_CHOICES)[0],
                )

                purchase_order, created_order = PurchaseOrder.objects.get_or_create(
                    vendor=vendor,
                    procurement=procurement,
                    order_date=date.today() - timedelta(days=random.randint(1, 30)),
                    status=random.choice(ORDER_STATUS_CHOICES)[0],
                )

                for invoice_index in range(2):
                    invoice, created_invoice = InventoryInvoice.objects.get_or_create(
                        purchase_order=purchase_order,
                        billing_cycle=random.choice(billing_cycles),
                        invoice_date=date.today(),
                        amount_due=random.uniform(100, 1000),
                        payment_status=random.choice(PAYMENT_STATUS_CHOICES)[0],
                    )

                    for payment_index in range(2):
                        InventoryPayment.objects.get_or_create(
                            inventory_invoice=invoice,
                            date=date.today(),
                            amount=random.uniform(50, invoice.amount_due),
                            mode="Cash",
                            status=random.choice(PAYMENT_STATUS_CHOICES)[0],
                        )

                    InventoryDispute.objects.get_or_create(
                        inventory_invoice=invoice,
                        dispute_date=date.today() - timedelta(days=10),
                        dispute_reason="Incorrect amount",
                        dispute_status=random.choice(DISPUTE_STATUS_CHOICES)[0],
                    )

                    VendorBillingHistory.objects.get_or_create(
                        vendor=vendor,
                        inventory_invoice=invoice,
                        action_date=date.today(),
                        action_type=random.choice(ACTION_TYPE_CHOICES)[0],
                    )

        for inventory in inventories:
            for item_index in range(5):
                item, created_item = Item.objects.get_or_create(
                    name=f"Item {inventory.id}-{item_index + 1}",
                    description=f"Description of Item {inventory.id}-{item_index + 1}",
                    type=random.choice(ITEM_TYPE_CHOICES)[0],
                    quantity=random.randint(10, 50),
                    manufacturer="Manufacturer Name",
                    purchase_price=random.uniform(10, 100),
                    selling_price=random.uniform(100, 200),
                    inventory=inventory,
                    measurement_unit="unit",
                    is_consumable=False,
                    barcode=f"BARCODE-{inventory.id}-{item_index + 1}",
                )

                for instance_index in range(3):
                    item_instance, created_instance = (
                        ItemInstance.objects.get_or_create(
                            serial_number=f"SN-{inventory.id}-{item_index + 1}-{random.randint(1000, 9999)}",
                            item=item,
                            status=random.choice(DISPUTE_STATUS_CHOICES)[0],
                        )
                    )

                    for employee in employees[:3]:
                        ItemAssignment.objects.get_or_create(
                            item_instance=item_instance,
                            employee=employee,
                            assigned_on=date.today()
                            - timedelta(days=random.randint(1, 10)),
                        )

                for order_line_index in range(2):
                    quantity = random.randint(1, 5)
                    serial_numbers = [
                        f"SN-{item.id}-{random.randint(1000, 9999)}"
                        for _ in range(quantity)
                    ]

                    OrderLineItem.objects.get_or_create(
                        item=item,
                        quantity=quantity,
                        purchase_order=purchase_order,
                        serial_numbers=serial_numbers,
                    )

        self.stdout.write(self.style.SUCCESS("Successfully seeded data"))
