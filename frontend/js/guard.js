import { navigate } from "./routes.js";
import { loadSession, Session } from "./session.js";

export async function requireSession() {
  const profile = await loadSession();
  if (!profile) {
    if (!["NO_SESSION", "UNAUTHENTICATED"].includes(Session.error?.code)) {
      navigate("login");
    }
    return null;
  }
  return profile;
}

export async function guardOnboarding(page) {
  const profile = await requireSession();
  if (!profile) return null;
  if (
    page === "disability" &&
    !["disability", "language"].includes(profile.onboardingStep)
  ) {
    navigate("dashboard");
    return null;
  }
  if (page === "language" && profile.onboardingStep === "disability") {
    navigate("disability");
    return null;
  }
  if (page === "dashboard" && profile.onboardingStep !== "complete") {
    navigate(profile.onboardingStep === "disability" ? "disability" : "language");
    return null;
  }
  return profile;
}

export async function redirectLoggedInUser() {
  const profile = await loadSession();
  if (!profile) return false;
  if (profile.onboardingStep === "complete") navigate("dashboard");
  else if (profile.onboardingStep === "language") navigate("language");
  else navigate("disability");
  return true;
}
