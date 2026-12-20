# UPAY SERVICES — Admin Panel Module Mapping

All **20 planned Admin Panel modules** are implemented in `public_website/admin_api/` and integrated into `admin_panel/app/`.

| # | Admin Module | Backend Model(s) | Public API | Admin Panel UI (`admin_panel/app/`) | Admin REST API (`/api/admin/...`) | RBAC Policy |
|---|---|---|---|---|---|---|
| **1** | **Dashboard** | Aggregates `Inquiry`, `Service`, `Branch`, `ApprovalRequest`, `AdminAuditLog` | None | `dashboard.html` | `GET /api/admin/dashboard/summary/` | `dashboard:view` |
| **2** | **Site Configuration** | `website.models.SiteConfig` | `GET /api/site-config/` | `site-settings.html` (Tab 1) | `GET/PATCH /api/admin/site-config/` | `website:view/edit` |
| **3** | **Homepage Management** | `HeroSlide`, `Service`, `NoticeAnnouncement`, `OfferPromotion`, `Testimonial`, `FAQ` | `GET /api/home/` | Covered across modules #4, #6, #11, #12, #13 | Respective module endpoints | Per-module RBAC |
| **4** | **Hero Slider & FAQs** | `HeroSlide`, `FAQ` | `GET /api/home/`, `GET /api/branches/` | `hero-faq.html` | `/api/admin/hero-slides/`, `/api/admin/faqs/` | `hero-faq` |
| **5** | **About Us Management** | `TeamMember`, `RegistrationCertification`, `CompanyStat`, `GalleryItem` | `GET /api/about/` | `leadership.html`, `gallery.html`, `site-settings.html` | `/api/admin/team/`, `/registrations/`, `/stats/`, `/gallery/` | Per-module RBAC |
| **6** | **Services Management** | `website.models.Service` | `GET /api/services/` | `services.html` | `/api/admin/services/`, `.../toggle-featured/` | `website` |
| **7** | **Service Categories** | `website.models.ServiceCategory` | `GET /api/services/` | `services.html` | `/api/admin/categories/`, `/reorder/` | `website` |
| **8** | **Branch Management** | `website.models.Branch` | `GET /api/branches/` | `branches.html` | `/api/admin/branches/` | `branches` |
| **9** | **Team Management** | `website.models.TeamMember` | `GET /api/about/` | `leadership.html` | `/api/admin/team/` | `leadership` |
| **10** | **Gallery Management** | `website.models.GalleryItem` | `GET /api/about/` | `gallery.html` | `/api/admin/gallery/` | `gallery` |
| **11** | **Testimonials / Reviews** | `website.models.Testimonial` | `GET /api/home/` | `testimonials.html` | `/api/admin/testimonials/` | `testimonials` |
| **12** | **Notices & Announcements** | `website.models.NoticeAnnouncement` | `GET /api/home/` | `announcements.html` | `/api/admin/notices/` | `announcements` |
| **13** | **Offers Management** | `website.models.OfferPromotion` | `GET /api/home/` | `offers.html` | `/api/admin/offers/` | `offers` |
| **14** | **Legal Policy Management** | `website.models.LegalPolicy` | Template routes | `site-settings.html` (Tab 2) | `/api/admin/legal-policies/`, `.../approve/` | `website` + `SuperAdminOnly` publish |
| **15** | **Registration & Certification** | `website.models.RegistrationCertification` | `GET /api/about/` | `site-settings.html` (Tab 3) | `/api/admin/registrations/` | `website` |
| **16** | **Company Statistics** | `website.models.CompanyStat` | `GET /api/about/` | `site-settings.html` (Tab 4) | `/api/admin/stats/` | `website` |
| **17** | **Inquiry / Customer Management** | `website.models.Inquiry` | `POST /api/inquiries/` | `customers.html` | `/api/admin/inquiries/`, `/export/` | `customers` |
| **18** | **Certificates, Employees & Interns** | `CertificateRecord`, `Employee`, `Intern` | `GET /api/certificates/verify/` | `certificates.html`, `employees.html`, `interns.html` | `/api/admin/certificates/`, `/employees/`, `/interns/` | `SuperAdminOnly` |
| **19** | **User & Role Management** | `AdminUserProfile`, `PermissionChangeRequest` | None | `users.html`, `profile.html` | `/api/admin/users/`, `/permission-requests/` | `SuperAdminOnly` (Admin `view/add` Staff) |
| **20** | **Administrative Controls** | `ApprovalRequest`, `AdminAuditLog`, `SEOMetadata`, `Tracking*`, `tracking` DB | None | `administrative-control.html`, `site-settings.html` (SEO) | `/api/admin/approvals/`, `/audit-logs/`, `/tracking/applications/`, `/tracking/lockouts/`, `/seo/` | `SuperAdminOnly` |
