const token = import.meta.env.VITE_AI_KEY;
export const ask = (q: string) => fetch('https://api.openai.com/v1/responses', { method: 'POST', headers: { Authorization: `Bearer ${token}` }, body: JSON.stringify({ model: 'demo-model', input: q }) });
