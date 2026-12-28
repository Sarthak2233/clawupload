const BASE_KEY = "clawupload.apiBase";
const TOKEN_KEY = "clawupload.bearerToken";

export function getApiBase(): string {
  const stored = localStorage.getItem(BASE_KEY);
  if (stored) return stored.replace(/\/$/, "");
  return window.location.origin;
}

export function setApiBase(url: string): void {
  localStorage.setItem(BASE_KEY, url.replace(/\/$/, ""));
}

export function getBearerToken(): string {
  return localStorage.getItem(TOKEN_KEY) ?? "";
}

export function setBearerToken(token: string): void {
  localStorage.setItem(TOKEN_KEY, token);
}

export function isSameOriginApi(): boolean {
  return getApiBase() === window.location.origin;
}