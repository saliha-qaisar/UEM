from inventories.models import Item, ItemAssignment, ItemTurnover


def calculate_turnover_rate(start_date, end_date):
    assigned_items = ItemAssignment.objects.filter(
        assigned_on__gte=start_date, assigned_on__lte=end_date, job__isnull=False
    ).select_related('item_instance__item')

    cogs = sum(
        assignment.item_instance.item.purchase_price for assignment in assigned_items
    )

    start_inventory = sum(item.purchase_price for item in Item.objects.all())
    end_inventory = start_inventory - cogs

    average_inventory = (start_inventory + end_inventory) / 2

    turnover_rate = cogs / average_inventory if average_inventory != 0 else 0

    turnover = ItemTurnover(
        start_date=start_date,
        end_date=end_date,
        turnover_rate=turnover_rate,
        average_inventory=average_inventory,
        total_sales=cogs,
    )
    turnover.save()

    return turnover
