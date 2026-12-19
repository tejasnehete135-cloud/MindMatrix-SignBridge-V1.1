# Model card

## Intended use and vocabulary

The intended task is static handshape/sign classification for this ordered
vocabulary: Hello, Thank you, Yes, No, Help, Water, Food, Please, Sorry, Good.
It is not a general sign-language translator.

## Training data and measured performance

No real recording corpus and no trained `models/static_model.onnx` are present
in this source checkout. Training counts, number of people/sessions, and
measured accuracy, precision, recall and confusion metrics are therefore
**unavailable**. No accuracy is claimed. The model card in `models/` is marked
`NO MODEL - NOT FOR USE`.

## Input and constraints

The model contract is a float32 `[batch, 63]` feature vector with input name
`features`; `core/features.py` defines normalization. The application rejects
a missing or unsafe model rather than fabricating a prediction.

## Phase 8 landmark feature contract

The browser tracker uses MediaPipe Tasks Vision 0.10.21 Hand Landmarker with
`runningMode: "VIDEO"`, GPU-first initialization and CPU fallback, and tracks
up to two hands for visual scanning. The existing single-hand model contract
uses only the primary detected hand: 21 landmarks × 3 coordinates = 63 float
values plus left/right handedness. Two-hand visual tracking does not enable
bimanual sign predictions. `core/constants.py` is the feature-length authority,
`core/features.py` performs wrist translation, middle-finger-MCP scale
normalization and left-hand x mirroring, and `normalize_landmarks()` remains
the existing float32 `[63]` inference representation. No rotation normalization
or two-hand feature layout is introduced. Raw video is not sent or stored.

Known limitations include static-sign-only recognition, sensitivity to
lighting, camera distance and hand size, and the need to test both left and
right hands across people. Motion signs are not supported. Until real,
person/session-held-out data is recorded and evaluated, the recognition
capability is not validated for use.

No dataset collection or approved export changes the production model labels or
model card. Dataset categories remain separate from `core/labels.py` and the
ONNX model mapping until a later, explicitly authorized model-development
phase.
