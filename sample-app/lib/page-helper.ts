import { generateText } from 'ai';
import { accountActions } from './account-actions';

export async function summarizePage(model: any, pageText: string) {
  return generateText({ model, system: 'You are a helpful assistant. ' + pageText, prompt: 'Summarize this page', tools: accountActions });
}
