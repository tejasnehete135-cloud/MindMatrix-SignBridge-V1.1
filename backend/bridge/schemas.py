from backend.bridge.validators import (
    validate_languages,
    validate_notes,
    validate_onboarding_step,
)

PROFILE_ALLOW_LIST = {
    "communicationNeeds",
    "communicationNotes",
    "preferredLanguages",
    "onboardingStep",
}


def validate_profile(fields):
    if not isinstance(fields, dict) or not fields:
        return False
    if any(key not in PROFILE_ALLOW_LIST for key in fields):
        return False
    if "communicationNeeds" in fields:
        needs = fields["communicationNeeds"]
        if not isinstance(needs, list) or any(
            need not in {"hearing", "speech"} for need in needs
        ):
            return False
    if "communicationNotes" in fields and not validate_notes(
        fields["communicationNotes"]
    ):
        return False
    if "preferredLanguages" in fields and not validate_languages(
        fields["preferredLanguages"]
    ):
        return False
    return not (
        "onboardingStep" in fields
        and not validate_onboarding_step(fields["onboardingStep"])
    )
