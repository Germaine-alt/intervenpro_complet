from rest_framework.pagination import PageNumberPagination


class PaginationStandard(PageNumberPagination):
    """25 éléments par page par défaut ; ?page_size=200 pour les listes déroulantes (max 500)."""
    page_size = 25
    page_size_query_param = "page_size"
    max_page_size = 500
