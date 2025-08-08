import os

from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response

PAGE_SIZE = int(os.getenv("PAGE_SIZE", 10))
MAX_PAGE_SIZE = int(os.getenv("MAX_PAGE_SIZE", 100))


class CustomPagination(PageNumberPagination):
    page_size = PAGE_SIZE
    page_size_query_param = "page_size"

    def paginate_queryset(self, queryset, request, view=None):
        page = request.query_params.get("page", None)

        if not page:
            return None

        return super().paginate_queryset(queryset, request, view)

    def get_paginated_response(self, data):
        return Response(
            {
                "count": self.page.paginator.count,
                "next": self.get_next_link(),
                "previous": self.get_previous_link(),
                "results": data,
            }
        )

    def get_previous_link(self):
        if self.page.number == 2:
            base_url = self.request.build_absolute_uri(self.request.path)
            return f"{base_url}?page=1"
        return super().get_previous_link()
