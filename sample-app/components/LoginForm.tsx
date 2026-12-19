'use client';

export async function saveLogin(response: Response) {
  const { token, theme } = await response.json();
  localStorage.setItem('access_token', token);
  localStorage.setItem('theme', theme);
}
