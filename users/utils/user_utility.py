def activate_user(user):
    if user.status.lower() != "active":
        user.status = "active"
        user.save(
            update_fields=["status"]
        )
