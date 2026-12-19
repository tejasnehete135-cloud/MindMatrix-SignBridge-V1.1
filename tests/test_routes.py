import re
from pathlib import Path


def test_routes_exist():
    frontend = Path(__file__).resolve().parents[1] / "frontend"
    routes = (frontend / "js" / "routes.js").read_text(encoding="utf-8")
    names = re.findall(r'^\s+\w+:\s+"([^"]+\.html)"', routes, re.MULTILINE)
    assert names
    for name in names:
        assert (frontend / name).is_file()
    assert not (frontend / "portal.html").exists()
    assert (frontend / "js" / "app.js").is_file()
    assert (frontend / "js" / "speech.js").is_file()
    assert (frontend / "css" / "accessibility.css").is_file()


def test_pages_use_central_routes_for_navigation():
    frontend = Path(__file__).resolve().parents[1] / "frontend"
    pages = (
        "login.html",
        "register.html",
        "disability.html",
        "language.html",
        "sign-to-text.html",
    )
    for name in pages:
        content = (frontend / name).read_text(encoding="utf-8")
        assert "./js/routes.js" in content
        assert not re.search(
            r'(?:window\.)?location\.href\s*=\s*["\'][^"\']+\.html',
            content,
        )
        assert not re.search(
            r"\b(?:LOGIN_URL|NEXT_URL|PREVIOUS_URL|DASHBOARD_URL)\b",
            content,
        )


def test_record_page_contains_admin_collection_controls():
    frontend = Path(__file__).resolve().parents[1] / "frontend"
    record_page = (frontend / "record-signs.html").read_text(encoding="utf-8")
    assert "Dataset workspace" in record_page
    assert "sign-to-text.html" in record_page


def test_dashboard_contains_phase_four_camera_integration_controls():
    frontend = Path(__file__).resolve().parents[1] / "frontend"
    dashboard = (frontend / "sign-to-text.html").read_text(encoding="utf-8")
    for element_id in (
        "viewport",
        "video",
        "landmarkCanvas",
        "startBtn",
        "stopBtn",
        "cameraStatusBadge",
        "recognitionStatusBadge",
        "letterStartBtn",
        "letterNextBtn",
        "letterRetryBtn",
        "letterFinishBtn",
        "letterWordOutput",
    ):
        assert f'id="{element_id}"' in dashboard
    assert "ONNX model" not in dashboard
    assert "generateSentenceFromSpelling" in dashboard
    assert "END CONVERSATION" in dashboard


def test_dashboard_contains_phase_five_word_management_controls():
    frontend = Path(__file__).resolve().parents[1] / "frontend"
    dashboard = (frontend / "sign-to-text.html").read_text(encoding="utf-8")
    for element_id in (
        "undoBtn",
        "wordActions",
        "editWordBtn",
        "removeWordBtn",
        "wordEditor",
        "wordEditInput",
    ):
        assert f'id="{element_id}"' in dashboard
    for removed_id in (
        "clearSignsBtn",
        "resetWorkspaceBtn",
        "recognitionHistory",
        "clearHistoryBtn",
    ):
        assert f'id="{removed_id}"' not in dashboard
    assert 'id="sentenceCard"' in dashboard
    assert 'id="sentence"' in dashboard
    assert "sentence-display-only" in dashboard


def test_accessibility_preference_classes_apply_to_body():
    frontend = Path(__file__).resolve().parents[1] / "frontend"
    platform = (frontend / "platform.html").read_text(encoding="utf-8")
    dashboard = (frontend / "sign-to-text.html").read_text(encoding="utf-8")
    assert 'document.body.classList.toggle("hc"' in platform
    assert 'document.body.classList.toggle("rm"' in platform
    assert 'document.body.classList.add("hc")' in dashboard
    assert 'document.body.classList.add("rm")' in dashboard


def test_platform_page_uses_existing_routes_and_phase11_controls():
    frontend = Path(__file__).resolve().parents[1] / "frontend"
    platform = (frontend / "platform.html").read_text(encoding="utf-8")
    routes = (frontend / "js" / "routes.js").read_text(encoding="utf-8")
    bridge = (frontend / "js" / "api.js").read_text(encoding="utf-8")
    assert 'platform: "platform.html"' in routes
    assert 'guardOnboarding("dashboard")' in platform
    assert 'document.body.classList.toggle("hc"' in platform
    assert 'document.body.classList.toggle("rm"' in platform
    for element_id in (
        "preferencesForm",
        "historyList",
        "practicePrompts",
        "diagnosticsGrid",
        "feedbackForm",
    ):
        assert f'id="{element_id}"' in platform
    for wrapper in (
        "getPlatformPreferences",
        "savePlatformPreferences",
        "saveRecognitionHistory",
        "listRecognitionHistory",
        "deleteRecognitionHistory",
        "exportRecognitionHistory",
        "listPracticePrompts",
        "savePracticeAttempt",
        "getPlatformDiagnostics",
        "saveFeedbackNote",
    ):
        assert f"export const {wrapper}" in bridge


def test_dashboard_contains_phase_nine_dataset_controls():
    frontend = Path(__file__).resolve().parents[1] / "frontend"
    dashboard = (frontend / "sign-to-text.html").read_text(encoding="utf-8")
    bridge = (frontend / "js" / "api.js").read_text(encoding="utf-8")
    for element_id in (
        "datasetWorkspace",
        "datasetSelect",
        "datasetCategorySelect",
        "startDatasetCollectionBtn",
        "stopDatasetCollectionBtn",
        "datasetReviewQueue",
        "datasetQuality",
        "exportDatasetBtn",
        "modelVersionSelect",
        "activateModelBtn",
        "viewModelMetricsBtn",
    ):
        assert f'id="{element_id}"' in dashboard
    for wrapper in (
        "listDatasets",
        "createDataset",
        "startDatasetCollection",
        "saveDatasetSample",
        "reviewDatasetSample",
        "getDatasetQuality",
        "exportDataset",
        "listModelVersions",
        "getModelMetrics",
        "setActiveModel",
    ):
        assert f"export const {wrapper}" in bridge


def test_dashboard_contains_phase_six_sentence_builder_controls():
    frontend = Path(__file__).resolve().parents[1] / "frontend"
    dashboard = (frontend / "sign-to-text.html").read_text(encoding="utf-8")
    for element_id in (
        "recognizedInputChips",
        "sentenceStatusBadge",
        "buildSentenceBtn",
        "polishSentenceBtn",
        "editBtn",
        "cancelEditBtn",
        "copyBtn",
        "clearSentBtn",
        "restoreAiSentence",
        "usePlainSentence",
    ):
        assert f'id="{element_id}"' in dashboard


def test_platform_wires_searchable_isl_dictionary_and_practice():
    frontend = Path(__file__).resolve().parents[1] / "frontend"
    platform = (frontend / "platform.html").read_text(encoding="utf-8")
    dictionary = (frontend / "js" / "signlang_dictionary.js").read_text(
        encoding="utf-8"
    )
    reference = frontend / "data" / "signlang-reference.txt"

    assert reference.is_file()
    for element_id in (
        "dictionaryTab",
        "dictionaryPanel",
        "dictionarySearch",
        "dictionarySection",
        "dictionaryResults",
        "practiceTerm",
        "revealPracticeNote",
        "nextPracticeNote",
        "reviewedCount",
    ):
        assert f'id="{element_id}"' in platform
    assert "initializeDictionary(document)" in platform
    assert "signlang-reference.txt" in dictionary
