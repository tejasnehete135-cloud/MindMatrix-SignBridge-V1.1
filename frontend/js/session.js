import { getProfile } from "./api.js";

export const Session = {
  profile: null,
  loaded: false,
  error: null,
};

export async function loadSession() {
  const result = await getProfile();
  Session.loaded = true;
  if (!result?.ok) {
    Session.profile = null;
    Session.error = result?.error || null;
    return null;
  }
  Session.profile = result.data;
  Session.error = null;
  applyProfile(result.data);
  return result.data;
}

export function applyProfile(profile) {
  if (!profile) return;
  const root = document.documentElement;
  root.classList.toggle("needs-hearing", profile.communicationNeeds?.includes("hearing"));
  root.classList.toggle("needs-speech", profile.communicationNeeds?.includes("speech"));
  const flags = profile.accessibilityFlags || {};
  root.classList.toggle("large-captions", Boolean(flags.large_captions));
  root.classList.toggle("visual-alerts", Boolean(flags.visual_alerts));
  root.classList.toggle("prominent-speak", Boolean(flags.prominent_speak));
  root.classList.toggle("auto-speak-offered", Boolean(flags.auto_speak_offered));
  try {
    if (Array.isArray(profile.preferredLanguages) && profile.preferredLanguages.length) {
      localStorage.setItem("mmsb_lang", profile.preferredLanguages[0]);
    }
  } catch (_) {}
}
