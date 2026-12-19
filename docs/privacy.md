# Privacy and local data

SignBridge is designed to operate locally. Accounts, profile fields (including
disability/accessibility choices), settings and custom phrases are stored in
SQLite under `%APPDATA%\MindMatrixSignBridge\signbridge.db`. Application logs
are stored in `signbridge.log`. Logs are rotated and must not contain camera
frames, landmarks, sentence contents or phrase contents.

Record mode writes numeric landmark samples to CSV files under
`%APPDATA%\MindMatrixSignBridge\samples\`. No video, images or camera frames
are stored. The recorder identifies a batch with a generated session ID and
optional anonymous `person_id`; these samples are not linked to a user account.
Consequently, deleting an account does not delete anonymous recordings. Delete
recordings in Record mode or remove the desired CSV files from the samples
directory.

The optional language-model feature is disabled by default and only accepts a
localhost/127.0.0.1 endpoint. When enabled, it sends the committed vocabulary
words for polishing; it does not send account names, email, disability profile
or notes.

AI polishing sends only the recognized words and the requested supported
language to the validated localhost endpoint. Camera frames, landmark arrays,
account names, email addresses and accessibility profiles are not included.
LM Studio responses are treated as untrusted text and are validated before
display. The active recognized-word, sentence and undo state is held in memory;
it is not copied to a database by the sentence builder.

## Dataset collection

Dataset collection is opt-in and administrator-controlled. It stores only
63 numeric hand-landmark features, handedness, collection/session identifiers,
category assignment and review metadata. Raw camera frames, face landmarks,
names and account emails are not collected or exported. Pending samples do not
enter training exports until explicitly approved. Exported data is kept in
the local MindMatrixSignBridge AppData directory.

## Phase 11 platform data

Recognition history is disabled by default and is saved only after explicit user
opt-in. It stores recognized sign strings and compiled sentence text, never raw
video or camera frames. History, practice attempts and feedback notes are keyed
to the authenticated local user and can be deleted locally. JSON, CSV and TXT
history exports are generated locally. Platform preferences and feedback do not
send telemetry or network requests.

To delete account data, use the app's Delete My Data flow. To remove all local
data, exit the app and remove the `MindMatrixSignBridge` directory from
`%APPDATA%` after making any desired backup. This also removes the local DB,
settings, phrases, logs and recorded samples.
