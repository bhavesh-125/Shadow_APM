"""Operator-owned route templates. Braced segments require ASCII decimal IDs."""

DEMO_ROUTES = (
    "/movies",
    "/movies/{movie_id}",
    "/shows",
    "/shows/{show_id}/seats",
    "/health",
)

DEMO_POST_ROUTES = ("/bookings", "/payments")
