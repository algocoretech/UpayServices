import json
from django.shortcuts import redirect, render
from django.utils import timezone

from website.views import build_seo_context

from .api_views import (
    SESSION_FLOW,
    SESSION_LOCKOUT_STATE,
    SESSION_STEP1_APP,
    SESSION_VERIFIED_EXPIRY,
    SESSION_VERIFIED_RECORD,
)


def track_entry_view(request):
    """Flow B: Header Track Application page with BOTH Application Number and Mobile Number editable."""
    seo = build_seo_context(
        'track',
        'Track Application | UPAY SERVICES',
        'Track your UPAY SERVICES application status online using your application number and registered mobile number.',
        request,
    )
    json_ld = json.dumps({
        '@context': 'https://schema.org',
        '@type': 'WebPage',
        'name': seo['meta_title'],
        'description': seo['meta_description'],
        'url': seo['canonical_url'],
    })
    return render(
        request,
        'website/track_entry.html',
        {'page_key': 'track', 'active_nav': 'track', 'seo': seo, 'json_ld': json_ld},
    )


def track_verify_step2_view(request):
    """Flow A Step 2: Locked Application Number carried from Homepage + Registered Mobile verification."""
    locked_app_number = request.session.get(SESSION_STEP1_APP)
    if not locked_app_number:
        return redirect('home')
    seo = build_seo_context(
        'track_verify',
        'Verify Application Details | UPAY SERVICES',
        'Confirm your registered mobile number to check your application status.',
        request,
        default_robots='noindex, nofollow',
    )
    seo['robots_directive'] = 'noindex, nofollow'
    return render(
        request,
        'website/track_verify.html',
        {
            'page_key': 'track_verify',
            'active_nav': 'track',
            'locked_app_number': locked_app_number,
            'seo': seo,
        },
    )


def track_change_number_view(request):
    """Clear Step 1 locked Application Number and return to Homepage tracking box."""
    request.session.pop(SESSION_STEP1_APP, None)
    request.session.pop(SESSION_VERIFIED_RECORD, None)
    request.session.pop(SESSION_VERIFIED_EXPIRY, None)
    request.session.modified = True
    return redirect('/#tracking-panel')


def track_status_view(request):
    """Step 3: Authenticated application status dossier (server-session verified only)."""
    record = request.session.get(SESSION_VERIFIED_RECORD)
    expiry_raw = request.session.get(SESSION_VERIFIED_EXPIRY)
    if not record or not expiry_raw:
        return redirect('tracking:track_entry')

    try:
        expiry_dt = timezone.datetime.fromisoformat(expiry_raw)
    except ValueError:
        return redirect('tracking:track_entry')

    if timezone.now() > expiry_dt:
        return redirect('tracking:track_entry')

    seo = build_seo_context(
        'track_status',
        'Application Status Result | UPAY SERVICES',
        'Session-verified application status details.',
        request,
        default_robots='noindex, nofollow',
    )
    seo['robots_directive'] = 'noindex, nofollow'
    return render(
        request,
        'website/track_status.html',
        {
            'page_key': 'track_status',
            'active_nav': 'track',
            'application': record,
            'seo': seo,
        },
    )


def track_no_record_view(request):
    """No Matching Record Found page (shown only after backend confirms no match)."""
    flow = request.session.get(SESSION_FLOW, 'flow_b')
    retry_url = '/track/verify/' if (flow == 'flow_a' and request.session.get(SESSION_STEP1_APP)) else '/track/'
    seo = build_seo_context(
        'track_no_record',
        'No Matching Application Found | UPAY SERVICES',
        'No matching application record was found for the details submitted.',
        request,
        default_robots='noindex, nofollow',
    )
    seo['robots_directive'] = 'noindex, nofollow'
    return render(
        request,
        'website/track_no_record.html',
        {
            'page_key': 'track_no_record',
            'active_nav': 'track',
            'retry_url': retry_url,
            'seo': seo,
        },
    )


def track_lockout_view(request):
    """Lockout page (shown only when backend confirms an active 30-min or 24-hr lockout)."""
    lock_state = request.session.get(SESSION_LOCKOUT_STATE)
    if not lock_state:
        return redirect('tracking:track_entry')

    try:
        locked_until = timezone.datetime.fromisoformat(lock_state['locked_until'])
    except (KeyError, ValueError):
        return redirect('tracking:track_entry')

    if timezone.now() >= locked_until:
        request.session.pop(SESSION_LOCKOUT_STATE, None)
        request.session.modified = True
        return redirect('tracking:track_entry')

    seo = build_seo_context(
        'track_lockout',
        'Tracking Temporarily Paused | UPAY SERVICES',
        'Application tracking is temporarily paused due to repeated verification attempts.',
        request,
        default_robots='noindex, nofollow',
    )
    seo['robots_directive'] = 'noindex, nofollow'
    return render(
        request,
        'website/track_lockout.html',
        {
            'page_key': 'track_lockout',
            'active_nav': 'track',
            'lockout_tier': lock_state.get('tier', 1),
            'locked_until_iso': locked_until.isoformat(),
            'seo': seo,
        },
    )
