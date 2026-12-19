import { marked } from 'marked';
export const Markdown = ({ text }: { text: string }) => {
  const html = marked.parse(text);
  return <article dangerouslySetInnerHTML={{ __html: html }} />;
};
