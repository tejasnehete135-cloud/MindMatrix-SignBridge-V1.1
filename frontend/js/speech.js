const SPEECH_LANG = { en: "en", hi: "hi", mr: "mr" };
let voicesChangedPromise = null;
let speechGeneration = 0;

function waitForVoices() {
  const current = window.speechSynthesis?.getVoices() || [];
  if (current.length) return Promise.resolve(current);
  if (!voicesChangedPromise) {
    voicesChangedPromise = new Promise((resolve) => {
      const finish = () => {
        clearTimeout(timer);
        window.speechSynthesis?.removeEventListener("voiceschanged", finish);
        voicesChangedPromise = null;
        resolve(window.speechSynthesis?.getVoices() || []);
      };
      const timer = setTimeout(finish, 800);
      window.speechSynthesis?.addEventListener("voiceschanged", finish, { once: true });
    });
  }
  return voicesChangedPromise;
}

function voiceForLanguage(voices, language, savedVoice) {
  const matching = voices.filter((voice) =>
    String(voice.lang || "").toLowerCase().split("-")[0] === SPEECH_LANG[language],
  );
  return matching.find((voice) => voice.name === savedVoice) || matching[0] || null;
}

export async function speakText(text, language, voiceName = "", rate = 1, urgent = false) {
  const generation = ++speechGeneration;
  if (window.speechSynthesis) window.speechSynthesis.cancel();
  const voices = window.speechSynthesis ? await waitForVoices() : [];
  if (generation !== speechGeneration) return { source: "cancelled" };
  const voice = voiceForLanguage(voices, language, voiceName);
  if (!window.speechSynthesis || !voice) {
    throw new Error("Speech synthesis is not available for this language in this browser.");
  }
  window.speechSynthesis.cancel();
  return new Promise((resolve, reject) => {
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = voice.lang;
    utterance.voice = voice;
    utterance.rate = rate;
    utterance.volume = 1;
    if (urgent) utterance.rate = Math.max(0.7, rate);
    utterance.onend = () => resolve({ source: "browser", voice: voice.name });
    utterance.onerror = (event) =>
      reject(new Error(`Browser speech failed (${event.error || "unknown error"}).`));
    window.speechSynthesis.speak(utterance);
  });
}

export function getBrowserVoices() {
  return window.speechSynthesis?.getVoices() || [];
}
