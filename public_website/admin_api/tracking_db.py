import logging
from django.db import connections

from tracking.service_catalog import get_service_filter_options, resolve_tracking_service_names

logger = logging.getLogger(__name__)

# Note: cost / received_amount remain untouched in the database and are intentionally
# omitted from visible Admin Application Tracking payloads.
SAFE_TRACKING_COLUMNS = (
    'task_id',
    'application_number',
    'client_name',
    'client_mobile',
    'service_id',
    'sub_service_id',
    'status',
    'payment_mode',
    'is_payment_done',
    'created_on',
    'updated_on',
    'expiration_time',
)


def _mask_mobile(val) -> str:
    digits = ''.join(ch for ch in str(val or '') if ch.isdigit())
    if len(digits) < 4:
        return '****'
    return f'******{digits[-4:]}'


def fetch_tracking_applications(query: str = '', limit: int = 20, service_id: str = '', page: int = 1) -> dict:
    """
    Strictly read-only (SELECT-only) query against the external 'tracking' database
    ('applications' table). Never performs DDL/DML and never exposes credentials.
    """
    if 'tracking' not in connections:
        return {
            'configured': False,
            'available': False,
            'records': [],
            'service_options': get_service_filter_options(),
            'message': 'External tracking database is not configured.',
        }

    safe_limit = max(1, min(int(limit or 20), 100))
    safe_page = max(1, int(page or 1))
    clean_q = (query or '').strip()
    clean_service_id = (service_id or '').strip()
    cols_sql = ', '.join(f'`{c}`' for c in SAFE_TRACKING_COLUMNS)

    where_clauses = []
    params = []
    if clean_q:
        like_q = f'%{clean_q}%'
        where_clauses.append(
            '(`application_number` LIKE %s OR `client_name` LIKE %s OR `status` LIKE %s '
            'OR `service_id` LIKE %s OR `sub_service_id` LIKE %s)'
        )
        params.extend([like_q, like_q, like_q, like_q, like_q])
    if clean_service_id:
        where_clauses.append('`service_id` = %s')
        params.append(clean_service_id)

    where_sql = f' WHERE {" AND ".join(where_clauses)}' if where_clauses else ''

    try:
        conn = connections['tracking']
        with conn.cursor() as cursor:
            cursor.execute(f'SELECT COUNT(*) FROM applications{where_sql}', list(params))
            total_count = int((cursor.fetchone() or [0])[0] or 0)
            total_pages = max(1, (total_count + safe_limit - 1) // safe_limit)
            safe_page = min(safe_page, total_pages)
            offset = (safe_page - 1) * safe_limit

            cursor.execute(
                f'SELECT {cols_sql} FROM applications{where_sql} '
                f'ORDER BY `task_id` DESC LIMIT %s OFFSET %s',
                [*params, safe_limit, offset],
            )
            rows = cursor.fetchall()

            records = []
            for row in rows:
                item = {}
                for idx, col_name in enumerate(SAFE_TRACKING_COLUMNS):
                    val = row[idx]
                    if col_name == 'client_mobile':
                        item[col_name] = _mask_mobile(val)
                    elif hasattr(val, 'isoformat'):
                        item[col_name] = val.isoformat()
                    else:
                        item[col_name] = '' if val is None else str(val)
                resolved = resolve_tracking_service_names(item.get('service_id'), item.get('sub_service_id'))
                item['service_name'] = resolved['service_name']
                item['sub_service_name'] = resolved['sub_service_name']
                records.append(item)

        return {
            'configured': True,
            'available': True,
            'records': records,
            'count': len(records),
            'total_count': total_count,
            'page': safe_page,
            'total_pages': total_pages,
            'service_options': get_service_filter_options(),
        }
    except Exception as exc:
        logger.warning('External tracking DB read failed: %s', exc.__class__.__name__)
        return {
            'configured': True,
            'available': False,
            'records': [],
            'service_options': get_service_filter_options(),
            'message': 'External tracking database is temporarily unreachable.',
        }
