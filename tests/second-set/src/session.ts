import { cookies } from 'next/headers';
export async function start(id: string) {
  (await cookies()).set('session', id, { secure: true });
}
export async function startSafe(id: string) {
  (await cookies()).set('session', id, {
    httpOnly: true, secure: true, sameSite: 'lax',
  });
}
export const remember = (jwt: string) => window.localStorage.setItem('user', JSON.stringify({ jwt }));
