export function setTextIfChanged(element, value) {
  const next = String(value);
  if (!element || element.textContent === next) return false;
  element.textContent = next;
  return true;
}

export function setHiddenIfChanged(element, value) {
  const next = Boolean(value);
  if (!element || element.hidden === next) return false;
  element.hidden = next;
  return true;
}
