from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET


@require_GET
@ensure_csrf_cookie
def csrf_token(request):
    """Sets the csrftoken cookie for the SPA; the JS client reads it
    and echoes it back as the X-CSRFToken header on mutations."""
    return JsonResponse({"csrfToken": get_token(request)})
