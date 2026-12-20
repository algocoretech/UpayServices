from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from website.legal_safety import find_unresolved_legal_placeholders
from website.models import LegalPolicy, SEOMetadata


PRIVACY_POLICY_HTML = """
<p class="text-muted"><strong>Customer information, documents, records and privacy practices</strong><br>
Draft for business and legal review &nbsp;|&nbsp; Proposed effective date: [Insert date]</p>

<p>This Privacy Policy explains how UPAY SERVICES collects, uses, stores, shares, retains and disposes of customer information when providing documentation, application assistance and related services. It applies to information collected at our office, through our website, by email, telephone, WhatsApp or other service channels.</p>

<div class="alert alert-info">
  Please read this Policy together with any service-specific consent or authorisation form provided to you. If a particular government department, insurer or other agency has its own privacy notice, that agency’s notice also applies to the information it receives.
</div>

<h2>1. Who We Are</h2>
<p>UPAY SERVICES (“UPAY SERVICES”, “we”, “us” or “our”) provides documentation assistance and related customer services. For privacy questions or requests, contact us at <a href="mailto:care@upayservices.com">care@upayservices.com</a>.</p>
<p><strong>Business address:</strong> [Insert complete registered/office address].<br>
<strong>Privacy contact / Grievance contact:</strong> [Insert name or designated role, postal address and contact details].</p>

<h2>2. Information We Collect</h2>
<p>Depending on the service requested, and only to the extent reasonably required for that service, we may collect:</p>
<ul>
  <li><strong>Identity and contact details:</strong> name, mobile number, email address, address and other contact information.</li>
  <li><strong>Service and application information:</strong> application/reference numbers, service type, forms, declarations, status information and details needed to prepare or submit a request.</li>
  <li><strong>Document copies:</strong> soft copies or photocopies/scans of documents supplied by the customer, which may include identity, address, education, financial, insurance or other supporting records.</li>
  <li><strong>Communication and transaction records:</strong> service-related calls or messages, WhatsApp conversations, emails, instructions, payment discussions, receipts, acknowledgements and records of work performed.</li>
  <li><strong>Website and technical information:</strong> information such as IP address, device/browser details, access logs and cookie-related information, where collected through our website.</li>
</ul>
<p>We generally request copies or soft copies of documents, not original documents. If an original document is exceptionally handed to us, the special handling terms in Section 8 apply.</p>

<h2>3. Consent, Purpose and How We Use Information</h2>
<p>We collect customer information with the customer’s knowledge and consent, or under another lawful basis where applicable. Before collecting information, we should explain what information is needed, why it is needed, whether it is mandatory, and whether it will be shared with an agency or service provider.</p>
<p>We may use information to:</p>
<ul>
  <li>provide the service requested, prepare forms and process applications or service requests;</li>
  <li>submit relevant documents or information to the government department, insurer, company, institution or other agency responsible for the relevant service;</li>
  <li>communicate with the customer about requirements, progress, missing information, payment, delivery or collection;</li>
  <li>maintain internal records of the service requested, work completed, documents received/submitted and customer instructions;</li>
  <li>respond to complaints, disputes, legal notices, audits or lawful requests; and</li>
  <li>secure, maintain and improve our services and systems.</li>
</ul>
<p>We will not use personal information for an unrelated purpose without providing appropriate notice and obtaining consent or identifying another lawful basis, where required.</p>

<h2>4. Sharing with Government Departments, Insurers and Other Agencies</h2>
<p>Some services require us to send the relevant customer information or document copies to an external recipient, such as a government department, public authority, insurance company, bank, institution or other agency. We share only the information reasonably connected with the service and the customer’s instructions or authorisation.</p>
<p>Once information is submitted to an external agency, that agency may process and retain it under its own laws, policies and procedures. UPAY SERVICES cannot control the agency’s independent systems or retention practices. Customers should review the agency’s applicable privacy terms where available.</p>
<p>We may also share information with technology, hosting, communication or professional service providers who help us operate our services, subject to appropriate confidentiality and security arrangements, or where disclosure is required by law.</p>

<h2>5. Internal Records and Customer Relationship Information</h2>
<p>UPAY SERVICES may retain limited common customer details, such as name, phone number and email address, while the customer relationship remains active or while the information is reasonably needed to provide ongoing services, respond to requests or maintain necessary business records.</p>
<p>We may also maintain internal service records, including the type of service requested, work performed, submission/acknowledgement details and relevant communications. These records help us answer questions, trace service history and address disputes.</p>
<p>We review stored customer information periodically, including at least annually as an internal practice, to identify information that is no longer needed. Information will be erased or anonymised when it is no longer required, subject to legal, regulatory, accounting, security, dispute-resolution and other permitted retention needs.</p>

<h2>6. Retention and Secure Disposal of Hard-Copy Documents</h2>
<p>For ordinary hard-copy documents supplied as copies for processing, our intended operational retention period is generally between one (1) and three (3) months, depending on the service, completion status, collection arrangements and any applicable legal or operational requirement.</p>
<p>After the applicable retention period, documents scheduled for disposal are destroyed so that the information is not reasonably readable or reconstructable. Our intended method is secure cross-cut shredding or an equivalent secure destruction process, followed by appropriate disposal.</p>
<p>The one-to-three-month period is a general practice, not an unconditional promise that every document will always be destroyed on a fixed date. A document may be retained longer where required for an ongoing service, customer request, legal obligation, audit, complaint, payment matter, dispute or preservation of evidence. Where practicable, customers will be informed if a material extension is needed.</p>

<h2>7. Digital Records, Annual Review and Deletion Requests</h2>
<p>We periodically review digital records stored in our systems. As an internal practice, we aim to review customer records at least once every year and delete or anonymise information relating to customers who are no longer connected with UPAY SERVICES, where the information is no longer necessary and no retention exception applies.</p>
<p>A customer may request deletion of personal information by emailing <a href="mailto:care@upayservices.com">care@upayservices.com</a> with the subject line “Personal Data Deletion Request”. We may ask for reasonable information to verify the requester’s identity and locate the relevant records.</p>
<p>Our target processing time is seven (7) to fifteen (15) days after receiving a sufficiently clear and verified request. This is an operational target, not a guarantee that every record can be erased within that period. We will communicate if a request needs more time or if some information must be retained.</p>
<p>Where deletion is appropriate, we will erase or anonymise the information from active systems and take reasonable steps with relevant processors. Residual copies in protected backups may remain until overwritten or securely deleted under the applicable backup cycle, and will not be restored for ordinary use except where necessary for disaster recovery or legal compliance.</p>

<h2>8. Original Documents Left at Our Office</h2>
<p>Customers should provide photocopies or digital copies wherever possible. If a customer voluntarily leaves an original document at a UPAY SERVICES office, the customer should obtain an acknowledgement or receipt identifying the document and the date it was received.</p>
<p>We will make reasonable efforts to keep any original document that has been accepted in our custody secure and to contact the customer for collection. The customer should collect it promptly.</p>
<p>If an original document remains uncollected for twenty (20) days after the customer has been notified or after reasonable collection notice has been issued, UPAY SERVICES may contact the customer again and may proceed with secure destruction only after reasonable efforts to return it and subject to applicable law. We will not treat the mere passage of 20 days as automatically removing every duty of care.</p>
<p>Customers should not leave original identity, educational, property, financial or other important documents with us unless the service specifically requires it and the arrangement is acknowledged in writing.</p>

<h2>9. Records We May Need to Preserve</h2>
<p>A deletion request does not require UPAY SERVICES to erase information that must or may lawfully be retained for a specific and legitimate purpose. Depending on the circumstances, we may preserve a limited record where it is reasonably necessary to:</p>
<ul>
  <li>respond to a service request, instruction or application made by the customer;</li>
  <li>maintain payment, invoice, accounting or tax records;</li>
  <li>document a promise, undertaking, authorisation or material service-related commitment made by the customer or UPAY SERVICES;</li>
  <li>investigate, establish, exercise or defend a legal claim or respond to a complaint, dispute, fraud allegation or false claim;</li>
  <li>preserve relevant WhatsApp, email, call or other service-related communications as evidence; or</li>
  <li>comply with a court order, government direction or other legal obligation.</li>
</ul>
<p>We do not intend to keep every conversation or all customer data indefinitely. Where a preservation reason applies, we will retain only the relevant information for as long as reasonably necessary, restrict access to it, and delete it when the reason ends and no other retention requirement applies.</p>

<h2>10. Accidental Loss, Customer Copies and Responsibility</h2>
<p>Customers should retain their own original documents and a separate copy of any document submitted to UPAY SERVICES. UPAY SERVICES generally receives copies or soft copies for service processing and does not become the custodian of a customer’s only original record.</p>
<p>We use reasonable administrative and technical safeguards to protect information. However, no storage, transmission or document-handling process can be guaranteed to be completely error-free. If information is accidentally lost, damaged or becomes inaccessible, we will assess the incident, take reasonable corrective steps and provide assistance where appropriate.</p>
<p>Where a customer has retained their original document or another copy, they may be asked to resubmit it if a working copy is accidentally lost or damaged. This section does not exclude or limit any responsibility that cannot lawfully be excluded, nor does it remove any rights or remedies available to the customer under applicable law.</p>

<h2>11. Data Security</h2>
<p>We take reasonable steps designed to protect personal information against unauthorised access, disclosure, alteration, loss or misuse. Depending on the systems and service involved, safeguards may include:</p>
<ul>
  <li>restricted staff access on a need-to-know basis;</li>
  <li>password protection and access controls;</li>
  <li>secure transmission and storage practices;</li>
  <li>reasonable physical safeguards for paper records;</li>
  <li>secure destruction of paper documents;</li>
  <li>system monitoring, backups and periodic review; and</li>
  <li>confidentiality obligations for staff and relevant service providers.</li>
</ul>
<p>If a personal data breach occurs, we will assess and respond to it in accordance with applicable legal requirements.</p>

<h2>12. Cookies and Website Usage</h2>
<p>Our website may use essential cookies or similar technologies needed for basic functionality, security and user preferences. If analytics or other non-essential tracking technologies are used, we will provide appropriate information and choices where required by applicable law. Browser settings may also allow users to control cookies, although disabling certain cookies may affect website functionality.</p>

<h2>13. Customer Rights and Grievances</h2>
<p>Subject to applicable law and verification of identity, customers may have rights to request information about processing, correction or updating of inaccurate information, erasure where applicable, withdrawal of consent, and grievance redressal.</p>
<p>To exercise a privacy right, withdraw consent or raise a privacy concern, email <a href="mailto:care@upayservices.com">care@upayservices.com</a>. Please include your name, contact details, the service or approximate date involved, and a clear description of your request. Do not send unnecessary sensitive documents by ordinary email.</p>
<p>We will acknowledge and handle requests within the period required by applicable law and our published grievance process. If we cannot comply fully, we will explain the reason to the extent legally permitted.</p>

<h2>14. Children’s Information</h2>
<p>Our services are not intended to independently collect personal information from children without the involvement and consent of a parent or lawful guardian where required. If a service involves a minor, the parent or lawful guardian should provide the required information and authorisation. We will follow applicable legal requirements relating to children’s personal data.</p>

<h2>15. Third-Party Websites and Services</h2>
<p>Our website or communications may contain links to external websites or services, including government portals, insurers and payment providers. Those services are operated by third parties and have their own privacy practices. This Policy does not govern their websites or systems.</p>

<h2>16. Changes to This Policy</h2>
<p>We may update this Privacy Policy to reflect changes in our services, systems or applicable law. The updated version will be published on our website with a revised “Last Updated” date. Material changes will be communicated where required by law.</p>

<h2>17. Contact Us</h2>
<p><strong>UPAY SERVICES</strong><br>
Privacy and Data Deletion Requests: <a href="mailto:care@upayservices.com">care@upayservices.com</a><br>
Office / Postal Address: [Insert complete address]<br>
Privacy / Grievance Contact: [Insert designated contact or role]<br>
Website: https://upayservices.com</p>

<h2>18. Important Notice</h2>
<p>This document is a business-policy draft prepared from the operational practices described by UPAY SERVICES. It is not a legal opinion and should be reviewed by an Indian privacy lawyer before publication or use. The final policy must match the actual data collected, systems used, agency-sharing arrangements, retention schedules, security controls and applicable law.</p>

<h2>Appendix A — Operational Retention Summary</h2>
<div class="legal-table-wrap">
  <table>
    <thead>
      <tr>
        <th>Record category</th>
        <th>Proposed handling</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <td>Hard-copy document copies</td>
        <td>Generally 1–3 months; then secure shredding, subject to service, legal and dispute-related needs.</td>
      </tr>
      <tr>
        <td>Original documents left at office</td>
        <td>Customer should collect promptly; 20-day contact/collection process before any proposed secure destruction.</td>
      </tr>
      <tr>
        <td>Common contact details</td>
        <td>While customer relationship is active or otherwise needed for a lawful, disclosed purpose.</td>
      </tr>
      <tr>
        <td>Inactive customer data</td>
        <td>At least annual internal review; erase/anonymise when no longer needed and no exception applies.</td>
      </tr>
      <tr>
        <td>Deletion request</td>
        <td>Email care@upayservices.com; target 7–15 days after identity/request verification, subject to lawful retention.</td>
      </tr>
      <tr>
        <td>Dispute/payment/legal records</td>
        <td>Retain only relevant records for the period reasonably required by law or to establish/defend a claim.</td>
      </tr>
    </tbody>
  </table>
</div>
<div class="alert alert-info">
  Before publishing: complete all bracketed placeholders, verify every retention period against actual operations and applicable law, and obtain legal review.
</div>
""".strip()


TERMS_HTML = """
<p class="text-muted">Website: https://upayservices.com &nbsp;|&nbsp; Draft for review &nbsp;|&nbsp; India</p>

<div class="alert alert-info">
  <strong>READ BEFORE USE:</strong> These terms are drafted for a documentation-assistance business. Confirm that each clause matches the services, payment process, customer journey and actual legal/business structure of UPAY SERVICES.
</div>

<h2>1. About These Terms</h2>
<p>These Terms &amp; Conditions govern access to and use of the UPAY SERVICES website at https://upayservices.com and any service request initiated through the website, subject to any separate written terms or service-specific instructions.</p>
<p>By accessing the website, submitting a form, requesting assistance or using a service, you agree to these Terms. If you do not agree, do not use the website or submit a service request.</p>

<h2>2. Nature of UPAY SERVICES</h2>
<p>UPAY SERVICES provides documentation assistance, application-filling support, facilitation and other services described on the website. Depending on the service, work may involve preparing, checking, submitting or forwarding information or documents to a relevant government department, statutory authority, insurer, institution, company or other third-party service provider.</p>
<p>Unless expressly stated and legally authorised, UPAY SERVICES is an independent service provider and is not a government department, government authority, insurer, bank, or official representative of any third party. A listing of a service does not mean that UPAY SERVICES controls the relevant authority's decision.</p>

<h2>3. Customer Information and Responsibilities</h2>
<p>Customers must provide accurate, complete, current and lawful information and documents. Review all details carefully before confirming submission. UPAY SERVICES may ask for clarification or additional documents where reasonably required.</p>
<p>Customers must not submit forged, altered, misleading, stolen or unauthorised documents; impersonate another person; misuse another person's personal data; or request assistance for an unlawful purpose. UPAY SERVICES may refuse, pause or discontinue a request where information appears incomplete, inconsistent, suspicious or unlawful.</p>
<p>Where a customer provides documents or information on behalf of another person, the customer confirms that they are authorised to do so and that any required consent has been obtained.</p>

<h2>4. Service Scope, Fees and Payment</h2>
<p>Service descriptions, document checklists, estimated timelines and charges shown on the website are intended to help customers understand the service. The final scope, applicable charges and any third-party or official fees will be communicated before the customer confirms the relevant service, where practicable.</p>
<p>UPAY SERVICES should identify its own service charge separately from government, statutory, insurer, payment-gateway or other third-party fees. Official or third-party fees are determined by the relevant authority or provider and may change without notice to UPAY SERVICES.</p>
<p>Payment must be made only through payment methods communicated or authorised by UPAY SERVICES. Customers should retain receipts, transaction references and written confirmations.</p>

<h2>5. Processing, Timelines and Outcomes</h2>
<p>Any processing time displayed or communicated is an estimate unless expressly confirmed in writing as a binding commitment. Timelines may depend on document completeness, customer responses, technical availability, appointment slots, verification, public holidays and the actions of third parties.</p>
<p>UPAY SERVICES does not guarantee approval, issuance, acceptance, appointment availability, policy coverage, eligibility, a particular decision or completion by a particular date where that outcome is controlled by an external authority or provider. The customer remains responsible for meeting statutory deadlines and attending appointments, tests or hearings unless a written service arrangement states otherwise.</p>
<p>UPAY SERVICES may contact the customer for missing information, corrections, confirmation or status updates using the contact details supplied.</p>

<h2>6. Cancellation and Refunds</h2>
<p>Cancellation and refund requests are governed by the separate Refund &amp; Cancellation Policy published on the website and any mandatory consumer-protection rights. In general, a full refund may be available where work has not started and no non-recoverable cost has been incurred. Where work has started, documented actual expenses and any separately disclosed charge for work already performed may be considered as set out in that policy.</p>
<p>Fees already paid to a government authority or third party are refundable only to the extent that the relevant authority or provider actually permits and returns them. A process that has already been submitted, booked or otherwise cannot be cancelled is not automatically eligible for a full refund. No term in these Terms removes rights that cannot lawfully be excluded.</p>

<h2>7. Documents and Original Records</h2>
<p>Customers should provide original documents only when specifically required and should obtain an acknowledgement or receipt when leaving an original document with UPAY SERVICES. Customers should collect original documents promptly after being informed that they are ready.</p>
<p>Where UPAY SERVICES temporarily holds physical documents, the handling and retention process described in the Privacy Policy and any receipt or written acknowledgement will apply. Customers should not send original documents by post or courier unless the service instructions expressly require it.</p>

<h2>8. Application Tracking and Communications</h2>
<p>Where application tracking is offered, it is an informational facility based on records available to UPAY SERVICES or connected systems. A displayed status may not represent the live internal status of a government authority or third party. Customers should contact the relevant authority directly where an official confirmation is required.</p>
<p>Customers are responsible for ensuring that their mobile number and email address are correct and accessible. UPAY SERVICES may send service-related messages, requests for documents, receipts and status updates.</p>

<h2>9. Website Content, Availability and Intellectual Property</h2>
<p>Website content is provided for general information and may be updated, corrected, suspended or withdrawn. Reasonable efforts may be made to keep the website available, but uninterrupted or error-free access is not guaranteed. Maintenance, network failures, cyber incidents or third-party outages may affect availability.</p>
<p>Unless otherwise stated, website text, graphics, logos, layouts and other content owned by UPAY SERVICES may not be copied, republished, modified or commercially exploited without prior written permission. Third-party names, marks and logos remain the property of their respective owners.</p>

<h2>10. Prohibited Use and Security</h2>
<p>Users must not attempt unauthorised access, probe or disrupt website systems, upload malicious code, scrape or harvest personal data, bypass security controls, overload the website, or use the website to violate applicable law or another person's rights.</p>
<p>UPAY SERVICES may restrict access, block suspicious activity or preserve relevant records where reasonably necessary for security, fraud prevention, legal compliance or investigation.</p>

<h2>11. Third-Party Websites and Services</h2>
<p>The website may link to third-party websites, portals, payment services or resources for convenience. UPAY SERVICES does not control those services and is not responsible for their independent content, availability, security, privacy practices, decisions or terms. Customers should review the relevant third party's terms and privacy information before using its service.</p>

<h2>12. Limitation and Preservation of Legal Rights</h2>
<p>To the extent permitted by applicable law, UPAY SERVICES is not responsible for delays, rejections, policy decisions, appointment cancellations, technical failures or changes made by an external authority or provider that are outside its reasonable control. This does not excuse UPAY SERVICES from responsibility for its own proven breach, negligence, fraud or obligations imposed by law.</p>
<p>Nothing in these Terms excludes or limits any consumer right, statutory remedy or liability that cannot legally be excluded or limited. Any limitation will apply only to the extent permitted by applicable law.</p>

<h2>13. Privacy</h2>
<p>Personal information is handled in accordance with the separate Privacy Policy. Customers should read that policy to understand what information may be collected, why it is used, when it may be shared with a relevant agency or service provider, how long it may be retained and how to make a privacy request.</p>

<h2>14. Complaints and Grievance Redressal</h2>
<p>For service questions, complaints or concerns, contact <a href="mailto:care@upayservices.com">care@upayservices.com</a>. Include the application or receipt reference, service name, registered mobile number and a clear description of the issue. Do not email passwords, OTPs or unnecessary sensitive documents.</p>
<p>Insert the designated grievance contact's name or designation, complete postal address and active phone number in the business-details section before publication. Complaints will be handled within the timelines required by applicable law.</p>

<h2>15. Changes, Governing Law and Severability</h2>
<p>UPAY SERVICES may revise these Terms to reflect changes in services, systems or applicable law. The updated version will be published on the website with its effective or last-updated date. Continued use after an update constitutes acceptance only to the extent permitted by law.</p>
<p>These Terms are governed by the laws of India. Subject to mandatory consumer-protection jurisdiction and applicable law, disputes will be subject to the competent courts or forums having jurisdiction at [insert appropriate jurisdiction after legal review]. If any provision is held invalid, the remaining provisions will continue to apply.</p>

<h2>Business details to confirm before publication</h2>
<div class="legal-table-wrap">
  <table>
    <tbody>
      <tr><th>Legal / business name</th><td>UPAY SERVICES (confirm exact registered/legal name, if different)</td></tr>
      <tr><th>Website</th><td>https://upayservices.com</td></tr>
      <tr><th>Contact email</th><td>care@upayservices.com</td></tr>
      <tr><th>Office / principal address</th><td>[Insert complete address]</td></tr>
      <tr><th>Customer care phone</th><td>[Insert active phone number]</td></tr>
      <tr><th>Grievance contact / officer</th><td>[Insert name or designation and contact details]</td></tr>
      <tr><th>Effective date / last updated</th><td>[Insert date before publishing]</td></tr>
    </tbody>
  </table>
</div>
<p class="text-muted"><small>Important: This is a practical website-policy draft, not a legal opinion. Have an Indian lawyer review it against UPAY SERVICES' actual business model, registrations, contracts, data flows and applicable law before publication. Do not publish placeholders or statements that do not match actual practice.</small></p>
""".strip()


DISCLAIMER_HTML = """
<p class="text-muted">Website: https://upayservices.com &nbsp;|&nbsp; Draft for review &nbsp;|&nbsp; India</p>

<div class="alert alert-info">
  <strong>IMPORTANT:</strong> The disclaimer clarifies the limits of third-party processes; it does not remove UPAY SERVICES' own legal duties, consumer obligations or responsibility for its own conduct.
</div>

<h2>1. Independent Service Provider</h2>
<p>UPAY SERVICES is an independent documentation and service-assistance provider. Unless specifically authorised and clearly stated in writing, UPAY SERVICES is not a government department, government portal, statutory authority, insurer, bank, or official agent of any such organisation.</p>
<p>References to government departments, schemes, portals, insurers, institutions, companies, forms, marks or logos are made only to identify the relevant service, authority or process. Their inclusion does not imply sponsorship, endorsement, partnership or affiliation.</p>

<h2>2. Information Is General and May Change</h2>
<p>Information on this website, including service descriptions, eligibility summaries, document lists, fees, procedures, links and estimated timelines, is provided for general guidance. Rules, forms, fees, eligibility conditions, portal processes and deadlines may change. The relevant authority or provider's current official instructions prevail.</p>
<p>Customers should independently verify critical requirements, official fees, eligibility, deadlines and appointment details with the relevant authority or provider before acting.</p>

<h2>3. No Guarantee of Third-Party Decisions</h2>
<p>UPAY SERVICES may assist with preparing, checking, submitting or forwarding an application or request. The final decision to approve, reject, issue, renew, insure, schedule or otherwise process it rests with the relevant government authority, insurer, institution, company or third-party provider.</p>
<p>UPAY SERVICES does not guarantee approval, issuance, acceptance, a particular result, appointment availability, policy coverage or a specific completion date where the decision or process is outside its control.</p>

<h2>4. Customer Responsibility for Accuracy</h2>
<p>Customers are responsible for providing true, accurate, complete and current information and valid documents, checking all entries before submission, responding to requests for clarification, and attending any required appointment, test, verification or hearing.</p>
<p>UPAY SERVICES is not responsible for an adverse outcome caused by incorrect, incomplete, misleading, forged or late information supplied by a customer, provided this statement does not exclude any responsibility that applicable law places on UPAY SERVICES.</p>

<h2>5. Fees and Payments</h2>
<p>Where displayed or communicated, UPAY SERVICES' service charges should be distinguished from official government charges and third-party fees. Official fees are set by the relevant authority or provider and may change. Customers should rely on the final written quotation, receipt or payment confirmation for the amount applicable to their request.</p>
<p>Refund eligibility is governed by the separate Refund &amp; Cancellation Policy and applicable law. A third-party or official fee is described as non-refundable only where the relevant authority or provider does not permit or make a refund.</p>

<h2>6. External Links, Portals and Services</h2>
<p>This website may contain links to external websites, government portals, payment gateways or other third-party resources. These links are provided for convenience. UPAY SERVICES does not control or warrant the accuracy, security, availability, content or privacy practices of external websites. Visiting or using them is at the user's discretion and subject to their own terms.</p>

<h2>7. Website Availability and Technical Errors</h2>
<p>Although reasonable care may be taken, website information may contain errors, omissions or delays, and access may be interrupted by maintenance, connectivity issues, cyber incidents or third-party outages. Users should not rely on the website as the sole source for urgent statutory deadlines or official status confirmations.</p>
<p>Any application-tracking information displayed by UPAY SERVICES is an informational record and may not be an official live status from the relevant authority.</p>

<h2>8. No Professional Advice</h2>
<p>Unless a specific service expressly states otherwise, website content is not legal, financial, tax, insurance, medical or other regulated professional advice. Customers should obtain advice from a qualified professional where their circumstances require it.</p>

<h2>9. Limitation Does Not Remove Legal Rights</h2>
<p>Nothing in this Disclaimer excludes or limits liability for fraud, wilful misconduct, proven negligence, breach of statutory duty or any consumer or other legal right that cannot lawfully be excluded or limited. Any disclaimer applies only to the extent permitted by applicable law.</p>

<h2>10. Contact</h2>
<p>For questions about this Disclaimer or a service, contact <a href="mailto:care@upayservices.com">care@upayservices.com</a>. Insert the complete office address, active customer-care phone number and designated grievance contact before publication.</p>

<h2>Business details to confirm before publication</h2>
<div class="legal-table-wrap">
  <table>
    <tbody>
      <tr><th>Legal / business name</th><td>UPAY SERVICES (confirm exact registered/legal name, if different)</td></tr>
      <tr><th>Website</th><td>https://upayservices.com</td></tr>
      <tr><th>Contact email</th><td>care@upayservices.com</td></tr>
      <tr><th>Office / principal address</th><td>[Insert complete address]</td></tr>
      <tr><th>Customer care phone</th><td>[Insert active phone number]</td></tr>
      <tr><th>Grievance contact / officer</th><td>[Insert name or designation and contact details]</td></tr>
      <tr><th>Effective date / last updated</th><td>[Insert date before publishing]</td></tr>
    </tbody>
  </table>
</div>
<p class="text-muted"><small>Important: This is a practical website-policy draft, not a legal opinion. Have an Indian lawyer review it against UPAY SERVICES' actual business model, registrations, contracts, data flows and applicable law before publication. Do not publish placeholders or statements that do not match actual practice.</small></p>
""".strip()


COOKIE_POLICY_HTML = """
<p class="text-muted">Website: https://upayservices.com &nbsp;|&nbsp; Draft for review &nbsp;|&nbsp; India</p>

<div class="alert alert-info">
  <strong>IMPORTANT IMPLEMENTATION NOTE:</strong> This policy must match the cookies and scripts actually deployed on the live website. Do not publish guessed cookie names or claim that analytics/advertising tools are active unless verified.
</div>

<h2>1. What Are Cookies?</h2>
<p>Cookies are small text files that a website may place on a visitor's device. Similar technologies may include local storage, pixels, tags, scripts and software development tools. They can support website operation, remember preferences, measure performance or enable third-party features.</p>

<h2>2. Categories of Cookies and Similar Technologies</h2>
<p><strong>Strictly necessary cookies:</strong> These may be required for core functions such as security, session management, load balancing, form protection and remembering a privacy choice. If the website uses only these technologies, explain that clearly and do not describe optional analytics or advertising as active.</p>
<p><strong>Preference cookies:</strong> These may remember choices such as language or display settings, if those features are implemented.</p>
<p><strong>Analytics or performance cookies:</strong> These may help measure visits, page performance and navigation patterns. They should be enabled only if the website actually uses an analytics tool and the required notice/consent mechanism is in place.</p>
<p><strong>Marketing or advertising technologies:</strong> These may be used to measure campaigns or personalise advertising. Do not enable or describe them as active unless UPAY SERVICES actually uses such tools and has implemented the required controls.</p>

<h2>3. How UPAY SERVICES Uses Cookies</h2>
<p>Depending on the technologies actually deployed, UPAY SERVICES may use cookies or similar technologies to keep the website secure, maintain sessions, remember user preferences, protect forms from abuse, understand aggregate website usage or support embedded third-party services.</p>
<p>The exact cookies, providers, purposes, durations and data recipients depend on the live website configuration. Before publication, UPAY SERVICES must complete the Cookie Inventory below using a scan of the production website and its third-party scripts. This draft does not claim that any specific analytics, advertising or tracking tool is currently installed.</p>

<h2>4. Consent and Cookie Preferences</h2>
<p>Where optional cookies or similar technologies are used, the website should provide a clear cookie notice and an accessible preference control. Optional analytics or marketing technologies should not be activated before the user's valid choice where consent is required by applicable law.</p>
<p>The website should provide meaningful choices such as 'Accept optional cookies', 'Reject optional cookies' and 'Manage preferences'. The reject option should be as easy to use as the accept option. Do not use pre-selected optional categories or make consent a condition of using basic website information unless a technology is genuinely necessary.</p>
<p>Users should be able to change or withdraw their cookie preferences later through a persistent 'Cookie Settings' link in the website footer. Withdrawal should stop future optional cookie use and, where technically feasible, clear or disable relevant stored identifiers.</p>

<h2>5. Browser Controls</h2>
<p>Most browsers allow users to block, delete or restrict cookies through browser settings. Blocking strictly necessary cookies may affect sign-in, application tracking, forms or other website functions. Browser controls do not always remove information already held by a third-party provider.</p>

<h2>6. Third-Party Services</h2>
<p>The website may use third-party services such as maps, video embeds, payment gateways, CAPTCHA, analytics or social-media features. Those providers may set their own cookies or collect technical information when their features load. Where practical, third-party features should be configured to minimise data collection and should not load optional tracking technologies before the required consent.</p>
<p>Users should review the privacy and cookie notices of the relevant third-party provider. UPAY SERVICES does not control cookies set directly by third-party websites.</p>

<h2>7. Retention and Data Protection</h2>
<p>Cookie lifetimes vary by purpose and provider. Session cookies generally expire when the browser session ends; persistent cookies remain until their stated expiry or deletion. UPAY SERVICES should document the actual duration for every cookie in the inventory.</p>
<p>Information collected through cookies may be treated as personal data when it identifies or relates to an individual. The handling of such information is also described in the Privacy Policy. UPAY SERVICES should use appropriate safeguards and retain information only for a justified period, subject to applicable law.</p>

<h2>8. Cookie Inventory — Complete Before Publication</h2>
<p>The following table is a template, not a statement that these cookies are currently active. Replace it with the actual results of a production-site cookie and script scan. Remove unused rows and add every cookie or similar technology actually deployed.</p>
<div class="legal-table-wrap">
  <table>
    <thead>
      <tr>
        <th>Cookie / technology</th>
        <th>Provider</th>
        <th>Purpose</th>
        <th>Duration</th>
        <th>Category</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <td>[Actual name]</td>
        <td>[First / third party]</td>
        <td>[Specific purpose]</td>
        <td>[Actual duration]</td>
        <td>[Necessary / preference / analytics / marketing]</td>
      </tr>
      <tr>
        <td>[Add row for each item]</td>
        <td>[Provider]</td>
        <td>[Purpose]</td>
        <td>[Duration]</td>
        <td>[Category]</td>
      </tr>
    </tbody>
  </table>
</div>

<h2>9. Changes to This Policy</h2>
<p>UPAY SERVICES may update this Cookie Policy when website technologies, providers or legal requirements change. The latest version and its update date will be published on this page.</p>

<h2>10. Contact</h2>
<p>For questions or requests about cookies and privacy, contact <a href="mailto:care@upayservices.com">care@upayservices.com</a>. Insert the complete office address and designated grievance contact before publication.</p>

<h2>Business details to confirm before publication</h2>
<div class="legal-table-wrap">
  <table>
    <tbody>
      <tr><th>Legal / business name</th><td>UPAY SERVICES (confirm exact registered/legal name, if different)</td></tr>
      <tr><th>Website</th><td>https://upayservices.com</td></tr>
      <tr><th>Contact email</th><td>care@upayservices.com</td></tr>
      <tr><th>Office / principal address</th><td>[Insert complete address]</td></tr>
      <tr><th>Customer care phone</th><td>[Insert active phone number]</td></tr>
      <tr><th>Grievance contact / officer</th><td>[Insert name or designation and contact details]</td></tr>
      <tr><th>Effective date / last updated</th><td>[Insert date before publishing]</td></tr>
    </tbody>
  </table>
</div>
<p class="text-muted"><small>Important: This is a practical website-policy draft, not a legal opinion. Have an Indian lawyer review it and verify the production cookie inventory, consent controls, analytics, embeds and payment tools before publication. Do not publish placeholders or statements that do not match actual practice.</small></p>
""".strip()


REFUND_POLICY_HTML = """
<p class="text-muted"><strong>Customer service requests, cancellations, third-party charges and refunds</strong><br>
Draft for business and legal review &nbsp;|&nbsp; Effective date: [Insert date] &nbsp;|&nbsp; Version: 1.0</p>

<p>This Refund &amp; Cancellation Policy explains how UPAY SERVICES handles cancellation requests and refunds for documentation assistance, application support, appointment booking and related services. It applies to services booked or requested through UPAY SERVICES, subject to the terms disclosed for the particular service.</p>

<div class="alert alert-info">
  This policy should be shown to customers before payment or confirmation of a service request. Any non-refundable government, agency, insurer, appointment, portal or third-party charge must be disclosed before the customer authorises the payment.
</div>

<h2>1. Key Definitions</h2>
<ul>
  <li><strong>Service charge:</strong> The amount charged by UPAY SERVICES for its assistance, handling, documentation or other work.</li>
  <li><strong>Third-party / official charge:</strong> A fee paid or payable to a government department, licensing authority, insurer, appointment provider, portal, bank or another external organisation.</li>
  <li><strong>Out-of-pocket expense:</strong> A reasonable, actual cost incurred specifically for the customer's request, such as authorised printing, photocopying, courier, travel or document procurement costs.</li>
  <li><strong>Work started:</strong> UPAY SERVICES has begun work on the customer's request, such as document checking, form preparation, data entry, application preparation or appointment coordination.</li>
  <li><strong>Irreversible / non-cancellable process:</strong> A process that has been submitted, booked, paid, initiated or otherwise reached a stage where it cannot be withdrawn or refunded by the relevant authority or provider.</li>
</ul>

<h2>2. Cancellation Before Work Starts — Full Refund</h2>
<p>If the customer asks to cancel before UPAY SERVICES has started work and before any non-refundable third-party payment or expense has been incurred, the customer will receive a full refund of the amount paid.</p>
<p>If a third-party payment or expense was already incurred with the customer's knowledge or authorisation before work began, that actual amount may be excluded from the refund only where it is genuinely non-recoverable and the customer was informed of it.</p>

<h2>3. Cancellation After Work Has Started — Refund Less Actual Costs</h2>
<p>If work has started but the request can still be cancelled, UPAY SERVICES will assess the work completed and the actual expenses incurred specifically for that customer's request.</p>
<p>The refundable amount will be calculated as:</p>
<div class="alert alert-info">
  <strong>Refund = Amount paid &minus; (actual, reasonable, documented out-of-pocket expenses and non-recoverable third-party charges properly incurred for the customer's request).</strong>
</div>
<p>For this category, UPAY SERVICES will deduct only the actual cost of the relevant expense. It will not add a profit margin, markup or additional profit to an expense deduction. Any service charge for work already performed must be separately disclosed and itemised; it must not be disguised as an expense deduction.</p>
<p>Where the customer-facing service charge is refundable under the agreed service terms, it will be refunded. Where a portion of the service charge is retained for work actually completed, the basis and amount should be explained to the customer before finalising the refund.</p>

<h2>4. Process Already Submitted, Booked or Not Capable of Cancellation</h2>
<p>If a customer's request has reached a stage where it cannot be cancelled or withdrawn, UPAY SERVICES cannot promise that the underlying application, appointment or external process will be stopped. The customer may need to wait until the process is completed or until the relevant authority/provider cancels or closes it.</p>
<p>In this situation, no full refund will be available merely because the customer later changes their mind. Any refund, if available, will be assessed after identifying:</p>
<ul>
  <li>official or third-party fees already paid and whether the relevant authority/provider will return them;</li>
  <li>UPAY SERVICES work already completed and the service charges applicable to that work;</li>
  <li>actual additional services already supplied, such as photocopying, printing, scanning, courier or document preparation; and</li>
  <li>any amount that remains unused and is recoverable.</li>
</ul>
<p>Amounts already paid to a government authority or third party are not refundable by UPAY SERVICES where that authority/provider does not return them. UPAY SERVICES will not retain amounts that are actually refunded to it by the third party, except for any separately disclosed and properly applicable service charge or cost.</p>

<h2>5. Example — Driving Licence Learner's Test Appointment</h2>
<p>If a customer asks UPAY SERVICES to book a learner's test appointment and the appointment has already been booked or the official fee has already been paid, a later change of mind does not automatically make the official fee refundable.</p>
<p>If the licensing authority or booking provider does not permit cancellation or refund, that official fee will not be refundable by UPAY SERVICES. The service charge for booking/processing and the cost of additional services already provided (for example, photocopying or printing) may also be deducted, provided those charges were disclosed and are supported by the work performed or actual cost incurred.</p>
<p>If the authority/provider later refunds any amount to UPAY SERVICES, the recoverable amount will be passed on to the customer after deducting only any separately disclosed, applicable and lawful charges.</p>

<h2>6. How to Request a Cancellation or Refund</h2>
<ul>
  <li>Send the request from the contact number or email used for the service, or visit the UPAY SERVICES office.</li>
  <li>Provide the customer's name, service/reference number, payment date and reason for cancellation.</li>
  <li>Email: <a href="mailto:care@upayservices.com">care@upayservices.com</a> with the subject “Cancellation / Refund Request”.</li>
  <li>UPAY SERVICES may verify the customer's identity and request relevant payment proof.</li>
</ul>
<p>The cancellation stage will be assessed based on the actual status at the time the request is received, including whether work has started, an appointment has been booked, an application has been submitted or an external payment has been made.</p>

<h2>7. Refund Assessment, Method and Timeline</h2>
<p>UPAY SERVICES will communicate the refund calculation, including applicable deductions and their basis. Where feasible, the refund will be made to the original payment method. If that is not possible, an alternative method may be agreed with the customer after verification.</p>
<p><strong>Target processing time:</strong> UPAY SERVICES aims to process an approved refund within 7–15 business days after the refund amount is confirmed. Refunds dependent on a government department, bank, insurer, payment gateway or other third party may take longer; UPAY SERVICES will share available status information but cannot guarantee the third party's processing time.</p>
<p>Any applicable payment gateway or bank charges will be handled transparently and only where the charge is actually incurred, disclosed and legally permissible.</p>

<h2>8. Cases Where a Refund May Not Be Available</h2>
<ul>
  <li>An official or third-party fee has been paid and the authority/provider's rules do not permit a refund.</li>
  <li>The service has been fully completed or the requested deliverable has already been provided.</li>
  <li>A non-cancellable appointment or application process has already been initiated.</li>
  <li>A separately disclosed service has already been performed and its charge is properly payable.</li>
  <li>A specific actual expense has been incurred for the customer and cannot reasonably be recovered.</li>
</ul>
<p>This section does not exclude refunds required by applicable law, refunds for services not provided where a refund is legally due, or remedies for UPAY SERVICES' own failure, error or misrepresentation.</p>

<h2>9. Incorrect Information, Customer Delay and External Decisions</h2>
<p>Customers are responsible for providing complete and accurate information and documents. Incorrect or incomplete information may cause delay, rejection or additional work. If a service cannot proceed because of missing or incorrect customer information, UPAY SERVICES will explain the status and assess any cancellation/refund under Sections 2–4.</p>
<p>Government departments, insurers and other external agencies make their own decisions. UPAY SERVICES does not guarantee approval, issuance, appointment availability or processing time. An adverse decision by an external agency does not automatically create a full refund entitlement where the agreed assistance has already been performed and the relevant charges have been incurred.</p>

<h2>10. No Waiver of Customer Rights</h2>
<p>Nothing in this Policy is intended to remove or restrict any right or remedy that a customer has under applicable consumer protection, contract, payment or other law. If any part of this Policy conflicts with a mandatory legal requirement, the mandatory legal requirement will prevail.</p>

<h2>11. Contact and Grievance</h2>
<p><strong>UPAY SERVICES</strong><br>
Refund / Cancellation Requests: <a href="mailto:care@upayservices.com">care@upayservices.com</a><br>
Website: https://upayservices.com<br>
Office address: [Insert complete office address]<br>
Grievance contact: [Insert designated name/role and contact details]</p>

<h2>12. Customer Acknowledgement</h2>
<p>Before confirming a service, the customer should be shown the service charge, expected official/third-party fees, any known non-refundable amounts, and the cancellation/refund terms applicable to that service. The customer's consent/acknowledgement should be recorded through an appropriate written, digital or other verifiable method.</p>

<h2>Appendix A — Quick Refund Decision Table</h2>
<div class="legal-table-wrap">
  <table>
    <thead>
      <tr>
        <th>Stage when cancellation is requested</th>
        <th>Refund approach</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <td>Before work starts; no non-recoverable cost incurred</td>
        <td>Full refund.</td>
      </tr>
      <tr>
        <td>Work started; request remains cancellable</td>
        <td>Refund after deducting documented actual expenses and any properly disclosed charge for work already performed, as applicable.</td>
      </tr>
      <tr>
        <td>Application/appointment submitted or process cannot be cancelled</td>
        <td>No automatic full refund. Recoverable unused amounts may be returned; non-refundable official fees and completed services may be deducted if disclosed and lawful.</td>
      </tr>
      <tr>
        <td>Third party later returns a fee</td>
        <td>Pass the recoverable amount to the customer, subject to separately disclosed, applicable and lawful charges.</td>
      </tr>
    </tbody>
  </table>
</div>
<div class="alert alert-info">
  Publication note: Fill in the address, grievance contact, effective date and service-specific fee disclosures. Have an Indian consumer-law professional review this draft before publishing. Do not describe every post-submission fee as automatically non-refundable; verify the actual authority/provider rules for each service.
</div>
""".strip()


POLICIES = [
    {
        'slug': 'privacy-policy',
        'title': 'Privacy Policy',
        'body_html': PRIVACY_POLICY_HTML,
        'meta_title': 'Privacy Policy | UPAY SERVICES',
        'meta_description': 'Read the UPAY SERVICES Privacy Policy covering customer information, document handling, retention, and privacy requests.',
    },
    {
        'slug': 'terms',
        'title': 'Terms & Conditions',
        'body_html': TERMS_HTML,
        'meta_title': 'Terms & Conditions | UPAY SERVICES',
        'meta_description': 'Review the UPAY SERVICES Terms & Conditions governing website access, documentation assistance, fees, and service responsibilities.',
    },
    {
        'slug': 'disclaimer',
        'title': 'Disclaimer',
        'body_html': DISCLAIMER_HTML,
        'meta_title': 'Disclaimer | UPAY SERVICES',
        'meta_description': 'Read the UPAY SERVICES Disclaimer clarifying independent service assistance and third-party authority processes.',
    },
    {
        'slug': 'cookie-policy',
        'title': 'Cookie Policy',
        'body_html': COOKIE_POLICY_HTML,
        'meta_title': 'Cookie Policy | UPAY SERVICES',
        'meta_description': 'Learn about cookies, browser controls, and website technologies described in the UPAY SERVICES Cookie Policy.',
    },
    {
        'slug': 'refund-policy',
        'title': 'Refund & Cancellation Policy',
        'body_html': REFUND_POLICY_HTML,
        'meta_title': 'Refund & Cancellation Policy | UPAY SERVICES',
        'meta_description': 'Review the UPAY SERVICES Refund & Cancellation Policy for documentation assistance, third-party charges, and refund timelines.',
    },
]


class Command(BaseCommand):
    help = (
        'Seed or update UPAY SERVICES legal policy drafts safely. '
        'Unresolved placeholders and draft content are NEVER automatically approved or published.'
    )

    def add_arguments(self, parser):
        parser.add_argument(
            '--publish',
            action='store_true',
            help='Attempt to publish policies ONLY in DEBUG mode and ONLY if zero placeholders or draft markers remain.',
        )

    def handle(self, *args, **options):
        request_publish = bool(options.get('publish'))
        if request_publish and not settings.DEBUG:
            raise CommandError(
                'Automated legal policy publishing via CLI is blocked when DEBUG=False. '
                'Review and publish approved placeholder-free policies in the Admin Panel.'
            )

        for item in POLICIES:
            issues = find_unresolved_legal_placeholders(item['body_html'])
            if request_publish and issues:
                raise CommandError(
                    f"Cannot publish '{item['slug']}': unresolved placeholders/draft markers remain "
                    f"({', '.join(issues[:5])})."
                )

            existing = LegalPolicy.objects.filter(slug=item['slug']).first()
            if existing and existing.is_approved and existing.is_published and not find_unresolved_legal_placeholders(existing.body_html):
                # Do not overwrite an already reviewed & published policy with draft content.
                self.stdout.write(f"Skipped already approved policy: {existing.slug}")
                continue

            should_publish = bool(request_publish and not issues)
            policy, _ = LegalPolicy.objects.update_or_create(
                slug=item['slug'],
                defaults={
                    'title': item['title'],
                    'body_html': item['body_html'],
                    'is_approved': should_publish,
                    'is_published': should_publish,
                },
            )
            SEOMetadata.objects.update_or_create(
                page_key=f"legal_{item['slug']}",
                defaults={
                    'meta_title': item['meta_title'],
                    'meta_description': item['meta_description'],
                    'robots_directive': 'index, follow',
                },
            )
            state_label = 'Published' if should_publish else f'Saved as UNPUBLISHED DRAFT ({len(issues)} unresolved items)'
            self.stdout.write(self.style.WARNING(f'LegalPolicy {policy.slug}: {state_label}'))
