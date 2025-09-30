from django.db import migrations, models


def generate_employee_codes(apps, schema_editor):
    """Generate unique employee codes for existing employees"""
    Employee = apps.get_model('users', 'Employee')
    employees = Employee.objects.filter(serviceprovider__isnull=True).order_by('id')

    for employee in employees:
        employee_code = f"EMP{str(employee.id).zfill(5)}"
        employee.employee_code = employee_code
        employee.save(update_fields=['employee_code'])


class Migration(migrations.Migration):

    dependencies = [
        ('users', '0042_alter_leavetype_type'),
    ]

    operations = [
        # Step 1: Add field (nullable/blank at schema level)
        migrations.AddField(
            model_name='employee',
            name='employee_code',
            field=models.CharField(max_length=20, null=True, blank=True),
        ),
        # Step 2: Populate existing employees with codes
        migrations.RunPython(generate_employee_codes, migrations.RunPython.noop),
        # Step 3: Enforce uniqueness but keep null/blank allowed
        migrations.AlterField(
            model_name='employee',
            name='employee_code',
            field=models.CharField(max_length=20, null=True, blank=True, unique=True),
        ),
    ]
