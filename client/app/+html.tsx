import type { ReactNode } from 'react';

export default function Html({ children }: { children: ReactNode }) {
  return (
    <html lang="fr">
      <head>
        <meta charSet="utf-8" />
        <meta name="viewport" content="width=device-width, initial-scale=1" />
        <style dangerouslySetInnerHTML={{ __html: 'html{background:#fff}@media(prefers-color-scheme:dark){html{background:#0f172a}}' }} />
        <script dangerouslySetInnerHTML={{ __html: `
          try {
            var mode = localStorage.getItem('area.theme');
            if (mode !== 'light' && mode !== 'dark') {
              mode = matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
            }
            document.documentElement.style.backgroundColor = mode === 'dark' ? '#0f172a' : '#ffffff';
            document.documentElement.style.colorScheme = mode;
          } catch (error) {}
        ` }} />
      </head>
      <body>{children}</body>
    </html>
  );
}
