from rest_framework.views import exception_handler


def custom_drf_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is not None:
        response.data = {
            'ok': False,
            'status_code': response.status_code,
            'detail': response.data,
        }
    return response
