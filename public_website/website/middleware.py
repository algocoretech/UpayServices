from django.shortcuts import render


ERROR_CATALOG = {
    400: {
        'code': 400,
        'subtitle': 'Invalid Syntax or Parameters',
        'title': 'Bad Request',
        'description': 'The server could not process your request due to invalid parameters or malformed input.',
        'guidance': 'Please check the URL or form values and submit your request again.',
        'icon': 'error_outline',
        'secondary_action': 'back',
    },
    401: {
        'code': 401,
        'subtitle': 'Authentication Required',
        'title': 'Unauthorized Access',
        'description': 'You need valid verification or credentials to access this resource.',
        'guidance': 'Please complete the required verification step or return to the homepage.',
        'icon': 'lock_person',
        'secondary_action': 'back',
    },
    403: {
        'code': 403,
        'subtitle': 'Permission Denied',
        'title': 'Access Forbidden',
        'description': 'You do not have permission to view this page or perform this action.',
        'guidance': 'If you believe this is an error, please contact UPAY SERVICES support.',
        'icon': 'gpp_maybe',
        'secondary_action': 'back',
    },
    404: {
        'code': 404,
        'subtitle': 'Resource Unavailable',
        'title': 'Oops! Page Not Found',
        'description': 'The page you are looking for may have been moved, renamed, or is temporarily unavailable.',
        'guidance': 'Check the web address for typos, or use the buttons below to continue.',
        'icon': 'travel_explore',
        'secondary_action': 'back',
    },
    405: {
        'code': 405,
        'subtitle': 'Unsupported Request Method',
        'title': 'Method Not Allowed',
        'description': 'The HTTP method used for this request is not supported by this page.',
        'guidance': 'Please return to the previous page or navigate from the main menu.',
        'icon': 'block',
        'secondary_action': 'back',
    },
    408: {
        'code': 408,
        'subtitle': 'Connection Timed Out',
        'title': 'Request Timeout',
        'description': 'The server timed out waiting for the request to complete.',
        'guidance': 'Please check your internet connection and try again.',
        'icon': 'hourglass_disabled',
        'secondary_action': 'retry',
    },
    429: {
        'code': 429,
        'subtitle': 'Rate Limit Exceeded',
        'title': 'Too Many Requests',
        'description': 'Too many requests were sent in a short period. Access is temporarily throttled for security.',
        'guidance': 'Please wait a moment before trying again.',
        'icon': 'speed',
        'secondary_action': 'retry',
    },
    500: {
        'code': 500,
        'subtitle': 'Unexpected Server Error',
        'title': 'Internal Server Error',
        'description': 'Something went wrong on our end while processing your request.',
        'guidance': 'Please try again shortly or contact UPAY SERVICES if the issue persists.',
        'icon': 'dns',
        'secondary_action': 'retry',
    },
    502: {
        'code': 502,
        'subtitle': 'Upstream Service Error',
        'title': 'Bad Gateway',
        'description': 'The server received an invalid response from an upstream service.',
        'guidance': 'Please wait a few moments and try loading the page again.',
        'icon': 'cloud_off',
        'secondary_action': 'retry',
    },
    503: {
        'code': 503,
        'subtitle': 'Temporarily Unavailable',
        'title': 'Service Unavailable',
        'description': 'The service is temporarily unavailable due to maintenance or high demand.',
        'guidance': 'Please try again in a few minutes.',
        'icon': 'engineering',
        'secondary_action': 'retry',
    },
    504: {
        'code': 504,
        'subtitle': 'Upstream Timeout',
        'title': 'Gateway Timeout',
        'description': 'An upstream service did not respond within the expected time.',
        'guidance': 'Please refresh the page or try again shortly.',
        'icon': 'timer_off',
        'secondary_action': 'retry',
    },
}


def render_http_error(request, status_code: int):
    spec = ERROR_CATALOG.get(status_code, ERROR_CATALOG[500])
    return render(
        request,
        'website/error.html',
        {'error': spec, 'page_key': f'error_{spec["code"]}'},
        status=spec['code'],
    )


class CustomHTTPErrorMiddleware:
    """Ensure browser/HTML requests hitting 4xx/5xx statuses render the designed error pages with real status codes."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if request.path.startswith('/api/') or request.path.startswith('/admin/'):
            return response

        content_type = response.get('Content-Type', '')
        is_html = 'text/html' in content_type or not content_type
        if response.status_code in ERROR_CATALOG and (
            not getattr(response, 'is_rendered_error', False)
        ):
            # Replace bare/default Django error responses (like 405, 404, 429) with our designed error page
            if not is_html or len(response.content) < 500 or response.status_code in (401, 405, 408, 429, 502, 503, 504):
                rendered = render_http_error(request, response.status_code)
                rendered.is_rendered_error = True
                return rendered
        return response
