import { ScrollViewStyleReset, useServerDocumentContext } from 'expo-router/html';
import type { ReactNode } from 'react';

export default function Html({ children }: { children: ReactNode }) {
  const { headNodes, bodyNodes, htmlAttributes, bodyAttributes } = useServerDocumentContext();

  return (
    <html lang="fr" {...htmlAttributes}>
      <head>
        <meta charSet="utf-8" />
        <meta name="color-scheme" content="light dark" />
        <script dangerouslySetInnerHTML={{ __html: `
          try {
            var mode = localStorage.getItem('area.theme');
            if (mode === 'light' || mode === 'dark') {
              document.querySelector('meta[name="color-scheme"]').content = mode;
            } else {
              mode = matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
            }
            document.documentElement.style.setProperty('--area-background', mode === 'dark' ? '#0f172a' : '#ffffff');
          } catch (error) {}
        ` }} />
        <meta name="viewport" content="width=device-width, initial-scale=1" />
        <ScrollViewStyleReset />
        <style dangerouslySetInnerHTML={{ __html: `
          html { --area-background: #ffffff; }
          @media (prefers-color-scheme: dark) {
            html { --area-background: #0f172a; }
          }
          html, body, #root { background-color: var(--area-background); }
        ` }} />
        {headNodes}
      </head>
      <body {...bodyAttributes}>
        {children}
        {bodyNodes}
      </body>
    </html>
  );
}
