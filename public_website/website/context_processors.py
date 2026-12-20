from django.utils import timezone
from .models import SiteConfig


def get_active_site_config():
    config = SiteConfig.objects.filter(is_active=True).order_by('-updated_at').first()
    return config


def site_shell_context(request):
    config = get_active_site_config()
    social_links = []
    if config:
        candidates = [
            ('instagram', 'Instagram', config.instagram_url, 'photo_camera'),
            ('facebook', 'Facebook', config.facebook_url, 'public'),
            ('linkedin', 'LinkedIn', config.linkedin_url, 'work'),
            ('x', 'X (Twitter)', config.x_url, 'alternate_email'),
            ('youtube', 'YouTube', config.youtube_url, 'smart_display'),
        ]
        social_links = [
            {'key': k, 'label': lbl, 'url': url, 'icon': icon}
            for k, lbl, url, icon in candidates
            if url
        ]

    return {
        'site_config': config,
        'social_links': social_links,
        'current_year': timezone.localdate().year,
    }
