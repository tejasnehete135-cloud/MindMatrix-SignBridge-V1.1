export const ROUTES = Object.freeze({
  login: "login.html",
  register: "register.html",
  disability: "disability.html",
  language: "language.html",
  dashboard: "sign-to-text.html",
  recordSigns: "record-signs.html",
  platform: "platform.html",
});

export function routeUrl(route, params) {
  const target = ROUTES[route];
  if (!target) throw new Error(`Unknown route: ${route}`);
  const query = params ? new URLSearchParams(params).toString() : "";
  return query ? `${target}?${query}` : target;
}

export function navigate(route, params) {
  window.location.href = routeUrl(route, params);
}

export function bindRouteLinks(root = document) {
  root.querySelectorAll("[data-route]").forEach((link) => {
    link.setAttribute("href", routeUrl(link.dataset.route));
  });
}
