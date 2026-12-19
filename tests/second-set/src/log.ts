export function onError(error: Error, req: { headers: object }) {
  console.error('request failed', { headers: req.headers });
  console.warn('token expired');
}
