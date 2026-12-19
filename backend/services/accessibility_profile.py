def accessibility_flags(communication_needs):
    needs = set(communication_needs or ())
    hearing = "hearing" in needs
    speech = "speech" in needs
    return {
        "large_captions": hearing,
        "visual_alerts": hearing,
        "prominent_speak": speech,
        "auto_speak_offered": speech,
    }
