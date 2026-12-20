"""Canonical read-only service & sub-service name resolver for UPAY Tracking DB keys."""

import re

SERVICE_LABELS = {
    'adhar': 'Aadhaar Services',
    'pan': 'PAN Card Services',
    'voterId': 'Voter ID Services',
    'passport': 'Passport Services',
    'rto': 'RTO & Driving Licence Services',
    'saral': 'Saral Haryana Certificates',
    'pcc': 'Police Clearance Certificate (PCC)',
    'familyId': 'Family ID (PPP) Services',
    'bankAccount': 'Banking & Account Services',
    'cuetUg': 'CUET UG Application',
    'newAdverdispment': 'Newspaper Advertisement',
    'other': 'Other Service',
}

SUB_SERVICE_LABELS = {
    'adhar.addressUpdate': 'Address Update',
    'adhar.bioMetricUpdate': 'Biometric Update',
    'adhar.childEnrollment': 'Child Enrollment',
    'adhar.correctionUpdate': 'Correction Update',
    'adhar.mobileUpdate': 'Mobile Number Update',
    'bankAccount.bankOfIndia': 'Bank of India Account',
    'bankAccount.bom': 'Bank of Maharashtra Account',
    'bankAccount.other': 'Other Bank Account',
    'cuetUg.appliction': 'CUET UG Application Form',
    'familyId.familyIdCorrection': 'Family ID Correction',
    'familyId.newFamily': 'New Family ID',
    'newAdverdispment.newAdverdispment': 'New Advertisement',
    'other': 'Other',
    'pan.adharCardPanLink': 'Aadhaar–PAN Link',
    'pan.correction': 'PAN Correction',
    'pan.new': 'New PAN Card',
    'passport.correction': 'Passport Correction',
    'passport.fresh': 'Fresh Passport',
    'passport.fresher': 'Fresh Passport',
    'passport.renewal': 'Passport Renewal',
    'pcc.biharPoliceVerification': 'Bihar Police Verification',
    'pcc.delhiPoliceVerification': 'Delhi Police Verification',
    'pcc.haryanaPoliceVerification': 'Haryana Police Verification',
    'pcc.policeVerification': 'Police Verification',
    'pcc.upPoliceVerification': 'UP Police Verification',
    'rto.correction': 'Driving Licence / RTO Correction',
    'rto.drivingLic': 'Driving Licence',
    'rto.drivingLicenseRenewal': 'Driving Licence Renewal',
    'rto.internationalDrivingPermit': 'International Driving Permit',
    'rto.lernerLicence': 'Learner Licence',
    'rto.parment': 'Permanent Driving Licence',
    'rto.rc': 'Vehicle Registration Certificate (RC)',
    'saral.casteCertificate': 'Caste Certificate',
    'saral.childPension': 'Child Pension',
    'saral.dobCorrection': 'DOB Correction',
    'saral.dobNac': 'Birth Non-Availability Certificate (NAC)',
    'saral.dobNameAddition': 'Birth Certificate Name Addition',
    'saral.dobUpdate': 'DOB Update',
    'saral.domicile': 'Domicile Certificate',
    'saral.ews': 'EWS Certificate',
    'saral.income': 'Income Certificate',
    'saral.marriageCertificate': 'Marriage Certificate',
    'saral.nacDeathCirtificate': 'Death Non-Availability Certificate (NAC)',
    'saral.other': 'Other Saral Service',
    'voterId.correction': 'Voter ID Correction',
    'voterId.new': 'New Voter ID',
}

_ACRONYM_MAP = {
    'id': 'ID',
    'pan': 'PAN',
    'rto': 'RTO',
    'pcc': 'PCC',
    'dob': 'DOB',
    'nac': 'NAC',
    'ews': 'EWS',
    'rc': 'RC',
    'ug': 'UG',
    'cuet': 'CUET',
    'up': 'UP',
    'ppp': 'PPP',
    'bom': 'BOM',
    'adhar': 'Aadhaar',
}


def _humanize_identifier(raw_key: str, *, strip_prefix: str = '') -> str:
    clean = (raw_key or '').strip()
    if not clean:
        return ''
    if strip_prefix and clean.startswith(f'{strip_prefix}.'):
        clean = clean[len(strip_prefix) + 1:]
    elif '.' in clean:
        clean = clean.split('.', 1)[1]

    clean = clean.replace('_', ' ').replace('-', ' ')
    spaced = re.sub(r'([a-z0-9])([A-Z])', r'\1 \2', clean).strip()
    if not spaced:
        return ''
    tokens = []
    for word in spaced.split():
        lower = word.lower()
        tokens.append(_ACRONYM_MAP.get(lower, word.capitalize()))
    return ' '.join(tokens)


def resolve_tracking_service_names(service_id: str | None, sub_service_id: str | None) -> dict:
    """
    Resolve raw `applications.service_id` and `applications.sub_service_id` values
    to readable labels while keeping original identifiers available internally.
    Returns 'Not available' when an ID is missing or blank.
    """
    raw_service = ('' if service_id is None else str(service_id)).strip()
    raw_sub = ('' if sub_service_id is None else str(sub_service_id)).strip()

    service_name = SERVICE_LABELS.get(raw_service)
    if not service_name and raw_service:
        service_name = _humanize_identifier(raw_service)

    sub_service_name = SUB_SERVICE_LABELS.get(raw_sub)
    if not sub_service_name and raw_sub:
        if raw_service and '.' not in raw_sub:
            sub_service_name = SUB_SERVICE_LABELS.get(f'{raw_service}.{raw_sub}')
        if not sub_service_name:
            sub_service_name = _humanize_identifier(raw_sub, strip_prefix=raw_service)

    return {
        'service_id': raw_service,
        'sub_service_id': raw_sub,
        'service_name': service_name or 'Not available',
        'sub_service_name': sub_service_name or 'Not available',
    }


def get_service_filter_options() -> list[dict]:
    """Ordered list of internal service_id keys paired with display names for filter dropdowns."""
    return [
        {'id': key, 'name': label}
        for key, label in sorted(SERVICE_LABELS.items(), key=lambda pair: pair[1].lower())
    ]
