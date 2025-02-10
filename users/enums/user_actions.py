from enum import StrEnum


class GeneralActions(StrEnum):
    CREATE = "create"
    UPDATE = "update"
    PARTIAL_UPDATE = "partial_update"
    DESTROY = "destroy"
    List = "list"
    Retrieve = "retrieve"
    Login = "login"
