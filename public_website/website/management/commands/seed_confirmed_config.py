from django.core.management.base import BaseCommand
from website.models import LegalPolicy, SiteConfig


class Command(BaseCommand):
    help = 'Seed confirmed official UPAY SERVICES contact details and unpublished legal policy placeholders.'

    def handle(self, *args, **options):
        config, _ = SiteConfig.objects.get_or_create(
            is_active=True,
            defaults={'brand_name': 'UPAY SERVICES'},
        )
        config.brand_name = 'UPAY SERVICES'
        config.tagline = 'Document & Online Services'
        config.official_email = 'care@upayservices.com'
        config.website_url = 'https://upayservices.com'
        config.primary_phone = '8800252020'
        config.office_address = 'Shop No. 4, Om Vihar Road, Carterpuri, Gurugram, Haryana – 122017'
        # Social links remain blank until official accounts exist
        config.instagram_url = ''
        config.facebook_url = ''
        config.linkedin_url = ''
        config.x_url = ''
        config.youtube_url = ''
        config.save()

        for slug, title in LegalPolicy.SLUG_CHOICES:
            LegalPolicy.objects.get_or_create(
                slug=slug,
                defaults={
                    'title': title,
                    'body_html': '',
                    'is_approved': False,
                    'is_published': False,
                },
            )

        self.stdout.write(self.style.SUCCESS('Confirmed SiteConfig and unpublished LegalPolicy records ready.'))
