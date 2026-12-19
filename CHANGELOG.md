# Changelog

## Website conversion

- Removed the Qt desktop shell, Windows packaging and native speech runtime.
- Made the FastAPI website the default entry point.
- Connected browser camera tracking, web recognition and dataset capture.
- Updated setup instructions and added website recognition tests.

## Unreleased — Stage 2 web migration

- Added a same-origin browser API client with CSRF handling, request timeout
  and abort support, status/error mapping, offline state, and retryable request
  helpers. The browser now uses cookie-based API sessions instead of
  QWebChannel.
- Archived the desktop bridge under `frontend/legacy/` and disabled browser
  camera, recognition, and recording controls pending Stage 3. Retained the
  vendored QWebChannel runtime for the desktop application.
- Restored the shared application header/sidebar and responsive navigation on
  Platform Tools. Added browser integration and idle-dashboard DOM mutation
  coverage.

## 1.0.0 — 2026-12-18

- Initial release documentation and Windows packaging scaffold.
- Added source/frozen resource lookup, AppData log rotation, single-instance
  protection and packaging smoke/path tests.
- No trained ONNX model is included; recognition remains unavailable until a
  real, reviewed model is supplied.
