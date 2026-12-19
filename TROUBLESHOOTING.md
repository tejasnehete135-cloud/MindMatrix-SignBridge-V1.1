# Troubleshooting

## Camera does not start

Use a supported browser on localhost or HTTPS. Check camera permission and close other applications using the camera.

## Recognition unavailable

Check the model status on the dashboard. Install and activate a compatible ONNX model, and enable landmark sending in Settings.

## Speech unavailable

Choose a language with an installed browser voice. Available voices depend on the device.

## Training dependencies

Use the separate ML environment described in [SETUP_RUN.md](SETUP_RUN.md).

## Database startup

Check the configured database location and that the API process can access it. Back up existing data before making changes.
