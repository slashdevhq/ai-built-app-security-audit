'use client';
import OpenAI from 'openai';

const ai = new OpenAI({
  apiKey: process.env.NEXT_PUBLIC_OPENAI_API_KEY,
  dangerouslyAllowBrowser: true,
});

export function ChatBox({ answer }: { answer: string }) {
  return <div dangerouslySetInnerHTML={{ __html: answer }} />;
}
